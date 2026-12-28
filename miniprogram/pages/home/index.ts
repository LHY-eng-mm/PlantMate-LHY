import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const CACHE_KEY = 'pm_home_cache_v1';

const CARE_ICON: Record<string, string> = {
  watering: 'drop',
  fertilizing: 'flask',
  pruning: 'scissors',
  repotting: 'repot',
  setup: 'wind',
  check_shade: 'sun',
  check_cold: 'shield',
  check_fix: 'wind',
  checkup: 'calendar',
};

const CARE_LABEL: Record<string, string> = {
  watering: '浇水',
  fertilizing: '施肥',
  pruning: '修剪',
  repotting: '换盆',
  setup: '检查摆放位置',
  check_shade: '检查遮阴',
  check_cold: '检查防寒',
  check_fix: '检查花盆固定',
  checkup: '复查',
};

Page({
  data: {
    completed: null as null | boolean,
    status: 'loading' as 'loading' | 'error' | 'done',
    nickname: '植物搭子',
    todayLabel: '',
    taskGroups: [] as any[],
    saved: [] as any[],
    pendingTotal: 0,
    allDone: false,
    showRefreshBanner: false,
    processingTaskId: 0,
    todayTotal: 0,
    todayDone: 0,
    pendingCount: 0,
    doneCount: 0,
    postponedCount: 0,
    skippedCount: 0,
    pct: 100,
    overviewStatus: '',
    senior: false,
    overdueCount: 0,
    catchingUp: false,
    careStats: null as any,
    statsView: null as any,
    statsExpanded: false,
    nextTask: null as any,
    revertId: 0,
    savingsText: '',
  },

  async onShow() {
    applySenior(this);
    this.updateToday();
    const cached = wx.getStorageSync(CACHE_KEY);
    if (cached && typeof cached.completed === 'boolean') {
      this.setData({
        completed: cached.completed,
        taskGroups: cached.taskGroups || [],
        saved: cached.saved || [],
        nickname: cached.nickname || this.data.nickname,
        status: 'done',
        showRefreshBanner: false,
      });
      this.recomputeStats();
      this.updateBadge();
    } else {
      this.setData({ completed: null, status: 'loading', taskGroups: [], saved: [], showRefreshBanner: false });
    }
    this.refresh();
  },

  updateToday() {
    const now = new Date();
    const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
    this.setData({ todayLabel: `${now.getMonth() + 1}月${now.getDate()}日 ${week[now.getDay()]}` });
  },

  writeCache(payload: any) {
    try {
      const taskGroups = (payload.taskGroups || []).map((g: any) => ({
        ...g,
        tasks: (g.tasks || []).map((t: any) => {
          const { adjustText, adjustment, ...rest } = t;
          return rest;
        }),
      }));
      wx.setStorageSync(CACHE_KEY, { ...payload, taskGroups });
    } catch (_) {}
  },

  async refresh() {
    try {
      await ensureLogin();
      const [status, me] = await Promise.all([
        request<any>('/me/recommendations/status'),
        request<any>('/me').catch(() => null),
      ]);
      if (me && me.nickname) this.setData({ nickname: me.nickname });
      if (!status.completed) {
        const payload = { completed: false, taskGroups: [], saved: [], nickname: this.data.nickname };
        this.setData({ ...payload, status: 'done', showRefreshBanner: false, careStats: null, statsView: null, nextTask: null, savingsText: '' });
        this.writeCache(payload);
        this.recomputeStats();
        this.updateBadge();
        return;
      }
      const [saved, taskGroups, stats, next, savings] = await Promise.all([
        request<any[]>('/me/recommendations/saved'),
        request<any[]>('/me/tasks'),
        request<any>('/me/care/stats').catch(() => null),
        request<any>('/me/tasks/next').catch(() => null),
        request<any>('/me/care/savings').catch(() => null),
      ]);
      const mapped = this.mapData(saved, taskGroups);
      const payload = { completed: true, taskGroups: mapped.taskGroups, saved: mapped.saved };
      this.setData({ ...payload, status: 'done', showRefreshBanner: false, careStats: stats, statsView: this.buildStatsView(stats), nextTask: this.buildNextTask(next), savingsText: this.buildSavingsText(savings) });
      this.writeCache(payload);
      this.recomputeStats();
      this.updateBadge();
    } catch (error) {
      if (this.data.completed === true) {
        this.setData({ status: 'done', showRefreshBanner: true });
      } else if (this.data.completed === false) {
        this.setData({ status: 'done', showRefreshBanner: false });
      } else {
        this.setData({ status: 'error', showRefreshBanner: false });
      }
    }
  },

  retryRefresh() {
    this.setData({ showRefreshBanner: false });
    if (this.data.completed === null) this.setData({ status: 'loading' });
    this.refresh();
  },

  onWeatherPostponed() {
    this.refresh();
  },

  mapData(saved: any[], taskGroups: any[]) {
    return {
      saved: saved.map((item: any) => ({ ...item, id: item.plant.id, image: imageFor(item.image_key) })),
      taskGroups: taskGroups.map((group: any) => {
        const tasks = group.tasks.map((task: any) => ({
          ...task,
          icon: CARE_ICON[task.care_type] || 'leaf',
          label: CARE_LABEL[task.care_type] || '养护任务',
          sub: task.note || this.timeLabel(task.scheduled_at),
          adjustText: (task.adjustment && task.adjustment.reason) || '',
        }));
        const pending = tasks.filter((t: any) => t.status === 'pending' || t.status === 'postponed').length;
        return { ...group, image: imageFor(group.image_key), tasks, pending };
      }),
    };
  },

  timeLabel(scheduledAt: string) {
    if (!scheduledAt) return '';
    const d = new Date(scheduledAt);
    if (isNaN(d.getTime())) return '';
    const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    const now = new Date();
    if (d.toDateString() === now.toDateString()) return `今天 ${hm}`;
    return `${d.getMonth() + 1}月${d.getDate()}日 ${hm}`;
  },

  recomputeStats() {
    let pending = 0, done = 0, postponed = 0, skipped = 0;
    this.data.taskGroups.forEach((g: any) => {
      (g.tasks || []).forEach((t: any) => {
        if (t.status === 'pending') pending++;
        else if (t.status === 'completed') done++;
        else if (t.status === 'postponed') postponed++;
        else if (t.status === 'skipped') skipped++;
      });
    });
    const todayTotal = pending + done + postponed + skipped;
    const pct = todayTotal === 0 ? 100 : Math.round((done / todayTotal) * 100);
    const pendingTotal = pending + postponed;
    const allDone = this.data.taskGroups.length > 0 && pendingTotal === 0;
    let overviewStatus: string;
    if (todayTotal === 0) overviewStatus = '今日无待办';
    else if (pending > 0) overviewStatus = '今天还有 ' + pending + ' 项待办，完成后给植物说声谢谢';
    else overviewStatus = '今天的花园都照顾好啦';
    this.setData({
      pendingTotal, allDone,
      pendingCount: pending, doneCount: done, postponedCount: postponed, skippedCount: skipped,
      todayTotal, todayDone: done, pct, overviewStatus,
    });
    // 逾期统计（追加，不改既有公式）
    let overdueCount = 0;
    this.data.taskGroups.forEach((g: any) => {
      (g.tasks || []).forEach((t: any) => { if (this.isOverdueTask(t)) overdueCount++; });
    });
    this.setData({ overdueCount });
  },

  isOverdueTask(t: any) {
    if (t.status !== 'pending' && t.status !== 'postponed') return false;
    const d = new Date(t.scheduled_at);
    if (isNaN(d.getTime())) return false;
    const todayStart = new Date();
    todayStart.setHours(0, 0, 0, 0);
    return d < todayStart;
  },

  async onOverdueTap() {
    if (this.data.catchingUp) return;
    const ids: number[] = [];
    this.data.taskGroups.forEach((g: any) => {
      (g.tasks || []).forEach((t: any) => { if (this.isOverdueTask(t)) ids.push(t.id); });
    });
    if (!ids.length) return;
    wx.showActionSheet({
      itemList: ['今天补做', '同类合并', '跳过本次'],
      success: async (res) => {
        const strategy = res.tapIndex === 0 ? 'today' : res.tapIndex === 1 ? 'merge' : 'skip';
        this.setData({ catchingUp: true });
        try {
          await request('/me/tasks/catch-up', 'POST', { task_ids: ids, strategy });
          wx.showToast({ title: '已处理', icon: 'success' });
          await this.refresh();
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '处理失败'), icon: 'none' });
        } finally {
          this.setData({ catchingUp: false });
        }
      },
    });
  },

  buildStatsView(s: any) {
    if (!s) return null;
    const due = s.due_count || 0;
    const overdue = s.open_overdue_count || 0;
    const done = s.completed_count || 0;
    let hint: string;
    if (due === 0 && overdue === 0) hint = '近 30 天还没有应完成的养护任务，从今天开始记录吧';
    else if (due === 0 && overdue > 0) hint = `近 30 天暂无完成记录，当前有 ${overdue} 项逾期待处理`;
    else if (due > 0 && overdue > 0) hint = `近 30 天完成 ${done}/${due} 项，当前有 ${overdue} 项逾期待处理`;
    else hint = `近 30 天完成 ${done}/${due} 项，继续保持`;
    const plants = (s.by_plant || []).map((p: any) => ({
      id: p.user_plant_id,
      nickname: p.nickname,
      image: imageFor(p.image_key || 'plant-default'),
      text: p.due > 0 ? `完成 ${p.completed}/${p.due} 项` : '近 30 天暂无应完成',
      rateText: p.due > 0 ? Math.round(p.rate) + '%' : '—',
    }));
    const stages = (s.stage_summary || []).filter((x: any) => x.count > 0).map((x: any) => ({ label: x.label, count: x.count }));
    return {
      due, done, overdue,
      streak: s.streak_days || 0,
      skipped: s.skipped_count || 0,
      rateText: Math.round(s.completion_rate || 0) + '%',
      ratePct: Math.max(0, Math.min(100, Math.round(s.completion_rate || 0))),
      hint, plants, stages,
    };
  },

  async loadStats() {
    try {
      const s = await request<any>('/me/care/stats');
      this.setData({ careStats: s, statsView: this.buildStatsView(s) });
    } catch (e) {
      this.setData({ careStats: null, statsView: null });
    }
  },

  toggleStats() {
    this.setData({ statsExpanded: !this.data.statsExpanded });
  },

  buildNextTask(t: any) {
    if (!t) return null;
    const d = new Date(t.scheduled_at);
    let dateText = '';
    if (!isNaN(d.getTime())) dateText = `${d.getMonth() + 1}月${d.getDate()}日`;
    return {
      taskId: t.task_id,
      plantId: t.user_plant_id,
      nickname: t.nickname,
      careType: t.care_type,
      icon: CARE_ICON[t.care_type] || 'leaf',
      label: CARE_LABEL[t.care_type] || '养护',
      dateText,
      dayText: (t.days_until <= 1) ? '明天' : `${t.days_until} 天后`,
    };
  },

  goNextTask() {
    const nt = this.data.nextTask;
    if (!nt) return;
    wx.navigateTo({ url: `/pages/care-plan/index?id=${nt.plantId}&nickname=${encodeURIComponent(nt.nickname)}` });
  },

  buildSavingsText(s: any) {
    if (!s) return '';
    const n = Number(s.saved_watering_count) || 0;
    if (n <= 0) return '';
    const liters = Number(s.estimated_water_liters) || 0;
    const litersText = String(Math.round(liters * 10) / 10);
    return `本月因降雨减少 ${n} 次浇水，约省 ${litersText} L 水`;
  },

  updateBadge() {
    try {
      const pendingCount = this.data.taskGroups.reduce((sum: number, g: any) =>
        sum + g.tasks.filter((t: any) => t.status !== 'completed' && t.status !== 'skipped').length, 0);
      if (pendingCount > 0) wx.setTabBarBadge({ index: 0, text: String(pendingCount) });
      else wx.removeTabBarBadge({ index: 0 });
    } catch (_) {}
  },

  goQuiz() { wx.navigateTo({ url: '/pages/questionnaire/index' }); },
  goRecommend() { wx.switchTab({ url: '/pages/recommend/index' }); },
  goGardenPlan() { wx.navigateTo({ url: '/pages/garden-plan/index' }); },
  goCarePlanList() { wx.navigateTo({ url: '/pages/care-plan/index' }); },
  goAiAssistant() { wx.navigateTo({ url: '/pages/ai-assistant/index' }); },
  goEnvironment() { wx.navigateTo({ url: '/pages/environment/index' }); },
  goGrowthAlbum() { wx.navigateTo({ url: '/pages/growth-album/index' }); },

  openPlant(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const item = this.data.saved.find((s: any) => s.id === id);
    wx.navigateTo({ url: `/pages/plant-detail/index?id=${id}&saved=${item && item.saved ? 1 : 0}` });
  },

  openCarePlan(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const name = e.currentTarget.dataset.name || '';
    this.goCarePlan(id, name);
  },

  goCarePlan(id: number, name: string) {
    wx.navigateTo({ url: `/pages/care-plan/index?id=${id}&nickname=${encodeURIComponent(name)}` });
  },

  onTaskMore(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const plant = Number(e.currentTarget.dataset.plant);
    const name = e.currentTarget.dataset.name || '';
    wx.showActionSheet({
      itemList: ['延期 3 天', '跳过这次', '查看养护计划'],
      success: (res) => {
        if (res.tapIndex === 0) this.postpone(id);
        else if (res.tapIndex === 1) this.skip(id);
        else if (res.tapIndex === 2) this.goCarePlan(plant, name);
      },
    });
  },

  updateTask(id: number, patch: any) {
    const taskGroups = this.data.taskGroups.map((group: any) => {
      const tasks = group.tasks.map((t: any) => (t.id === id ? { ...t, ...patch } : t));
      return { ...group, tasks, pending: tasks.filter((t: any) => t.status === 'pending' || t.status === 'postponed').length };
    });
    this.setData({ taskGroups }, () => { this.recomputeStats(); this.updateBadge(); });
  },

  removeTask(id: number) {
    const taskGroups = this.data.taskGroups
      .map((group: any) => {
        const tasks = group.tasks.filter((t: any) => t.id !== id);
        return { ...group, tasks, pending: tasks.filter((t: any) => t.status === 'pending' || t.status === 'postponed').length };
      })
      .filter((group: any) => group.tasks.length);
    this.setData({ taskGroups }, () => { this.recomputeStats(); this.updateBadge(); });
  },

  async complete(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    if (this.data.processingTaskId === id) return;
    this.setData({ processingTaskId: id });
    try {
      await request(`/me/tasks/${id}/complete`, 'POST');
      try { wx.vibrateShort({ type: 'light' }); } catch (_) {}
      this.updateTask(id, { status: 'completed' });
      wx.showToast({ title: '已完成', icon: 'success' });
      this.loadStats();
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
    } finally { this.setData({ processingTaskId: 0 }); }
  },

  async revertAdjust(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    if (this.data.revertId === id || id <= 0) return;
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
    this.setData({ revertId: id });
    try {
      await request(`/me/tasks/${id}/revert-adjustment`, 'POST');
      wx.showToast({ title: '已恢复原计划', icon: 'success' });
      await this.refresh();
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '恢复失败'), icon: 'none' });
    } finally {
      this.setData({ revertId: 0 });
    }
  },

  postpone(id: number) {
    if (this.data.processingTaskId === id) return;
    wx.showModal({
      title: '延期任务',
      content: '延期 3 天后再提醒你完成这项养护？',
      confirmText: '延期 3 天',
      success: async (r) => {
        if (!r.confirm) return;
        this.setData({ processingTaskId: id });
        try {
          const newDate = new Date(Date.now() + 3 * 24 * 60 * 60 * 1000).toISOString();
          await request(`/me/tasks/${id}/postpone`, 'POST', { scheduled_at: newDate });
          this.removeTask(id);
          wx.showToast({ title: '已延期 3 天', icon: 'success' });
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '延期失败'), icon: 'none' });
        } finally { this.setData({ processingTaskId: 0 }); }
      },
    });
  },

  skip(id: number) {
    if (this.data.processingTaskId === id) return;
    wx.showModal({
      title: '跳过任务',
      content: '确定跳过这项养护任务吗？',
      confirmColor: '#b3261e',
      success: async (r) => {
        if (!r.confirm) return;
        this.setData({ processingTaskId: id });
        try {
          await request(`/me/tasks/${id}/skip`, 'POST', {});
          this.updateTask(id, { status: 'skipped' });
          wx.showToast({ title: '已跳过', icon: 'success' });
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
        } finally { this.setData({ processingTaskId: 0 }); }
      },
    });
  },
});
