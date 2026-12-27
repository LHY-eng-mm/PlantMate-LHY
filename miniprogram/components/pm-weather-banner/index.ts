import { request } from '../../utils/api';

const RISK_ICON: Record<string, string> = { rain: 'drop', wind: 'wind', heat: 'sun', cold: 'sun' };

function pad(n: number) { return String(n).padStart(2, '0'); }
function fmtDateTime(iso: string) {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return `${d.getMonth() + 1}月${d.getDate()}日 ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
function inThreeDays() { return new Date(Date.now() + 3 * 24 * 60 * 60 * 1000).toISOString(); }

Component({
  data: {
    overview: null as any,
    sheetVisible: false,
    postponing: false,
    firstRisk: null as any,
    riskIcon: 'drop',
    riskTone: 'amber',
    adjustedCount: 0,
  },

  lifetimes: {
    attached() { this.fetch(); },
  },

  pageLifetimes: {
    show() { this.fetch(); },
  },

  methods: {
    async fetch() {
      try {
        const data = await request<any>('/weather/overview');
        const firstRisk = (data.risks && data.risks.length) ? data.risks[0] : null;
        const affected_tasks = (data.affected_tasks || []).map((t: any) => ({ ...t, dateLabel: fmtDateTime(t.scheduled_at) }));
        this.setData({
          overview: { ...data, affected_tasks },
          firstRisk,
          riskIcon: firstRisk ? (RISK_ICON[firstRisk.type] || 'sun') : 'drop',
          riskTone: firstRisk && firstRisk.level === 'danger' ? 'red' : 'amber',
        });
      } catch (e) {
        // 请求失败静默降级：隐藏横幅
        this.setData({ overview: null, firstRisk: null });
      }
    },

    openSheet() {
      if (!this.data.overview) return;
      this.setData({ sheetVisible: true });
      this.loadAdjustedCount();
    },
    closeSheet() { this.setData({ sheetVisible: false }); },
    noop() {},

    async loadAdjustedCount() {
      try {
        const list = await request<any[]>('/me/tasks/adjustments');
        const n = (list || []).filter((a: any) => a.reverted_at == null).length;
        this.setData({ adjustedCount: n });
      } catch (e) {
        this.setData({ adjustedCount: 0 });
      }
    },

    async postponeAll() {
      const tasks = (this.data.overview && this.data.overview.affected_tasks) || [];
      if (!tasks.length || this.data.postponing) return;
      this.setData({ postponing: true });
      const scheduled_at = inThreeDays();
      let ok = 0, fail = 0;
      for (const t of tasks) {
        try {
          await request(`/me/tasks/${t.task_id}/postpone`, 'POST', { scheduled_at });
          ok += 1;
        } catch (e) {
          fail += 1;
        }
      }
      this.setData({ postponing: false, sheetVisible: false });
      if (fail === 0) {
        wx.showToast({ title: '已顺延', icon: 'success' });
      } else {
        wx.showToast({ title: `已顺延 ${ok} 项，${fail} 项失败`, icon: 'none' });
      }
      this.triggerEvent('postponed');
      this.fetch();
    },
  },
});
