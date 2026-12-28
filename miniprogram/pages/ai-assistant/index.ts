import { ensureLogin, errorMessage, request, fileUrl, uploadImage } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const GREETING = '你好，我是 PlantMate 养护小助手，可以问我「黄叶怎么办」「多久浇水」「怎么施肥」等问题。我会结合你的植物档案给出建议。';
const IMAGE_REPLY = '照片已收到。当前版本还不能自动识别病征，请补充描述：哪片叶子、什么颜色、持续几天、近期浇水和光照情况。';

function fmtTime(iso?: string) {
  const d = iso ? new Date(iso) : new Date();
  if (isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (d.toDateString() === new Date().toDateString()) return hm;
  return `${d.getMonth() + 1}月${d.getDate()}日 ${hm}`;
}

function diagView(d: any) {
  const severityLabelMap: any = { low: '轻微', medium: '中等', high: '较严重' };
  return {
    status: d.status,
    symptomsText: (d.symptoms || []).join('、'),
    candidates: (d.candidates || []).map((c: any) => ({
      name: c.name,
      reason: c.reason || '',
      severity: c.severity || 'medium',
      severityLabel: severityLabelMap[c.severity] || '中等',
      confidencePct: Math.round((Number(c.confidence) || 0) * 100),
    })),
    careAdvice: d.care_advice || '',
    reviewPending: !!(d.review_status === 'pending' || d.need_review),
    diagnosisId: d.diagnosis_id || 0,
    message: d.message || '',
  };
}

Page({
  data: {
    messages: [{ role: 'assistant', text: GREETING, source: '', sources: null, time: '' }] as any[],
    input: '',
    sending: false,
    conversationId: 0,
    conversations: [] as any[],
    historyVisible: false,
    scrollIntoView: '',
    sourceSheetVisible: false,
    sourceList: [] as any[],
  },

  onShow() { applySenior(this); this.loadConversations(); },

  async loadConversations() {
    try {
      await ensureLogin();
      const list = await request<any[]>('/me/ai/conversations');
      this.setData({ conversations: list.map((c: any) => ({ ...c, time_label: fmtTime(c.updated_at || c.created_at) })) });
    } catch (_) {}
  },

  toggleHistory() { this.setData({ historyVisible: !this.data.historyVisible }); },

  newConversation() {
    this.setData({
      conversationId: 0,
      historyVisible: false,
      messages: [{ role: 'assistant', text: GREETING, source: '', sources: null, time: '' }],
      input: '',
      scrollIntoView: '',
    });
  },

  async openConversation(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    try {
      const msgs = await request<any[]>(`/me/ai/conversations/${id}/messages`);
      const messages = msgs.map((m: any) => ({ role: m.role, text: m.content, source: m.source || '', sources: m.sources || null, time: fmtTime(m.created_at) }));
      this.setData({ conversationId: id, historyVisible: false, messages });
      this.scrollTo(messages.length - 1);
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '加载会话失败'), icon: 'none' });
    }
  },

  deleteConversation(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    wx.showModal({
      title: '删除聊天记录',
      content: '删除后无法恢复，是否继续？',
      confirmColor: '#b42318',
      success: async (r) => {
        if (!r.confirm) return;
        try {
          await request(`/me/ai/conversations/${id}`, 'DELETE');
          this.setData({ conversations: this.data.conversations.filter((item: any) => item.id !== id) });
          if (this.data.conversationId === id) this.newConversation();
          wx.showToast({ title: '已删除', icon: 'success' });
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '删除失败'), icon: 'none' });
        }
      },
    });
  },

  onInput(e: any) { this.setData({ input: e.detail.value }); },

  scrollTo(index: number) {
    wx.nextTick(() => this.setData({ scrollIntoView: 'msg-' + index }));
  },

  quickAsk(e: any) { this.send(e.currentTarget.dataset.q); },

  async send(question?: any) {
    const raw = typeof question === 'string' ? question : this.data.input;
    const q = (raw || '').trim();
    if (!q || this.data.sending) return;
    const now = fmtTime();
    const messages = [...this.data.messages, { role: 'user', text: q, time: now }];
    const typingIndex = messages.length;
    messages.push({ role: 'assistant', typing: true });
    this.setData({ messages, input: '', sending: true });
    this.scrollTo(typingIndex);
    try {
      await ensureLogin();
      const res = await request<any>('/me/ai/ask', 'POST', { question: q, conversation_id: this.data.conversationId || undefined });
      const next = this.data.messages.map((m: any, i: number) => (i === typingIndex
        ? { role: 'assistant', text: res.answer, source: res.source || '', sources: res.sources || null, time: fmtTime() }
        : m));
      this.setData({ conversationId: res.conversation_id, messages: next });
      this.scrollTo(next.length - 1);
      this.loadConversations();
    } catch (error) {
      const failed = this.data.messages.filter((m: any, i: number) => i !== typingIndex);
      failed.push({ role: 'error', text: '发送失败', retry: q, time: fmtTime() });
      this.setData({ messages: failed });
      this.scrollTo(failed.length - 1);
    } finally {
      this.setData({ sending: false });
    }
  },

  retrySend(e: any) {
    const q = e.currentTarget.dataset.q;
    this.setData({ messages: this.data.messages.filter((m: any) => m.role !== 'error') }, () => this.send(q));
  },

  choosePhoto() {
    wx.chooseMedia({
      count: 1, mediaType: ['image'], sourceType: ['album', 'camera'],
      success: (res) => {
        if (this.data.sending) return;
        const path = res.tempFiles[0].tempFilePath;
        const userIndex = this.data.messages.length;
        const messages = [
          ...this.data.messages,
          { role: 'user', image: path, text: '', time: fmtTime() },
          { role: 'assistant', typing: true },
        ];
        this.setData({ messages, sending: true });
        this.scrollTo(messages.length - 1);
        (async () => {
          let uploaded: any = null;
          try {
            await ensureLogin();
            uploaded = await uploadImage(path, '/me/ai/images');
            const afterUpload = this.data.messages.map((m: any, i: number) => {
              if (i === userIndex) return { ...m, image: fileUrl(uploaded.image_url), localImage: path };
              if (i === userIndex + 1) return { role: 'assistant', text: '照片已上传，正在识别生长异常…', source: '', sources: null, jobId: uploaded.job_id, imageUrl: uploaded.image_url, time: fmtTime() };
              return m;
            });
            this.setData({ messages: afterUpload });
            this.scrollTo(afterUpload.length - 1);
          } catch (error) {
            const failed = this.data.messages.map((m: any, i: number) => (i === userIndex + 1
              ? { role: 'assistant', text: IMAGE_REPLY, source: '', sources: null, time: fmtTime() }
              : m));
            this.setData({ messages: failed });
            this.scrollTo(failed.length - 1);
            return;
          }
          try {
            const res = await request<any>('/me/ai/diagnosis', 'POST', { recognition_job_id: uploaded.job_id });
            const next = this.data.messages.map((m: any, i: number) => {
              if (i !== userIndex + 1) return m;
              if (res.status === 'succeeded') {
                return { role: 'assistant', text: '已完成照片诊断，结果仅供参考，不作为确诊依据：', diagnosis: diagView(res), source: '', sources: null, jobId: uploaded.job_id, diagnosisId: res.diagnosis_id, time: fmtTime() };
              }
              return { role: 'assistant', text: res.message || '照片诊断暂不可用，请稍后重试，或补充描述症状。', source: '', sources: null, time: fmtTime() };
            });
            this.setData({ messages: next });
            this.scrollTo(next.length - 1);
          } catch (error) {
            const failed = this.data.messages.map((m: any, i: number) => (i === userIndex + 1
              ? { role: 'assistant', text: '照片诊断暂不可用，请稍后重试，或补充描述症状。', source: '', sources: null, time: fmtTime() }
              : m));
            this.setData({ messages: failed });
            this.scrollTo(failed.length - 1);
          } finally {
            this.setData({ sending: false });
          }
        })();
      },
    });
  },

  openSource(e: any) {
    const msg = this.data.messages[e.currentTarget.dataset.i];
    const sources = (msg && msg.sources) || [];
    this.setData({ sourceSheetVisible: true, sourceList: sources.slice(0, 3) });
  },
  closeSource() { this.setData({ sourceSheetVisible: false }); },
  noop() {},

  async scheduleFollowup(e: any) {
    const i = Number(e.currentTarget.dataset.i);
    const msg = this.data.messages[i];
    if (!msg || !msg.diagnosis || msg.followupLoading || msg.followupDone) return;
    const diagId = msg.diagnosisId || (msg.diagnosis && msg.diagnosis.diagnosisId);
    if (!diagId) return;
    const patch = (p: any) => this.setData({ [`messages[${i}]`]: { ...this.data.messages[i], ...p } });
    patch({ followupLoading: true });
    try {
      await ensureLogin();
      const res: any = await request<any>(`/me/ai/diagnosis/${diagId}/followup`, 'POST');
      const m = String(res.scheduled_at || '').match(/^\d{4}-(\d{2})-(\d{2})/);
      const dateText = m ? `${Number(m[1])}月${Number(m[2])}日` : '';
      patch({ followupLoading: false, followupDone: true, followupTip: dateText ? `已加入养护日历（${dateText}）· 查看养护日历 ›` : '已加入养护日历 · 查看养护日历 ›' });
      wx.showToast({ title: '已加入养护日历', icon: 'success' });
    } catch (error) {
      patch({ followupLoading: false });
      wx.showToast({ title: errorMessage(error, '添加复查失败'), icon: 'none' });
    }
  },

  goCarePlanFromDiag() {
    wx.navigateTo({ url: '/pages/care-plan/index' });
  },
});
