import { apiOrigin, authHeader, errorMessage, hasToken, loginWithWechat, request } from '../../utils/api';

Page({
  data: {
    agreed: false, loading: false, avatarUrl: '', avatarTemp: '', nickname: '',
    defaultAvatar: '/assets/plants/plant-default.jpg', sheetVisible: false,
    agreedError: false, shaking: false,
  },
  async onShow() {
    if (!hasToken()) return;
    try {
      const status = await request<any>('/me/recommendations/status');
      status.completed ? wx.switchTab({ url: '/pages/home/index' }) : wx.redirectTo({ url: '/pages/questionnaire/index' });
    } catch (_) {}
  },
  toggle() {
    this.setData({ agreed: !this.data.agreed, agreedError: false });
  },
  shake() {
    this.setData({ shaking: true });
    setTimeout(() => this.setData({ shaking: false }), 200);
  },
  openSheet() {
    if (!this.data.agreed) {
      this.setData({ agreedError: true });
      this.shake();
      return;
    }
    this.authorize();
  },
  closeSheet() { this.setData({ sheetVisible: false }); },
  onChooseAvatar(e: any) {
    this.setData({ avatarUrl: e.detail.avatarUrl, avatarTemp: e.detail.avatarUrl });
  },
  onNicknameInput(e: any) {
    this.setData({ nickname: e.detail.value });
  },
  async authorize() {
    if (this.data.loading) return;
    this.setData({ loading: true });
    try {
      const auth = await loginWithWechat();
      if (auth.is_new_user) {
        this.setData({ sheetVisible: true });
        return;
      }
      await this.finishLogin();
    } catch (error) {
      wx.showModal({ title: '登录未完成', content: errorMessage(error, '请检查网络后重试'), showCancel: false });
    } finally {
      this.setData({ loading: false });
    }
  },
  async finishLogin() {
    const status = await request<any>('/me/recommendations/status');
    status.completed ? wx.switchTab({ url: '/pages/home/index' }) : wx.redirectTo({ url: '/pages/questionnaire/index' });
  },
  async doLogin(nickname: string) {
    if (this.data.loading) return;
    this.setData({ loading: true });
    try {
      await loginWithWechat({ nickName: nickname });
      if (this.data.avatarTemp) {
        try {
          await new Promise((resolve, reject) => {
            wx.uploadFile({
              url: apiOrigin() + '/me/avatar',
              filePath: this.data.avatarTemp,
              name: 'file',
              header: authHeader(),
              success: resolve,
              fail: reject,
            });
          });
        } catch (_) { /* 头像上传失败不阻塞登录流程 */ }
      }
      await this.finishLogin();
    } catch (error) {
      wx.showModal({ title: '登录未完成', content: errorMessage(error, '请检查网络后重试'), showCancel: false });
    } finally {
      this.setData({ loading: false });
    }
  },
  login() {
    const nickname = (this.data.nickname || '').trim() || '植物搭子';
    this.doLogin(nickname);
  },
  skipProfile() {
    this.setData({ sheetVisible: false });
    this.doLogin('植物搭子');
  },
});
