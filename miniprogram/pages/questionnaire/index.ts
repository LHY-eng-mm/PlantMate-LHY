import { ensureLogin, errorMessage, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const DRAFT_KEY = 'pm_quiz_draft_v1';
const UNLOAD_MSG = '测评还没完成，退出后本次作答不会保存';

// 题目 code -> pm-icon 图标名（不再渲染题目里的 emoji）
const CODE_ICON: Record<string, string> = {
  room: 'home', light: 'sun', direct_sun: 'sun', ventilation: 'wind',
  experience: 'leaf', care_time: 'clock', watering: 'drop',
  has_pet: 'paw', temperature: 'thermometer', preference: 'sparkle',
  floor_level: 'home', orientation: 'sun', wind_exposure: 'wind', railing_safety: 'shield',
};

// 后端 EnvironmentProfileOut 字段名与题目 code 完全一致（has_pet 为 bool，需转 yes/no）
const ENV_FIELD_MAP: Record<string, string> = {
  room: 'room', light: 'light', direct_sun: 'direct_sun', ventilation: 'ventilation',
  experience: 'experience', care_time: 'care_time', watering: 'watering',
  has_pet: 'has_pet', temperature: 'temperature', preference: 'preference',
  floor_level: 'floor_level', orientation: 'orientation', wind_exposure: 'wind_exposure',
  railing_safety: 'railing_safety', garden_area_sqm: 'garden_area_sqm',
};

const STAGE_LABELS = ['空间环境', '养护习惯', '偏好与安全'];
const STEPS = ['检查光照 · 通风 · 温度', '校验宠物安全与养护难度'];

function iconFor(code: string): string {
  return CODE_ICON[code] || 'leaf';
}

function stageInfo(index: number, total: number) {
  let ranges: Array<[number, number]>;
  if (total === 10) ranges = [[0, 4], [4, 8], [8, 10]];
  else {
    const a = Math.ceil(total / 3);
    const b = Math.ceil((2 * total) / 3);
    ranges = [[0, a], [a, b], [b, total]];
  }
  for (let s = 0; s < 3; s++) {
    if (index >= ranges[s][0] && index < ranges[s][1]) return { stage: s + 1, label: STAGE_LABELS[s] };
  }
  return { stage: 3, label: STAGE_LABELS[2] };
}

Page({
  transitionTimer: 0 as any,
  stepTimer: 0 as any,
  data: {
    questions: [] as any[],
    total: 0,
    index: 0,
    current: null as any,
    answers: {} as Record<string, string>,
    stage: 1,
    stageLabel: STAGE_LABELS[0],
    progress: 0,
    submitting: false,
    answerLocked: false,
    isEdit: false,
    submitError: false,
    loadingStep: 0,
    loadError: false,
  },

  onLoad(options: any) {
    applySenior(this);
    const isEdit = options && options.mode === 'edit';
    this.setData({ isEdit });
    if (isEdit) wx.setNavigationBarTitle({ title: '修改环境画像' });
    this.load(isEdit);
  },

  async load(isEdit: boolean) {
    this.setData({ loadError: false });
    try {
      await ensureLogin();
      if (isEdit) {
        const [rows, profile] = await Promise.all([
          request<any[]>('/questionnaire/questions'),
          request<any>('/me/environment').catch(() => null),
        ]);
        const questions = this.normalize(rows);
        const answers = this.prefill(profile, questions);
        this.setData({
          questions, total: questions.length, current: questions[0] || null, answers,
          index: 0, stage: 1, stageLabel: STAGE_LABELS[0],
          progress: this.progressOf(answers, questions.length), answerLocked: false,
        });
      } else {
        const rows = await request<any[]>('/questionnaire/questions');
        const questions = this.normalize(rows);
        this.setData({
          questions, total: questions.length, current: questions[0] || null,
          index: 0, stage: 1, stageLabel: STAGE_LABELS[0], progress: 0,
        });
        this.maybeRestoreDraft();
      }
    } catch (error) {
      this.setData({ loadError: true });
    }
  },

  retryLoad() {
    this.load(this.data.isEdit);
  },

  normalize(rows: any[]) {
    return rows.map((q: any) => ({
      id: q.id,
      code: q.code,
      title: q.title,
      desc: q.description,
      icon: iconFor(q.code),
      options: (q.options || []).map((o: any) => ({ code: o.code, label: o.label })),
    }));
  },

  prefill(profile: any, questions: any[]) {
    const answers: Record<string, string> = {};
    if (!profile) return answers;
    questions.forEach((q) => {
      const field = ENV_FIELD_MAP[q.code];
      if (!field) return;
      const raw = (profile as any)[field];
      const value = field === 'has_pet'
        ? (raw ? 'yes' : 'no')
        : (raw === undefined || raw === null || raw === '' ? '' : String(raw));
      if (!value) return;
      // 仅当转换后的值在当前题目选项中存在时才预填，旧/非法值跳过留空
      const allowed = (q.options || []).map((o: any) => o.code);
      if (allowed.indexOf(value) < 0) return;
      answers[q.code] = value;
    });
    return answers;
  },

  progressOf(answers: Record<string, string>, total: number) {
    if (!total) return 0;
    const answered = Object.keys(answers).filter((k) => answers[k] !== undefined && answers[k] !== '').length;
    return Math.round((answered / total) * 100);
  },

  maybeRestoreDraft() {
    const draft = wx.getStorageSync(DRAFT_KEY);
    if (!draft || !draft.answers || !Object.keys(draft.answers).length) return;
    const questions = this.data.questions;
    const total = questions.length;
    // 只保留当前题目集合中仍存在的 code，避免后台增删题后出现“已答 n/total”超总数或进度>100%
    const codes: Record<string, boolean> = {};
    questions.forEach((q: any) => { codes[q.code] = true; });
    const filtered: Record<string, string> = {};
    Object.keys(draft.answers).forEach((k) => {
      if (codes[k] && draft.answers[k] !== undefined && draft.answers[k] !== '') filtered[k] = draft.answers[k];
    });
    const answered = Object.keys(filtered).length;
    if (!answered) { wx.removeStorageSync(DRAFT_KEY); return; }
    wx.showModal({
      title: '继续上次测评？',
      content: `已答 ${answered}/${total} 题`,
      confirmText: '继续',
      cancelText: '重新开始',
      success: (res) => {
        if (res.confirm) {
          let index = questions.length - 1;
          for (let i = 0; i < questions.length; i++) {
            if (filtered[questions[i].code] === undefined) { index = i; break; }
          }
          index = Math.max(0, Math.min(questions.length - 1, index));
          const stage = stageInfo(index, total);
          this.setData({
            answers: filtered, index, current: questions[index],
            stage: stage.stage, stageLabel: stage.label,
            progress: this.progressOf(filtered, total), answerLocked: false,
          });
          this.enableAlert();
        } else {
          wx.removeStorageSync(DRAFT_KEY);
          this.disableAlert();
        }
      },
    });
  },

  enableAlert() {
    if (this.data.isEdit) return;
    try { wx.enableAlertBeforeUnload({ message: UNLOAD_MSG }); } catch (_) {}
  },

  disableAlert() {
    try { wx.disableAlertBeforeUnload(); } catch (_) {}
  },

  writeDraft(answers: Record<string, string>, index: number) {
    try { wx.setStorageSync(DRAFT_KEY, { answers, index, updatedAt: Date.now() }); } catch (_) {}
  },

  leave() {
    this.disableAlert();
    wx.navigateBack();
  },

  onLater() {
    if (this.data.isEdit) { this.leave(); return; }
    this.writeDraft(this.data.answers, this.data.index);
    this.leave();
  },

  choose(e: any) {
    if (this.data.submitting || this.data.answerLocked) return;
    const currentIndex = this.data.index;
    const questions = this.data.questions;
    const question = questions[currentIndex];
    if (!question) return;
    const value = String(e.currentTarget.dataset.value);
    const answers = { ...this.data.answers, [question.code]: value };
    this.setData({ answers, answerLocked: true, submitError: false });
    this.enableAlert();
    if (!this.data.isEdit) this.writeDraft(answers, currentIndex);
    if (currentIndex >= questions.length - 1) {
      if (this.data.isEdit) { this.setData({ answerLocked: false }); return; }
      this.submit(answers);
      return;
    }
    this.transitionTimer = setTimeout(() => {
      const nextIndex = currentIndex + 1;
      const stage = stageInfo(nextIndex, questions.length);
      this.setData({
        index: nextIndex, current: questions[nextIndex],
        stage: stage.stage, stageLabel: stage.label,
        progress: this.progressOf(answers, questions.length), answerLocked: false,
      });
    }, 260);
  },

  back() {
    if (this.data.submitting || this.data.index === 0) return;
    if (this.transitionTimer) { clearTimeout(this.transitionTimer); this.transitionTimer = 0; }
    const questions = this.data.questions;
    const index = Math.max(0, this.data.index - 1);
    const stage = stageInfo(index, questions.length);
    this.setData({
      index, current: questions[index],
      stage: stage.stage, stageLabel: stage.label,
      progress: this.progressOf(this.data.answers, questions.length),
      answerLocked: false, submitError: false,
    });
  },

  startSteps() {
    this.setData({ loadingStep: 0 });
    this.stepTimer = setInterval(() => {
      this.setData({ loadingStep: this.data.loadingStep === 0 ? 1 : 0 });
    }, 800);
  },

  stopSteps() {
    if (this.stepTimer) { clearInterval(this.stepTimer); this.stepTimer = 0; }
  },

  saveEdit() {
    if (this.data.submitting) return;
    if (this.transitionTimer) { clearTimeout(this.transitionTimer); this.transitionTimer = 0; }
    this.setData({ answerLocked: false });
    this.submit(this.data.answers);
  },

  retrySubmit() {
    if (this.data.submitting) return;
    this.submit(this.data.answers);
  },

  async submit(answers: Record<string, string>) {
    const questions = this.data.questions;
    const missing = questions.filter((q: any) => answers[q.code] === undefined || answers[q.code] === '');
    if (missing.length) {
      const index = questions.indexOf(missing[0]);
      const stage = stageInfo(index, questions.length);
      this.setData({
        index, current: questions[index],
        stage: stage.stage, stageLabel: stage.label,
        progress: this.progressOf(answers, questions.length), answerLocked: false,
      });
      wx.showToast({ title: '请完成全部题目', icon: 'none' });
      return;
    }
    this.setData({ submitting: true, submitError: false });
    this.startSteps();
    try {
      if (this.data.isEdit) {
        await request('/me/environment', 'PUT', { answers });
        this.disableAlert();
        wx.showToast({ title: '环境画像已更新', icon: 'success' });
        setTimeout(() => this.leave(), 600);
      } else {
        await request('/me/recommendations', 'POST', { answers });
        wx.removeStorageSync(DRAFT_KEY);
        this.disableAlert();
        wx.switchTab({ url: '/pages/recommend/index' });
      }
    } catch (error) {
      this.setData({ submitError: true });
      wx.showToast({ title: errorMessage(error, this.data.isEdit ? '保存失败，请重试' : '生成失败，请重试'), icon: 'none', duration: 2000 });
    } finally {
      this.stopSteps();
      this.setData({ submitting: false, answerLocked: false });
    }
  },

  onUnload() {
    if (this.transitionTimer) clearTimeout(this.transitionTimer);
    this.stopSteps();
    this.disableAlert();
  },
});
