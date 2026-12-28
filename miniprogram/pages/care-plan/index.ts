import { ensureLogin, errorMessage, request, apiOrigin, authHeader, fileUrl } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const CARE_COLOR: Record<string, string> = {
  watering: '#2F7BB0', fertilizing: '#B45309', pruning: '#287856', repotting: '#6D4AA8',
  check_shade: '#C2410C', check_cold: '#2563EB', check_fix: '#5E7066',
  checkup: '#0F766E',
};
const CARE_ACTION: Record<string, string> = {
  watering: '浇水：检查盆土干湿后浇透',
  fertilizing: '施肥：按建议补充稀释肥液',
  pruning: '修剪：清理枯黄叶片并整理株形',
  repotting: '换盆：检查根系并更换合适盆土',
  setup: '摆放检查：确认光照与通风条件',
  check_shade: '检查遮阴：移到散射光处避开正午暴晒',
  check_cold: '检查防寒：移入室内或加盖保温，远离冷风口',
  check_fix: '检查花盆固定：加固高处花盆，必要时移入室内',
  checkup: '复查：对照照片诊断结果，观察症状是否缓解',
};
const CARE_LABEL: Record<string, string> = {
  watering: '浇水', fertilizing: '施肥', pruning: '修剪', repotting: '换盆', setup: '检查摆放位置',
  check_shade: '检查遮阴', check_cold: '检查防寒', check_fix: '检查花盆固定',
  checkup: '复查',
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
    growthOffline: false,
    savingRecord: false,
    editingRecordId: 0,
    nextPlan: null as any,
    revertingId: 0,
  },

  onLoad(options: any) {
    applySenior(this);
    const id = Number(options.id);
    const nickname = decodeURIComponent(options.nickname || '');
    const startSegment = options.segment === 'album' ? 'album' : 'calendar';
    this.setData({ mode: id ? 'plant' : 'global', plantId: id, nickname, segment: startSegment });
    this.syncTitle();
    this.load();
    this.loadGrowth();
  },

  syncTitle() {
    if (this.data.mode === 'plant') {
      wx.setNavigationBarTitle({ title: this.data.segment === 'album' ? '成长相册' : '养护日历' });
    } else {
      wx.setNavigationBarTitle({ title: '养护日历' });
    }
  },

  async load(keepDate?: string) {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      let allTasks: any[] = [];
      if (this.data.mode === 'plant') {
        const tasks = await request<any[]>(`/me/plants/${this.data.plantId}/tasks`);
        allTasks = tasks.map((t: any) => ({ ...t, user_plant_id: this.data.plantId, nickname: this.data.nickname }));
      } else {
        const groups = await request<any[]>('/me/tasks?days=30');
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
      this.setData({ selectedDate: keepDate || dateKey(new Date()) });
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
    const dayTasks = this.filterTasks(sel);
    const nextPlan = (dayTasks.length === 0 && this.data.filter === 'all') ? this.buildNextPlan(sel) : null;
    this.setData({
      weekDays: this.buildWeek(sel),
      monthGrid: month.cells,
      monthLabel: month.label,
      dayTasks,
      nextPlan,
    });
  },

  daysFromToday(key: string) {
    const todayStart = new Date();
    todayStart.setHours(0, 0, 0, 0);
    const target = parseKey(key);
    target.setHours(0, 0, 0, 0);
    const ms = target.getTime() - todayStart.getTime();
    return Math.round(ms / (24 * 60 * 60 * 1000));
  },

  buildNextPlan(selKey: string) {
    const todayKey = dateKey(new Date());
    const base = selKey > todayKey ? selKey : todayKey;
    const future = this.data.allTasks
      .filter((t: any) => (t.status === 'pending' || t.status === 'postponed') && t.dateKey > base)
      .sort((a: any, b: any) => {
        const da = new Date(a.scheduled_at).getTime();
        const db = new Date(b.scheduled_at).getTime();
        return da === db ? (a.id - b.id) : (da - db);
      });
    if (!future.length) return null;
    const targetKey = future[0].dateKey;
    const targets = future.filter((t: any) => t.dateKey === targetKey);
    const items = targets.slice(0, 3).map((t: any) => ({
      id: t.id,
      color: t.color,
      name: (this.data.mode === 'global' && t.nickname ? `${t.nickname} · ` : '') + (CARE_LABEL[t.care_type] || '养护'),
      timeLabel: t.timeLabel,
    }));
    const more = targets.length - items.length;
    const diff = this.daysFromToday(targetKey);
    const d = parseKey(targetKey);
    return {
      date: targetKey,
      dateText: `${d.getMonth() + 1}月${d.getDate()}日`,
      dayText: diff <= 1 ? '明天' : `${diff} 天后`,
      items,
      more,
    };
  },

  goNextPlan() {
    if (!this.data.nextPlan) return;
    this.setData({ selectedDate: this.data.nextPlan.date, filter: 'all' });
    this.rebuild();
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

  async revertAdjust(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    if (this.data.revertingId === id || id <= 0) return;
    const confirm = await new Promise<boolean>((resolve) => {
      wx.showModal({
        title: '恢复原计划时间',
        content: '将恢复系统自动调整前的安排，并移除调整说明。',
        confirmText: '恢复',
        success: (r: any) => resolve(!!r.confirm),
        fail: () => resolve(false),
      });
    });
    if (!confirm) return;
    this.setData({ revertingId: id });
    try {
      await request(`/me/tasks/${id}/revert-adjustment`, 'POST');
      wx.showToast({ title: '已恢复原计划', icon: 'success' });
      await this.load(this.data.selectedDate);
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '恢复失败'), icon: 'none' });
    } finally {
      this.setData({ revertingId: 0 });
    }
  },

  async loadGrowth() {
    if (this.data.mode !== 'plant') return;
    try {
      await ensureLogin();
      const list = await request<any[]>(`/me/plants/${this.data.plantId}/growth-records`);
      const mapped = (list || []).map((r: any) => ({
        id: r.id,
        date: r.date,
        photo: r.photo ? fileUrl(r.photo) : '',
        height: r.height == null ? '' : String(r.height),
        note: r.note || '',
        createdAt: Date.parse(r.createdAt) || 0,
        stage: r.stage || '',
        stageLabel: r.stageLabel || '',
      }));
      this.setData({ growthRecords: mapped, growthOffline: false });
    } catch (err) {
      const raw = wx.getStorageSync('pm_growth_' + this.data.plantId);
      const list = Array.isArray(raw) ? raw.slice().sort((a: any, b: any) => (b.createdAt || 0) - (a.createdAt || 0)) : [];
      this.setData({ growthRecords: list, growthOffline: true });
    }
  },

  setSegment(e: any) {
    this.setData({ segment: e.currentTarget.dataset.seg });
    this.syncTitle();
  },

  openRecordSheet() {
    this.setData({ recordSheetVisible: true, recordPhoto: '', recordHeight: '', recordNote: '', recordError: '', editingRecordId: 0 });
  },
  closeRecordSheet() {
    this.setData({ recordSheetVisible: false, editingRecordId: 0 });
  },
  noop() {},

  openEditRecord(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const record = this.data.growthRecords.find((r: any) => r.id === id);
    if (!record) return;
    this.setData({
      editingRecordId: id,
      recordSheetVisible: true,
      recordPhoto: record.photo || '',
      recordHeight: record.height || '',
      recordNote: record.note || '',
      recordError: '',
    });
  },

  async deleteRecord() {
    const id = this.data.editingRecordId;
    if (!id) return;
    const confirm = await new Promise<boolean>((resolve) => {
      wx.showModal({
        title: '删除记录',
        content: '删除后照片和记录将无法恢复，确定删除？',
        confirmText: '删除',
        confirmColor: '#B3261E',
        success: (r: any) => resolve(!!r.confirm),
        fail: () => resolve(false),
      });
    });
    if (!confirm) return;
    try {
      await request(`/me/plants/${this.data.plantId}/growth-records/${id}`, 'DELETE');
      this.setData({ recordSheetVisible: false, editingRecordId: 0 });
      await this.loadGrowth();
      wx.showToast({ title: '已删除', icon: 'success' });
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '删除失败'), icon: 'none' });
    }
  },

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

  async saveRecord() {
    if (this.data.savingRecord) return;
    if (!this.data.recordPhoto && !this.data.editingRecordId) {
      this.setData({ recordError: '请先选一张照片' });
      return;
    }
    const heightRaw = (this.data.recordHeight || '').trim();
    let heightNum: number | null = null;
    if (heightRaw !== '') {
      heightNum = Number(heightRaw);
      if (!isFinite(heightNum) || heightNum < 0 || heightNum > 1000) {
        this.setData({ recordError: '株高请输入 0-1000 之间的数字' });
        return;
      }
    }
    const note = (this.data.recordNote || '').trim();
    this.setData({ savingRecord: true, recordError: '' });
    const plantId = this.data.plantId;
    // 编辑分支：只调 PUT，不调上传、不做本地兜底
    if (this.data.editingRecordId) {
      try {
        const record = this.data.growthRecords.find((r: any) => r.id === this.data.editingRecordId);
        const recordDate = record ? record.date : dateKey(new Date());
        await request(`/me/plants/${plantId}/growth-records/${this.data.editingRecordId}`, 'PUT', {
          record_date: recordDate,
          height_cm: heightNum,
          note: note || null,
        });
        this.setData({ recordSheetVisible: false, editingRecordId: 0, growthOffline: false });
        await this.loadGrowth();
      } catch (error: any) {
        this.setData({ recordError: (error && typeof error.detail === 'string' && error.detail) || '保存失败，请重试' });
      } finally {
        this.setData({ savingRecord: false });
      }
      return;
    }
    try {
      // ① 上传照片
      const uploaded: any = await new Promise((resolve, reject) => {
        wx.uploadFile({
          url: apiOrigin() + `/me/plants/${plantId}/growth-photo`,
          filePath: this.data.recordPhoto,
          name: 'file',
          header: authHeader(),
          success: (res: any) => {
            try {
              const data = JSON.parse(res.data || '{}');
              if (res.statusCode < 400 && data.url) resolve(data);
              else reject({ statusCode: res.statusCode, detail: (data && data.detail) || '' });
            } catch (e) {
              reject({ statusCode: res.statusCode, detail: '' });
            }
          },
          fail: () => reject({ statusCode: 0, detail: '' }),
        });
      });
      // ② 创建记录
      await request(`/me/plants/${plantId}/growth-records`, 'POST', {
        record_date: dateKey(new Date()),
        photo_url: uploaded.url,
        height_cm: heightNum,
        note: note || null,
      });
      // ③ 本地兜底镜像
      const record: any = {
        id: Date.now(),
        date: dateKey(new Date()),
        photo: this.data.recordPhoto,
        height: heightRaw,
        note: note,
        createdAt: Date.now(),
      };
      try {
        const saved = wx.getFileSystemManager().saveFileSync(this.data.recordPhoto);
        record.photo = saved;
      } catch (e) {}
      try {
        const key = 'pm_growth_' + plantId;
        const raw = wx.getStorageSync(key);
        const list = Array.isArray(raw) ? raw : [];
        list.push(record);
        wx.setStorageSync(key, list);
      } catch (e) {}
      this.setData({ recordSheetVisible: false, growthOffline: false });
      await this.loadGrowth();
    } catch (error: any) {
      const statusCode = error && error.statusCode;
      if (statusCode >= 400 && statusCode < 500 && statusCode !== 401) {
        this.setData({ recordError: (error && error.detail) || '保存失败，请重试' });
        return;
      }
      // 回退旧本地保存逻辑
      const record: any = {
        id: Date.now(),
        date: dateKey(new Date()),
        photo: this.data.recordPhoto,
        height: heightRaw,
        note: note,
        createdAt: Date.now(),
      };
      try {
        const saved = wx.getFileSystemManager().saveFileSync(this.data.recordPhoto);
        record.photo = saved;
      } catch (e) {}
      const key = 'pm_growth_' + plantId;
      const raw = wx.getStorageSync(key);
      const list = Array.isArray(raw) ? raw : [];
      list.push(record);
      try {
        wx.setStorageSync(key, list);
      } catch (e) {
        wx.showToast({ title: '保存失败，请重试', icon: 'none' });
        return;
      }
      this.setData({ recordSheetVisible: false, growthOffline: true });
      await this.loadGrowth();
    } finally {
      this.setData({ savingRecord: false });
    }
  },

  previewGrowth(e: any) {
    const url = e.currentTarget.dataset.url;
    if (url) wx.previewImage({ urls: [url] });
  },
});
