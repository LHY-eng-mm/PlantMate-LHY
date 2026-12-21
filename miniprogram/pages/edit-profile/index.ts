import { apiOrigin, authHeader, ensureLogin, errorMessage, fileUrl, request } from '../../utils/api';

Page({
  data: {
    avatarUrl: '',
    avatarTemp: '',
    nickname: '',
    saving: false,
    dirty: false,
    loaded: false,
  },

  async onShow() {
    if (this.data.loaded) return;
    try {
      await ensureLogin();
      const user = await request<any>('/me');
      this.setData({
        nickname: user.nickname || '',
        avatarUrl: user.avatar_url ? fileUrl(user.avatar_url) : '',
        loaded: true,
      });
    } catch (_) {}
  },

  markDirty() {
    if (this.data.dirty) return;
    this.setData({ dirty: true });
    wx.enableAlertBeforeUnload({ message: '资料还没保存，确定离开吗？' });
  },

  onChooseAvatar(e: any) {
    this.setData({ avatarUrl: e.detail.avatarUrl, avatarTemp: e.detail.avatarUrl });
    this.markDirty();
  },

  onNicknameInput(e: any) {
    this.setData({ nickname: e.detail.value });
    this.markDirty();
  },

  async save() {
    if (this.data.saving) return;
    const nickname = this.data.nickname.trim();
    if (!nickname) {
      wx.showToast({ title: '昵称不能为空', icon: 'none' });
      return;
    }
    this.setData({ saving: true });
    try {
      if (this.data.avatarTemp) {
        await new Promise((resolve, reject) => {
          wx.uploadFile({
            url: apiOrigin() + '/me/avatar',
            filePath: this.data.avatarTemp,
            name: 'file',
            header: authHeader(),
            success: (res: any) => {
              const status = Number(res.statusCode || 0);
              if (status >= 200 && status < 300) return resolve(res);
              let detail = '';
              try {
                const data = JSON.parse(res.data);
                if (data && typeof data.detail === 'string') detail = data.detail;
              } catch (_) {}
              reject({ detail: detail || '头像上传失败' });
            },
            fail: reject,
          });
        });
      }
      await request('/me', 'PUT', { nickname });
      wx.showToast({ title: '已保存', icon: 'success' });
      wx.disableAlertBeforeUnload();
      setTimeout(() => wx.navigateBack(), 600);
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '保存失败'), icon: 'none' });
    } finally {
      this.setData({ saving: false });
    }
  },
});
