import { ensureLogin, errorMessage, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const CARE_COLOR: Record<string, string> = {
  watering: '#2F7BB0', fertilizing: '#B45309', pruning: '#287856', repotting: '#6D4AA8',
};
const CARE_ACTION: Record<string, string> = {
  watering: '浇水：检查盆土干湿后浇透',
  fertilizing: '施肥：按建议补充稀释肥液',
  pruning: '修剪：清理枯黄叶片并整理株形',
  repotting: '换盆：检查根系并更换合适盆土',
  setup: '摆放检查：确认光照与通风条件',
};
const WEEK_LABELS = ['一', '二', '三', '四', '五', '六', '日'];

function pad(n: number) { return String(n).padStart(2, '0'); }
function dateKey(d: Date) { return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; }
function parseKey(key: string) { const p = key.split('-').map(Number); return new Date(p[0], p[1] - 1, p[2]); }

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    mode: 'global' as 'global' | 'plant',
    plantId: 0,
    nickname: '',
    view: 'week' as 'week' | 'month',
    selectedDate: '',
    filter: 'all' as 'all' | 'pending' | 'completed' | 'overdue',
    allTasks: [] as any[],
    weekDays: [] as any[],
    monthGrid: [] as any[],
    monthLabel: '',
    dayTasks: [] as any[],
    completingId: 0,
    segment: 'calendar' as 'calendar' | 'album',
    growthRecords: [] as any[],
    recordSheetVisible: false,
    recordPhoto: '',
    recordHeight: '',
    recordNote: '',
    recordError: '',
  },

  onLoad(options: any) {
    applySenior(this);
    wx.setNavigationBarTitle({ title: '养护日历' });
    const id = Number(options.id);
    const nickname = decodeURIComponent(options.nickname || '');
    this.setData({ mode: id ? 'plant' : 'global', plantId: id, nickname });
    this.load();
    this.loadGrowth();
  },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      let allTasks: any[] = [];
      if (this.data.mode === 'plant') {
        const tasks = await request<any[]>(`/me/plants/${this.data.plantId}/tasks`);
        allTasks = tasks.map((t: any) => ({ ...t, user_plant_id: this.data.plantId, nickname: this.data.nickname }));
      } else {
        const groups = await request<any[]>('/me/tasks');
        (groups || []).forEach((g: any) => {
          (g.tasks || []).forEach((t: any) => allTasks.push({ ...t, user_plant_id: g.user_plant_id, nickname: g.nickname }));
        });
      }
      const normalized = allTasks.map((t: any) => ({
        ...t,
        dateKey: dateKey(new Date(t.scheduled_at)),
        color: CARE_COLOR[t.care_type] || '#5E7066',
        action: CARE_ACTION[t.care_type] || '完成本次养护操作',
        timeLabel: this.timeLabel(t.scheduled_at),
      }));
      this.setData({ allTasks: normalized, status: 'done' });
      this.setData({ selectedDate: dateKey(new Date()) });
      this.rebuild();
    } catch (error) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },

  timeLabel(iso: string) {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  },

  dayDots(key: string) {
    const colors = new Set<string>();
    this.data.allTasks.forEach((t: any) => { if (t.dateKey === key) colors.add(t.color); });
    return Array.from(colors).slice(0, 3);
  },

  buildWeek(selKey: string) {
    const sel = parseKey(selKey);
    const monday = new Date(sel);
    monday.setDate(sel.getDate() - ((sel.getDay() + 6) % 7));
    const todayKey = dateKey(new Date());
    const days: any[] = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      const key = dateKey(d);
      days.push({ date: key, weekLabel: WEEK_LABELS[i], dayNum: d.getDate(), isSelected: key === selKey, isToday: key === todayKey, dots: this.dayDots(key) });
    }
    return days;
  },

  buildMonth(selKey: string) {
    const sel = parseKey(selKey);
    const year = sel.getFullYear();
    const month = sel.getMonth();
    const startDow = (new Date(year, month, 1).getDay() + 6) % 7;
    const gridStart = new Date(year, month, 1 - startDow);
    const todayKey = dateKey(new Date());
    const cells: any[] = [];
    for (let i = 0; i < 42; i++) {
      const d = new Date(gridStart);
      d.setDate(gridStart.getDate() + i);
      const key = dateKey(d);
      cells.push({ date: key, dayNum: d.getDate(), inMonth: d.getMonth() === month, isToday: key === todayKey, isSelected: key === selKey, dots: this.dayDots(key) });
    }
    return { cells, label: `${year}年${month + 1}月` };
  },

  isOverdueTask(t: any) {
    if (t.is_overdue === true) return true;
    if (t.status !== 'pending' && t.status !== 'postponed') return false;
    const d = new Date(t.scheduled_at);
    if (isNaN(d.getTime())) return false;
    const todayStart = new Date();
    todayStart.setHours(0, 0, 0, 0);
    return d < todayStart;
  },

  filterTasks(key: string) {
    const f = this.data.filter;
    if (f === 'overdue') {
      return this.data.allTasks
        .filter((t: any) => this.isOverdueTask(t))
        .sort((a: any, b: any) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime());
    }
    let list = this.data.allTasks.filter((t: any) => t.dateKey === key);
    if (f === 'pending') list = list.filter((t: any) => t.status === 'pending' || t.status === 'postponed');
    else if (f === 'completed') list = list.filter((t: any) => t.status === 'completed' || t.status === 'skipped');
    return list;
  },

  rebuild() {
    const sel = this.data.selectedDate;
    const month = this.buildMonth(sel);
    this.setData({
      weekDays: this.buildWeek(sel),
      monthGrid: month.cells,
      monthLabel: month.label,
      dayTasks: this.filterTasks(sel),
    });
  },

  selectDate(e: any) {
    this.setData({ selectedDate: e.currentTarget.dataset.date });
    this.rebuild();
  },

  shiftWeek(delta: number) {
    const sel = parseKey(this.data.selectedDate);
    sel.setDate(sel.getDate() + delta * 7);
    this.setData({ selectedDate: dateKey(sel) });
    this.rebuild();
  },
  prevWeek() { this.shiftWeek(-1); },
  nextWeek() { this.shiftWeek(1); },

  shiftMonth(delta: number) {
    const sel = parseKey(this.data.selectedDate);
    const d = new Date(sel.getFullYear(), sel.getMonth() + delta, 1);
    this.setData({ selectedDate: dateKey(d) });
    this.rebuild();
  },
  prevMonth() { this.shiftMonth(-1); },
  nextMonth() { this.shiftMonth(1); },

  setWeek() { this.setData({ view: 'week' }); },
  setMonth() { this.setData({ view: 'month' }); },

  setFilter(e: any) {
    this.setData({ filter: e.currentTarget.dataset.f });
    this.rebuild();
  },

  backToday() {
    this.setData({ selectedDate: dateKey(new Date()) });
    this.rebuild();
  },

  async complete(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    if (this.data.completingId === id) return;
    this.setData({ completingId: id });
    try {
      await request(`/me/tasks/${id}/complete`, 'POST');
      this.setData({ allTasks: this.data.allTasks.map((t: any) => (t.id === id ? { ...t, status: 'completed', is_overdue: false, overdue_days: 0, catch_up_hint: '' } : t)) });
      this.rebuild();
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
    } finally {
      this.setData({ completingId: 0 });
    }
  },

  loadGrowth() {
    if (this.data.mode !== 'plant') return;
    const raw = wx.getStorageSync('pm_growth_' + this.data.plantId);
    const list = Array.isArray(raw) ? raw.slice().sort((a: any, b: any) => (b.createdAt || 0) - (a.createdAt || 0)) : [];
    this.setData({ growthRecords: list });
  },

  setSegment(e: any) {
    this.setData({ segment: e.currentTarget.dataset.seg });
  },

  openRecordSheet() {
    this.setData({ recordSheetVisible: true, recordPhoto: '', recordHeight: '', recordNote: '', recordError: '' });
  },
  closeRecordSheet() {
    this.setData({ recordSheetVisible: false });
  },
  noop() {},

  chooseGrowthPhoto() {
    wx.chooseMedia({
      count: 1, mediaType: ['image'], sourceType: ['album', 'camera'],
      success: (r: any) => {
        const temp = r.tempFiles && r.tempFiles[0] ? r.tempFiles[0].tempFilePath : '';
        this.setData({ recordPhoto: temp, recordError: '' });
      },
    });
  },

  onHeightInput(e: any) { this.setData({ recordHeight: e.detail.value }); },
  onNoteInput(e: any) { this.setData({ recordNote: e.detail.value }); },

  saveRecord() {
    if (!this.data.recordPhoto) {
      this.setData({ recordError: '请先选一张照片' });
      return;
    }
    const plantId = this.data.plantId;
    const record: any = {
      id: Date.now(),
      date: dateKey(new Date()),
      photo: this.data.recordPhoto,
      height: this.data.recordHeight,
      note: this.data.recordNote,
      createdAt: Date.now(),
    };
    try {
      const saved = wx.getFileSystemManager().saveFileSync(this.data.recordPhoto);
      record.photo = saved;
    } catch (error) {
      // 保存失败时退回临时路径，仍可展示
    }
    const key = 'pm_growth_' + plantId;
    const raw = wx.getStorageSync(key);
    const list = Array.isArray(raw) ? raw : [];
    list.push(record);
    try {
      wx.setStorageSync(key, list);
    } catch (error) {
      wx.showToast({ title: '保存失败，请重试', icon: 'none' });
      return;
    }
    this.setData({ recordSheetVisible: false });
    this.loadGrowth();
  },

  previewGrowth(e: any) {
    const url = e.currentTarget.dataset.url;
    if (url) wx.previewImage({ urls: [url] });
  },
});
