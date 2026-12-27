import { ensureLogin, errorMessage, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const TEMPLATE_ID = 'gMcTRqn6EST2x2gMaNCKGGJLzadLGQWAnzv7Uwp-VdQ';

function wateringFrequency(plant: any) {
  const min = plant.water_interval_min_days;
  const max = plant.water_interval_max_days;
  if (min && max) return `约每 ${min}–${max} 天检查一次盆土`;
  return '暂无固定周期，盆土表层干燥后再浇透';
}

Page({
  saveTimer: 0 as any,
  tipTimer: 0 as any,
  lastSaved: {} as any,
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    hasPlants: true,
    enabled: false,
    subscribed: false,
    startTime: '09:00',
    endTime: '21:00',
    advanceMinutes: 0,
    city: '',
    plants: [] as any[],
    savedTip: '',
  },

  async onShow() { applySenior(this); this.load(); },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      const [settings, plants] = await Promise.all([
        request<any>('/me/notification-settings'),
        request<any[]>('/me/plants'),
      ]);
      const snapshot = {
        enabled: settings.enabled, startTime: settings.start_time,
        endTime: settings.end_time, advanceMinutes: settings.advance_minutes,
        city: settings.city || '',
      };
      this.lastSaved = snapshot;
      this.setData({
        ...snapshot,
        subscribed: settings.subscribed,
        hasPlants: plants.length > 0,
        plants: plants.map((plant: any) => ({ ...plant, watering_frequency: wateringFrequency(plant) })),
        status: 'done',
      });
    } catch (error) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },
  goAdd() { wx.navigateTo({ url: '/pages/add-plant/index' }); },

  setAndSave(patch: any) {
    this.setData(patch);
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.save(), 300);
  },

  async save() {
    const current = {
      enabled: this.data.enabled, startTime: this.data.startTime,
      endTime: this.data.endTime, advanceMinutes: this.data.advanceMinutes,
      city: this.data.city,
    };
    try {
      await request('/me/notification-settings', 'PUT', {
        enabled: current.enabled, start_time: current.startTime,
        end_time: current.endTime, advance_minutes: current.advanceMinutes,
        city: current.city || null,
      });
      this.lastSaved = current;
      this.showSavedTip();
    } catch (error) {
      this.setData({ ...this.lastSaved });
      wx.showToast({ title: '保存失败，已恢复原设置', icon: 'none' });
    }
  },

  showSavedTip() {
    const d = new Date();
    const pad = (n: number) => String(n).padStart(2, '0');
    this.setData({ savedTip: `已自动保存 · ${pad(d.getHours())}:${pad(d.getMinutes())}` });
    if (this.tipTimer) clearTimeout(this.tipTimer);
    this.tipTimer = setTimeout(() => this.setData({ savedTip: '' }), 2000);
  },

  toggleEnabled(e: any) { this.setAndSave({ enabled: e.detail.value }); },
  onStartTime(e: any) { this.setAndSave({ startTime: e.detail.value }); },
  onEndTime(e: any) { this.setAndSave({ endTime: e.detail.value }); },
  chooseAdvance(e: any) { this.setAndSave({ advanceMinutes: Number(e.currentTarget.dataset.v) }); },
  onCityChange(e: any) {
    // e.detail.value 形如 ['广东省','深圳市','南山区']；直辖市 ['北京市','北京市','东城区']
    const city = (e.detail.value && e.detail.value[1]) || '';
    this.setAndSave({ city });
  },
  resetCity() {
    this.setAndSave({ city: '' });
  },

  subscribe() {
    wx.requestSubscribeMessage({
      tmplIds: [TEMPLATE_ID],
      success: async (res: any) => {
        const granted = res[TEMPLATE_ID] === 'accept';
        try {
          await request('/me/notification-settings/subscribe-ack', 'POST', { granted });
          this.setData({ subscribed: granted });
          wx.showToast({ title: granted ? '授权成功' : '已取消授权', icon: granted ? 'success' : 'none' });
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
        }
      },
      fail: () => { wx.showToast({ title: '授权弹窗调起失败', icon: 'none' }); },
    });
  },

  async togglePlant(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const value = e.detail.value;
    const prev = this.data.plants.find((p: any) => p.id === id);
    this.setData({ plants: this.data.plants.map((p: any) => (p.id === id ? { ...p, reminder_enabled: value } : p)) });
    try {
      await request(`/me/plants/${id}/reminder`, 'PUT', { reminder_enabled: value });
    } catch (error) {
      this.setData({ plants: this.data.plants.map((p: any) => (p.id === id ? { ...p, reminder_enabled: prev ? prev.reminder_enabled : value } : p)) });
      wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
    }
  },
});
