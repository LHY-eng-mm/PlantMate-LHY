import { ensureLogin, fileUrl, imageFor, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

function monthDay(dateStr: string) {
  if (!dateStr) return '';
  const p = dateStr.split('-');
  if (p.length < 3) return dateStr;
  return `${Number(p[1])}月${Number(p[2])}日`;
}

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'done',
    plants: [] as any[],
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
      const plants = await request<any[]>('/me/plants');
      const withRecords = await Promise.all(
        plants.map(async (p: any) => {
          const records = await request<any[]>(`/me/plants/${p.id}/growth-records`).catch(() => [] as any[]);
          const latest = records && records.length ? records[0] : null;
          const hasRecords = !!latest;
          const latestPhoto = latest && latest.photo ? fileUrl(latest.photo) : '';
          let latestLine: string;
          if (!hasRecords) {
            latestLine = '还没有成长记录，去记录第一张';
          } else if (latest.height != null) {
            latestLine = `株高 ${latest.height} cm · 共 ${records.length} 条记录`;
          } else {
            latestLine = `共 ${records.length} 条记录`;
          }
          return {
            id: p.id,
            nickname: p.nickname,
            image: latestPhoto || imageFor(p.image_key || 'plant-default'),
            stageLabel: p.stage_label || '',
            recordCount: records.length,
            latestDateText: latest ? monthDay(latest.date) : '',
            latestLine,
            hasRecords,
          };
        })
      );
      this.setData({ plants: withRecords, status: 'done' });
    } catch (e) {
      this.setData({ status: 'error' });
    }
  },

  retry() { this.load(); },

  openAlbum(e: any) {
    const id = e.currentTarget.dataset.id;
    const nickname = e.currentTarget.dataset.nickname || '';
    wx.navigateTo({ url: `/pages/care-plan/index?id=${id}&nickname=${encodeURIComponent(nickname)}&segment=album` });
  },

  goAddPlant() { wx.navigateTo({ url: '/pages/add-plant/index' }); },
});
