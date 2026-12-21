const KEY = 'pm_senior_mode';

export function isSenior(): boolean {
  try { return !!wx.getStorageSync(KEY); } catch (_) { return false; }
}

export function setSenior(v: boolean) {
  try { wx.setStorageSync(KEY, v ? 1 : 0); } catch (_) {}
}

export function applySenior(page: any) {
  page.setData({ senior: isSenior() });
}
