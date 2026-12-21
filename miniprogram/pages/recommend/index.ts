import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

const DIFFICULTY: Record<string, { label: string; cls: string }> = {
  easy: { label: '易', cls: 'easy' },
  medium: { label: '中', cls: 'medium' },
  hard: { label: '难', cls: 'hard' },
};

const LIGHT_LABEL: Record<string, string> = {
  low_to_bright_indirect: '耐阴', low_to_medium_indirect: '半阴',
  medium_indirect: '散射光', medium_to_bright_indirect: '明亮散射',
  bright_indirect: '明亮散射', bright_indirect_to_sun: '明亮+直射',
  bright_light: '明亮光照', bright_light_to_sun: '全日照',
};

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    cards: [] as any[],
    current: 0,
    changingId: 0,
    adding: false,
    sheetShow: false,
    sheetSpeciesId: 0,
    sheetSpeciesName: '',
    sheetInitialNickname: '',
  },

  onShow() { applySenior(this); this.load(); },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      const [rawCards, myPlants] = await Promise.all([
        request<any[]>('/me/recommendations'),
        request<any[]>('/me/plants').catch(() => []),
      ]);
      const ownedIds = new Set(myPlants.map((p: any) => p.species_id));
      const cards = rawCards.map((card: any) => {
        const diff = DIFFICULTY[card.plant.difficulty] || { label: card.plant.difficulty, cls: 'easy' };
        const reasons = card.reasons || [];
        return {
          ...card,
          id: card.plant.id,
          image: imageFor(card.image_key),
          owned: ownedIds.has(card.plant.id),
          difficultyLabel: diff.label,
          difficultyCls: diff.cls,
          lightLabel: LIGHT_LABEL[card.plant.light_level] || '',
          reasonsTop: reasons.slice(0, 3),
          hasMoreReasons: reasons.length > 3,
          reasonsOpen: false,
          careOpen: false,
        };
      });
      this.setData({ cards, status: 'done' });
    } catch (error) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },

  startQuiz() { wx.navigateTo({ url: '/pages/questionnaire/index' }); },

  change(e: any) { this.setData({ current: e.detail.current }); },

  showMore() {
    wx.showActionSheet({
      itemList: ['重新测评', '查看环境画像'],
      success: (res) => {
        if (res.tapIndex === 0) wx.navigateTo({ url: '/pages/questionnaire/index' });
        else if (res.tapIndex === 1) wx.navigateTo({ url: '/pages/environment/index' });
      },
    });
  },

  openDetail(e: any) {
    const card = this.data.cards.find((item: any) => item.plant.id === e.currentTarget.dataset.id);
    if (!card) return;
    wx.navigateTo({ url: `/pages/plant-detail/index?id=${card.plant.id}&saved=${card.saved ? 1 : 0}` });
  },

  toggleReasons(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    this.setData({
      cards: this.data.cards.map((c: any) => {
        if (c.plant.id !== id) return c;
        const open = !c.reasonsOpen;
        return { ...c, reasonsOpen: open, reasonsTop: open ? c.reasons : c.reasons.slice(0, 3) };
      }),
    });
  },

  toggleCare(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    this.setData({ cards: this.data.cards.map((c: any) => (c.plant.id === id ? { ...c, careOpen: !c.careOpen } : c)) });
  },

  async toggleSaved(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    if (this.data.changingId) return;
    const current = this.data.cards.find((item: any) => item.plant.id === id);
    if (!current) return;
    this.setData({ changingId: id });
    try {
      await request(`/me/recommendations/${id}/save`, current.saved ? 'DELETE' : 'POST');
      this.setData({ cards: this.data.cards.map((item: any) => (item.plant.id === id ? { ...item, saved: !item.saved } : item)) });
      wx.showToast({ title: current.saved ? '已取消收藏' : '已收藏', icon: 'success' });
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '操作失败'), icon: 'none' });
    } finally {
      this.setData({ changingId: 0 });
    }
  },

  onMainBtn() {
    const card = this.data.cards[this.data.current];
    if (!card) return;
    if (card.owned) { wx.switchTab({ url: '/pages/plants/index' }); return; }
    this.setData({
      sheetShow: true,
      sheetSpeciesId: card.plant.id,
      sheetSpeciesName: card.plant.common_name,
      sheetInitialNickname: card.plant.common_name,
    });
  },

  onSheetClose() { this.setData({ sheetShow: false }); },

  onSheetSubmitted(e: any) {
    const plant = e.detail.plant;
    const speciesId = Number((plant && plant.species_id) || this.data.sheetSpeciesId);
    this.setData({
      sheetShow: false,
      cards: this.data.cards.map((c: any) => (c.plant.id === speciesId ? { ...c, owned: true } : c)),
    });
  },
});
