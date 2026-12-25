import { ensureLogin, request } from '../../utils/api';
import { applySenior } from '../../utils/senior';

// 题目 code -> pm-icon 图标名（与问卷页保持一致）
const CODE_ICON: Record<string, string> = {
  room: 'home', light: 'sun', direct_sun: 'sun', ventilation: 'wind',
  experience: 'leaf', care_time: 'clock', watering: 'drop',
  has_pet: 'paw', temperature: 'thermometer', preference: 'sparkle',
  floor_level: 'home', orientation: 'sun', wind_exposure: 'wind', railing_safety: 'shield',
};

const GROUP_LABELS = ['空间与光照', '养护习惯', '偏好与安全'];
const SUMMARY_CODES = ['room', 'light', 'ventilation', 'has_pet'];
const SUMMARY_LABEL: Record<string, string> = {
  room: '位置', light: '光照', ventilation: '通风', has_pet: '宠物',
};

function iconFor(code: string): string {
  return CODE_ICON[code] || 'leaf';
}

function groupRanges(total: number): Array<[number, number]> {
  if (total === 10) return [[0, 4], [4, 8], [8, 10]];
  const a = Math.ceil(total / 3);
  const b = Math.ceil((2 * total) / 3);
  return [[0, a], [a, b], [b, total]];
}

Page({
  data: {
    status: 'loading' as 'loading' | 'error' | 'empty' | 'done',
    summary: [] as Array<{ text: string }>,
    groups: [] as Array<{ label: string; rows: Array<{ icon: string; label: string; value: string }> }>,
  },

  onShow() {
    applySenior(this);
    this.load();
  },

  async load() {
    this.setData({ status: 'loading' });
    try {
      await ensureLogin();
      const [profile, questions] = await Promise.all([
        request<any>('/me/environment'),
        request<any[]>('/questionnaire/questions'),
      ]);
      this.render(profile, questions);
    } catch (error: any) {
      const detail = error && error.detail ? String(error.detail) : '';
      if (detail.indexOf('还没有养护环境画像') >= 0) this.setData({ status: 'empty' });
      else this.setData({ status: 'error' });
    }
  },

  render(profile: any, questions: any[]) {
    // 选项 code -> 中文 label 映射：`题目code:选项code` -> label
    const optionLabel: Record<string, string> = {};
    questions.forEach((q: any) => {
      (q.options || []).forEach((o: any) => { optionLabel[`${q.code}:${o.code}`] = o.label; });
    });
    const valueOf = (code: string): string => {
      const raw = (profile as any)[code];
      if (code === 'has_pet') return raw ? 'yes' : 'no';
      return raw === undefined || raw === null || raw === '' ? '' : String(raw);
    };

    // 摘要胶囊：位置 / 光照 / 通风 / 宠物
    const summary = SUMMARY_CODES
      .map((code) => {
        const v = valueOf(code);
        if (!v) return null;
        const label = optionLabel[`${code}:${v}`];
        if (!label) return null;
        return { text: `${SUMMARY_LABEL[code]} ${label}` };
      })
      .filter((s): s is { text: string } => !!s);

    // 三张分组白卡
    const ranges = groupRanges(questions.length);
    const groups = GROUP_LABELS.map((label, gi) => {
      const range = ranges[gi] || [0, 0];
      const rows: Array<{ icon: string; label: string; value: string }> = [];
      for (let i = range[0]; i < range[1] && i < questions.length; i++) {
        const q = questions[i];
        const v = valueOf(q.code);
        if (!v) continue;
        const label = optionLabel[`${q.code}:${v}`];
        if (!label) continue;
        rows.push({ icon: iconFor(q.code), label: q.title, value: label });
      }
      return { label, rows };
    }).filter((g) => g.rows.length);

    const hasResidence = !!(profile.floor_level || profile.orientation || profile.wind_exposure || profile.railing_safety);
    this.setData({ status: 'done', summary, groups, hasResidence });
  },

  goQuiz() {
    wx.navigateTo({ url: '/pages/questionnaire/index' });
  },

  editProfile() {
    wx.navigateTo({ url: '/pages/questionnaire/index?mode=edit' });
  },
});
