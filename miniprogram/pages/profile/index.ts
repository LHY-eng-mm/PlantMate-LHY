import { ensureLogin, fileUrl, logout, request } from '../../utils/api';
import { applySenior, setSenior } from '../../utils/senior';

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    user: { nickname: '微信用户', avatar_url: '' },
    avatarDisplay: '',
    plantCount: '--',
    careDays: '--',
    wishCount: '--',
    senior: false,
  },

  onShow() {
    applySenior(this);
    this.load();
  },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      const user = await request<any>('/me');
      this.setData({ user, avatarDisplay: user.avatar_url ? fileUrl(user.avatar_url) : '' });
      const [plants, saved] = await Promise.all([
        request<any[]>('/me/plants').catch(() => null),
        request<any[]>('/me/recommendations/saved').catch(() => null),
      ]);
      this.setData({
        plantCount: plants ? String(plants.length) : '--',
        careDays: plants ? String(plants.reduce((s: number, p: any) => s + (p.care_days || 0), 0)) : '--',
        wishCount: saved ? String(saved.length) : '--',
        status: 'done',
      });
    } catch (error) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },

  goEdit() { wx.navigateTo({ url: '/pages/edit-profile/index' }); },
  goCarePlan() { wx.navigateTo({ url: '/pages/care-plan/index' }); },
  goRecommend() { wx.switchTab({ url: '/pages/recommend/index' }); },
  goEnvironment() { wx.navigateTo({ url: '/pages/environment/index' }); },
  goReminderSettings() { wx.navigateTo({ url: '/pages/reminder-settings/index' }); },
  quiz() { wx.navigateTo({ url: '/pages/questionnaire/index' }); },

  onSeniorChange(e: any) {
    const v = !!e.detail.value;
    setSenior(v);
    this.setData({ senior: v });
  },

  help() {
    wx.showModal({
      title: '帮助与反馈',
      content: '添加植物后会自动生成浇水、施肥等养护任务；在「养护日历」可查看并完成任务；开启提醒后可收到微信服务通知。',
      showCancel: false,
      confirmText: '知道了',
    });
  },

  about() {
    wx.showModal({
      title: '关于 PlantMate',
      content: 'PlantMate 植物推荐与养护管理系统\n版本 1.0.0\n提供植物测评、个性化推荐、养护提醒与 AI 养护助手。',
      showCancel: false,
      confirmText: '知道了',
    });
  },

  clear() {
    wx.showModal({
      title: '退出登录',
      content: '本机登录状态会清除，你的测评与收藏仍保存在当前微信账号中。',
      success: (r) => { if (r.confirm) logout(); },
    });
  },
});
