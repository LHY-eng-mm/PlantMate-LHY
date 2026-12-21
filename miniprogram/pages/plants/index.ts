import { apiOrigin, authHeader, ensureLogin, errorMessage, fileUrl, imageFor, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const CACHE_KEY = 'pm_plants_cache_v1';

function formatDate(iso: string) {
  const d = new Date(iso);
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
}

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    plants: [] as any[],
    uploadingId: 0,
    editShow: false,
    editPlantId: 0,
    editSpeciesName: '',
    editInitialNickname: '',
    editInitialLocation: '',
  },

  onShow() { applySenior(this); this.load(); },

  async load() {
    const cached = wx.getStorageSync(CACHE_KEY);
    if (cached && cached.length) {
      this.setData({ plants: this.mapPlants(cached), status: 'done' });
    } else {
      this.setData({ status: 'loading' });
    }
    try {
      await ensureLogin();
      const list = await request<any[]>('/me/plants');
      try { wx.setStorageSync(CACHE_KEY, list); } catch (_) {}
      this.setData({ plants: this.mapPlants(list), status: 'done' });
    } catch (e) {
      if (!this.data.plants.length) this.setData({ status: 'error' });
    }
  },

  mapPlants(list: any[]) {
    return list.map((p: any) => ({
      ...p,
      photo: p.photo_url ? fileUrl(p.photo_url) : imageFor(p.image_key),
      created_date: formatDate(p.created_at),
      uploading: false,
    }));
  },

  goAdd() { wx.navigateTo({ url: '/pages/add-plant/index' }); },
  goQuiz() { wx.navigateTo({ url: '/pages/questionnaire/index' }); },
  goAssistant() { wx.navigateTo({ url: '/pages/ai-assistant/index' }); },

  viewPlan(e: any) {
    const id = e.currentTarget.dataset.id;
    const name = e.currentTarget.dataset.name || '';
    wx.navigateTo({ url: `/pages/care-plan/index?id=${id}&nickname=${encodeURIComponent(name)}` });
  },

  personalCare(id: number, name: string) {
    wx.navigateTo({ url: `/pages/personal-care/index?id=${id}&nickname=${encodeURIComponent(name)}` });
  },

  onMore(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const name = e.currentTarget.dataset.name || '';
    wx.showActionSheet({
      itemList: ['个性化养护', '编辑档案', '更换照片', '移除植物'],
      success: (res) => {
        if (res.tapIndex === 0) this.personalCare(id, name);
        else if (res.tapIndex === 1) this.openEdit(id);
        else if (res.tapIndex === 2) this.pickPhoto(id, ['album', 'camera']);
        else if (res.tapIndex === 3) this.remove(id, name);
      },
    });
  },

  onPhotoTap(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const p = this.data.plants.find((x: any) => x.id === id);
    wx.showActionSheet({
      itemList: ['拍照', '从相册选择', '查看大图'],
      success: (res) => {
        if (res.tapIndex === 0) this.pickPhoto(id, ['camera']);
        else if (res.tapIndex === 1) this.pickPhoto(id, ['album']);
        else if (res.tapIndex === 2 && p && p.photo) wx.previewImage({ urls: [p.photo] });
      },
    });
  },

  pickPhoto(id: number, sourceType: any) {
    wx.chooseMedia({
      count: 1, mediaType: ['image'], sourceType,
      success: (res) => this.uploadPhoto(id, res.tempFiles[0].tempFilePath),
    });
  },

  uploadPhoto(id: number, tempPath: string) {
    this.setData({ uploadingId: id, plants: this.data.plants.map((p: any) => (p.id === id ? { ...p, uploading: true } : p)) });
    wx.uploadFile({
      url: apiOrigin() + `/me/plants/${id}/photo`,
      filePath: tempPath, name: 'file', header: authHeader(),
      success: (res) => {
        if (res.statusCode >= 400) { this.uploadFail(id); return; }
        try {
          const data = JSON.parse(res.data);
          const plants = this.data.plants.map((p: any) => (p.id === id ? { ...p, photo: fileUrl(data.photo_url), photo_url: data.photo_url, uploading: false } : p));
          this.setData({ uploadingId: 0, plants });
          try { wx.setStorageSync(CACHE_KEY, plants); } catch (_) {}
          wx.showToast({ title: '照片已更新', icon: 'success' });
          try { wx.vibrateShort({ type: 'light' }); } catch (_) {}
        } catch (e) { this.uploadFail(id); }
      },
      fail: () => this.uploadFail(id),
    });
  },

  uploadFail(id: number) {
    this.setData({ uploadingId: 0, plants: this.data.plants.map((p: any) => (p.id === id ? { ...p, uploading: false } : p)) });
    wx.showToast({ title: '上传失败', icon: 'none' });
  },

  openEdit(id: number) {
    const p = this.data.plants.find((x: any) => x.id === id);
    if (!p) return;
    this.setData({
      editShow: true,
      editPlantId: id,
      editSpeciesName: p.species_name,
      editInitialNickname: p.nickname,
      editInitialLocation: p.location_name,
    });
  },

  onEditClose() { this.setData({ editShow: false }); },

  onEditSubmitted(e: any) {
    const id = Number(e.detail.id);
    const plant = e.detail.plant;
    const plants = this.data.plants.map((p: any) => (p.id === id && plant ? { ...p, nickname: plant.nickname, location_name: plant.location_name } : p));
    this.setData({ editShow: false, plants });
    try { wx.setStorageSync(CACHE_KEY, plants); } catch (_) {}
  },

  async remove(id: number, name: string) {
    let pending = 0;
    try {
      const tasks = await request<any[]>(`/me/plants/${id}/tasks`).catch(() => []);
      pending = tasks.filter((t: any) => t.status === 'pending' || t.status === 'postponed').length;
    } catch (_) {}
    wx.showModal({
      title: '移除植物',
      content: `将移除"${name}"并取消其 ${pending} 项未完成养护任务，养护天数与照片将一并删除。`,
      confirmText: '移除',
      confirmColor: '#b3261e',
      success: async (r) => {
        if (!r.confirm) return;
        try {
          await request(`/me/plants/${id}`, 'DELETE');
          const plants = this.data.plants.filter((p: any) => p.id !== id);
          this.setData({ plants });
          try { wx.setStorageSync(CACHE_KEY, plants); } catch (_) {}
          wx.showToast({ title: '已移除', icon: 'success' });
        } catch (error) {
          wx.showToast({ title: errorMessage(error, '移除失败'), icon: 'none' });
        }
      },
    });
  },
});
