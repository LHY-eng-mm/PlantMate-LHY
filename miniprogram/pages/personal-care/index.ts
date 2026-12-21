import { ensureLogin, errorMessage, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const FIELDS = [
  { key: 'watering_days', title: '浇水', desc: '每隔多少天浇一次水', min: 1, max: 90 },
  { key: 'fertilizing_days', title: '施肥', desc: '每隔多少天补充稀释肥液', min: 7, max: 180 },
  { key: 'pruning_days', title: '修剪', desc: '每隔多少天修剪枯黄叶片', min: 7, max: 365 },
  { key: 'repotting_days', title: '换盆', desc: '每隔多少天检查并考虑换盆', min: 30, max: 730 },
];

function suggestionFor(key: string, plant: any) {
  if (!plant) return '';
  if (key === 'watering_days') {
    const min = plant.water_interval_min_days;
    const max = plant.water_interval_max_days;
    if (min && max) return `约每 ${min}–${max} 天`;
    if (min) return `约每 ${min} 天`;
    return '';
  }
  if (key === 'fertilizing_days') return plant.fertilizer_frequency || '';
  return '';
}

function placeholderFor(key: string, plant: any) {
  if (!plant) return '';
  if (key === 'watering_days') {
    const min = plant.water_interval_min_days;
    const max = plant.water_interval_max_days;
    if (min && max) return String(Math.round((min + max) / 2));
    if (min) return String(min);
    return '';
  }
  return '';
}

Page({
  data: {
    id: 0,
    nickname: '',
    status: 'loading' as 'loading' | 'error' | 'done',
    enabled: false,
    saving: false,
    fields: [] as any[],
  },

  onLoad(o: any) {
    applySenior(this);
    const id = Number(o.id);
    this.setData({ id, nickname: decodeURIComponent(o.nickname || '') });
    this.load();
  },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      const [plan, plants] = await Promise.all([
        request<any>(`/me/plants/${this.data.id}/personal-care`),
        request<any[]>('/me/plants').catch(() => []),
      ]);
      const plant = plants.find((p: any) => p.id === this.data.id) || null;
      const fields = FIELDS.map((f) => ({
        ...f,
        value: plan[f.key] != null ? String(plan[f.key]) : '',
        suggestion: suggestionFor(f.key, plant),
        placeholder: placeholderFor(f.key, plant),
      }));
      this.setData({ enabled: !!plan.enabled, fields, status: 'done' });
    } catch (error) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },

  onStep(e: any) {
    const key = e.currentTarget.dataset.key;
    const delta = Number(e.currentTarget.dataset.delta);
    this.setData({
      fields: this.data.fields.map((f: any) => {
        if (f.key !== key) return f;
        const cur = f.value === '' || f.value == null ? null : Number(f.value);
        let next: number;
        if (cur != null) {
          next = cur + delta;
        } else if (f.placeholder) {
          next = Number(f.placeholder) + delta;
        } else if (delta > 0) {
          next = f.min;
        } else {
          next = f.min + delta;
        }
        if (next < f.min || next > f.max) {
          wx.vibrateShort({ type: 'light' });
          next = Math.max(f.min, Math.min(f.max, next));
        }
        return { ...f, value: String(next) };
      }),
    });
  },

  onInput(e: any) {
    const key = e.currentTarget.dataset.key;
    this.setData({
      fields: this.data.fields.map((f: any) => (f.key === key ? { ...f, value: e.detail.value } : f)),
    });
  },

  onBlur(e: any) {
    const key = e.currentTarget.dataset.key;
    this.setData({
      fields: this.data.fields.map((f: any) => {
        if (f.key !== key || f.value === '' || f.value == null) return f;
        let n = Number(f.value);
        if (isNaN(n)) return { ...f, value: '' };
        const clamped = Math.max(f.min, Math.min(f.max, n));
        if (clamped !== n) wx.vibrateShort({ type: 'light' });
        return { ...f, value: String(clamped) };
      }),
    });
  },

  async save() {
    if (this.data.saving) return;
    const fields = this.data.fields.map((f: any) => {
      if (f.value === '' || f.value == null) return { ...f, value: '' };
      let n = Number(f.value);
      if (isNaN(n)) return { ...f, value: '' };
      n = Math.max(f.min, Math.min(f.max, n));
      return { ...f, value: String(n) };
    });
    this.setData({ fields });
    const payload: any = {};
    fields.forEach((f: any) => { if (f.value !== '') payload[f.key] = Number(f.value); });
    if (!Object.keys(payload).length) {
      wx.showToast({ title: '请至少填写一项周期', icon: 'none' });
      return;
    }
    this.setData({ saving: true });
    try {
      await request(`/me/plants/${this.data.id}/personal-care`, 'PUT', payload);
      wx.showToast({ title: '已保存', icon: 'success' });
      setTimeout(() => wx.navigateBack(), 600);
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '保存失败'), icon: 'none' });
    } finally {
      this.setData({ saving: false });
    }
  },

  restore() {
    wx.showModal({
      title: '恢复标准周期',
      content: '将删除当前个性化计划，并恢复品种标准养护周期，确定吗？',
      success: async (r) => {
        if (!r.confirm) return;
        try {
          await request(`/me/plants/${this.data.id}/personal-care`, 'DELETE');
          wx.showToast({ title: '已恢复标准周期', icon: 'success' });
          setTimeout(() => wx.navigateBack(), 600);
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
        }
      },
    });
  },
});
