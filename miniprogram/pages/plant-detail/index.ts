import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const LIGHT_LABEL: Record<string, string> = {
  low_to_bright_indirect: '耐阴', low_to_medium_indirect: '半阴',
  medium_indirect: '散射光', medium_to_bright_indirect: '明亮散射',
  bright_indirect: '明亮散射', bright_indirect_to_sun: '明亮+直射',
  bright_light: '明亮光照', bright_light_to_sun: '全日照',
};

Page({
  data: {
    id: 0,
    status: 'loading' as 'loading' | 'error' | 'done',
    card: null as any,
    image: '',
    lightLabel: '',
    owned: false,
    saved: false,
    userPlantId: 0,
    userPlantNickname: '',
    changing: false,
    sheetShow: false,
    sheetSpeciesId: 0,
    sheetSpeciesName: '',
    sheetInitialNickname: '',
  },

  onLoad(options: any) {
    applySenior(this);
    const id = Number(options.id);
    if (!id) { this.setData({ status: 'error' }); return; }
    this.setData({ id });
    const cached = wx.getStorageSync('pm_card_' + id);
    if (cached && cached.plant) {
      this.applyCard(cached, null, false);
      this.setData({ status: 'done' });
    } else {
      this.setData({ status: 'loading' });
    }
    this.load();
  },

  async load() {
    const id = this.data.id;
    try {
      await ensureLogin();
      const [card, myPlants, savedList] = await Promise.all([
        request<any>(`/plants/${id}/recommendation-card`),
        request<any[]>('/me/plants').catch(() => []),
        request<any[]>('/me/recommendations/saved').catch(() => []),
      ]);
      try { wx.setStorageSync('pm_card_' + id, card); } catch (_) {}
      const ownedPlant = myPlants.find((p: any) => p.species_id === id);
      const saved = savedList.some((c: any) => c.plant && c.plant.id === id);
      this.applyCard(card, ownedPlant || null, saved);
      this.setData({ status: 'done' });
    } catch (error) {
      if (!this.data.card) this.setData({ status: 'error' });
    }
  },

  applyCard(card: any, ownedPlant: any, saved: boolean) {
    this.setData({
      card,
      image: imageFor(card.image_key),
      lightLabel: LIGHT_LABEL[card.plant.light_level] || '',
      owned: !!ownedPlant,
      userPlantId: ownedPlant ? ownedPlant.id : 0,
      userPlantNickname: ownedPlant ? ownedPlant.nickname : '',
      saved: !!saved,
    });
  },

  retry() { this.setData({ status: 'loading' }); this.load(); },

  async toggleSaved() {
    if (this.data.changing) return;
    this.setData({ changing: true });
    try {
      if (this.data.saved) {
        await request(`/me/recommendations/${this.data.id}/save`, 'DELETE');
        this.setData({ saved: false });
        wx.showToast({ title: '已取消收藏', icon: 'success' });
      } else {
        await request(`/me/recommendations/${this.data.id}/save`, 'POST');
        this.setData({ saved: true });
        wx.showToast({ title: '已收藏', icon: 'success' });
      }
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
    } finally {
      this.setData({ changing: false });
    }
  },

  onMainBtn() {
    if (this.data.owned) { wx.switchTab({ url: '/pages/plants/index' }); return; }
    if (!this.data.card) return;
    this.setData({
      sheetShow: true,
      sheetSpeciesId: this.data.id,
      sheetSpeciesName: this.data.card.plant.common_name,
      sheetInitialNickname: this.data.card.plant.common_name,
    });
  },

  goPlan() {
    if (!this.data.userPlantId) return;
    wx.navigateTo({ url: `/pages/care-plan/index?id=${this.data.userPlantId}&nickname=${encodeURIComponent(this.data.userPlantNickname)}` });
  },

  onSheetClose() { this.setData({ sheetShow: false }); },

  onSheetSubmitted(e: any) {
    const id = Number(e.detail.id);
    const plant = e.detail.plant;
    this.setData({
      sheetShow: false,
      owned: true,
      userPlantId: id,
      userPlantNickname: (plant && plant.nickname) || this.data.card.plant.common_name,
    });
  },
});
