import { applySenior } from '../../utils/senior';
import { computePlans, GardenPlan } from '../../utils/garden-plans';
import { request, fileUrl, hasToken, errorMessage } from '../../utils/api';

const LAYER_ORDER = ['上层', '中层', '地被', '垂吊'];
const LEVEL_LABEL = ['简约', '清爽', '均衡', '丰富', '立体'];

function groupLayers(plants: any[]) {
  return LAYER_ORDER
    .map((layer) => ({ layer, plants: plants.filter((p: any) => p.layer === layer) }))
    .filter((g) => g.plants.length);
}

function decorate(plan: GardenPlan) {
  const plants = (plan.plants || []).map((p: any) => {
    const priceText = (p.unitPrice !== undefined && p.unitPrice !== null && p.subtotal !== undefined && p.subtotal !== null)
      ? `¥${p.unitPrice}/株 · 小计 ¥${p.subtotal}`
      : '';
    return { ...p, priceText };
  });

  const SCORE_META: Array<{ key: string; label: string }> = [
    { key: 'landscape', label: '景观' },
    { key: 'cost', label: '成本' },
    { key: 'difficulty', label: '难度' },
    { key: 'adaptation', label: '适配' },
    { key: 'pairing', label: '搭配' },
  ];
  const sb: any = (plan as any).scoreBreakdown;
  const scoreItems = sb ? SCORE_META.map((m) => ({ key: m.key, label: m.label, value: sb[m.key] })) : [];
  const scoreText = scoreItems.length ? scoreItems.map((s) => `${s.label} ${s.value}`).join(' · ') : '';

  const pairWarnings: string[] = (plan as any).pairWarnings || [];

  const budgetAmounts: any = (plan as any).budgetAmounts || null;
  const amountItems = budgetAmounts
    ? [
        { label: '植物', value: formatAmount(budgetAmounts.plant) },
        { label: '花盆', value: formatAmount(budgetAmounts.pot) },
        { label: '基质', value: formatAmount(budgetAmounts.soil) },
        { label: '安装', value: formatAmount(budgetAmounts.install) },
      ]
    : [];

  const layout: any = (plan as any).layout || null;
  const layoutText = layout ? `${layout.cols} 列 × ${layout.rows} 行 · ${layout.cells ? layout.cells.length : 0} 个种植位` : '';

  return {
    ...plan,
    layers: groupLayers(plants),
    petSafeText: plan.petSafe ? '宠物友好' : '部分需远离宠物',
    scoreItems,
    scoreText,
    pairWarnings,
    budgetAmounts,
    amountItems,
    layout,
    layoutText,
    applied: false,
    appliedAt: '',
    applyTip: '',
  };
}

function formatAmount(v: number | null | undefined): string {
  if (v === null || v === undefined) return '';
  return '¥' + String(Number(v.toFixed ? v.toFixed(2) : v)).replace(/\.00$/, '').replace(/(\.\d)0$/, '$1');
}

const POSTER_W = 750;
const POSTER_H = 1200;

function formatDate(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function wrapText(ctx: any, text: string, maxWidth: number): string[] {
  const lines: string[] = [];
  let line = '';
  for (const ch of text.split('')) {
    const test = line + ch;
    if (line && ctx.measureText(test).width > maxWidth) {
      lines.push(line);
      line = ch;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function drawRoundRect(ctx: any, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function drawPosterScene(ctx: any, W: number, H: number, plan: any) {
  const GREEN = '#287856';
  const DEEP = '#173F2D';
  const GRAY = '#37423D';
  const LIGHT = '#A7B5AE';

  ctx.fillStyle = '#FFFFFF';
  ctx.fillRect(0, 0, W, H);

  // 顶部品牌条
  ctx.fillStyle = GREEN;
  ctx.fillRect(0, 0, W, 150);
  ctx.fillStyle = '#FFFFFF';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'left';
  ctx.font = 'bold 40px sans-serif';
  ctx.fillText('PlantMate', 40, 76);
  ctx.font = '24px sans-serif';
  ctx.fillText('空中花园 · 定制方案', 40, 122);

  // 方案名
  ctx.textBaseline = 'alphabetic';
  ctx.textAlign = 'left';
  ctx.fillStyle = DEEP;
  ctx.font = 'bold 48px sans-serif';
  ctx.fillText(plan.name, 40, 230);

  // 价格
  ctx.fillStyle = GREEN;
  ctx.font = 'bold 72px sans-serif';
  ctx.fillText(`¥${plan.price}`, 40, 330);

  // 预估方案小标签
  const pillText = '预估方案';
  ctx.font = '24px sans-serif';
  const pillW = ctx.measureText(pillText).width + 40;
  drawRoundRect(ctx, W - 40 - pillW, 298, pillW, 44, 22);
  ctx.fillStyle = '#E3F0EA';
  ctx.fill();
  ctx.fillStyle = GREEN;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(pillText, W - 40 - pillW / 2, 321);

  // 分隔线
  ctx.strokeStyle = '#EEF4F0';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(40, 380);
  ctx.lineTo(W - 40, 380);
  ctx.stroke();

  // 植物层次
  let y = 432;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  const layers = plan.layers || [];
  layers.forEach((layer: any) => {
    ctx.fillStyle = GREEN;
    ctx.font = 'bold 30px sans-serif';
    ctx.fillText(layer.layer, 40, y);
    y += 48;
    const plantText = layer.plants.map((p: any) => `${p.name} ×${p.count}`).join('  ·  ');
    ctx.fillStyle = GRAY;
    ctx.font = '26px sans-serif';
    wrapText(ctx, plantText, W - 80).forEach((ln) => {
      ctx.fillText(ln, 40, y);
      y += 42;
    });
    y += 22;
  });

  // 指标
  y += 12;
  const metrics = [
    { v: plan.landscape, l: '景观指数' },
    { v: plan.difficulty, l: '养护难度' },
    { v: plan.petSafeText || (plan.petSafe ? '宠物友好' : '部分需远离宠物'), l: '宠物' },
  ];
  const colW = (W - 80) / 3;
  metrics.forEach((m, i) => {
    const cx = 40 + colW * i + colW / 2;
    ctx.fillStyle = DEEP;
    ctx.font = 'bold 34px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(String(m.v), cx, y);
    ctx.fillStyle = LIGHT;
    ctx.font = '24px sans-serif';
    ctx.fillText(m.l, cx, y + 40);
  });
  y += 88;

  // 底部：日期 + 免责声明（左侧，避开右下角小程序码区域）
  const reserved = 220 + 20;
  const maxW = W - 80 - reserved;
  ctx.textAlign = 'left';
  ctx.font = '22px sans-serif';
  ctx.fillStyle = LIGHT;
  const disclaimer = '本方案为 PlantMate 生成的预估方案，实际养护与花费请以实际情况为准。';
  const dLines = wrapText(ctx, disclaimer, maxW);
  const footY = H - 40 - dLines.length * 36 - 40;
  dLines.forEach((ln, i) => {
    ctx.fillText(ln, 40, footY + i * 36);
  });
  ctx.fillText(formatDate(new Date()), 40, footY + dLines.length * 36 + 8);
}

function drawBrand(ctx: any, W: number, H: number) {
  ctx.fillStyle = '#287856';
  ctx.textAlign = 'right';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 36px sans-serif';
  ctx.fillText('PlantMate', W - 40, H - 56);
}

Page({
  data: {
    budget: 1500,
    level: 3,
    levelLabel: '均衡',
    plans: [] as any[],
    comparing: [] as string[],
    compareVisible: false,
    comparePlans: [] as any[],
    listPlanId: '',
    listPlan: null as any,
    senior: false,
    generating: false,
    generatingId: '',
    offline: false,
    loading: false,
    layoutPlanId: '',
    layoutDetail: null as any,
    applyingId: '',
  },

  computeTimer: 0 as any,
  requestSeq: 0,

  onLoad() {
    applySenior(this);
    this.compute();
  },

  async compute() {
    const seq = (this.requestSeq = (this.requestSeq || 0) + 1);
    if (seq === this.requestSeq) this.setData({ loading: true });

    let plans: any[];
    let offline = false;

    if (!hasToken()) {
      plans = computePlans(this.data.budget, this.data.level).map(decorate);
      offline = true;
    } else {
      try {
        const res: any = await request<any>('/me/garden-plans/generate', 'POST', {
          budget: this.data.budget,
          level: this.data.level,
        });
        plans = (res.plans || []).map(decorate);
        offline = false;
      } catch (err) {
        plans = computePlans(this.data.budget, this.data.level).map(decorate);
        offline = true;
      }
    }

    if (this.requestSeq !== seq) return; // 竞态：非最新请求直接丢弃
    this.setData({ plans, offline, loading: false, layoutPlanId: '', layoutDetail: null });

    // 线上方案：异步回填应用状态（失败静默、离线不调用、防过期覆盖）
    if (!offline && hasToken()) {
      const schemeIds = plans.map((p: any) => p.schemeId).filter((v: any) => v);
      for (let i = 0; i < plans.length; i++) {
        const sid = plans[i].schemeId;
        if (!sid) continue;
        try {
          const st: any = await request<any>(`/me/garden-plans/${sid}/apply-status`);
          if (this.requestSeq !== seq) return;
          const next = this.data.plans.map((p: any) => {
            if (p.schemeId !== sid) return p;
            return {
              ...p,
              applied: !!st.applied,
              appliedAt: st.appliedAt || '',
              applyTip: st.applied ? '方案植物已在花园中' : '',
            };
          });
          this.setData({ plans: next });
        } catch (err) {
          // 静默忽略
        }
      }
    }
  },

  async onApplyPlan(e: any) {
    if (this.data.applyingId) return;
    const id = e.currentTarget.dataset.id;
    const plan = this.data.plans.find((p: any) => p.id === id);
    if (!plan || !plan.schemeId) return;
    if (plan.applied) {
      wx.navigateTo({ url: '/pages/care-plan/index' });
      return;
    }
    const confirm = await new Promise<boolean>((resolve) => {
      wx.showModal({
        title: '应用到我的花园',
        content: `将「${plan.name}」方案的 ${plan.totalCount} 株植物（预估价 ¥${plan.price}）加入我的植物并生成养护任务，是否继续？`,
        confirmText: '应用到花园',
        cancelText: '取消',
        success: (r: any) => resolve(!!r.confirm),
        fail: () => resolve(false),
      });
    });
    if (!confirm) return;
    this.setData({ applyingId: id });
    try {
      const res: any = await request<any>(`/me/garden-plans/${plan.schemeId}/apply`, 'POST');
      const tip = res.addedCount > 0
        ? `已添加 ${res.addedCount} 株 · 生成 ${res.taskCount} 项养护任务`
        : '方案植物已在花园中';
      this.setData({
        applyingId: '',
        plans: this.data.plans.map((p: any) => p.id === id ? { ...p, applied: true, appliedAt: res.appliedAt || '', applyTip: tip } : p),
      });
      wx.showToast({ title: '已应用到我的花园', icon: 'success' });
    } catch (err) {
      this.setData({ applyingId: '' });
      wx.showToast({ title: errorMessage(err, '应用失败，请重试'), icon: 'none' });
    }
  },

  toggleLayout(e: any) {
    const id = e.currentTarget.dataset.id;
    if (this.data.layoutPlanId === id) {
      this.setData({ layoutPlanId: '', layoutDetail: null });
    } else {
      this.setData({ layoutPlanId: id, layoutDetail: null });
    }
  },

  onZoneTap(e: any) {
    const detail = e.detail || {};
    const plants = detail.plants || [];
    const totalCount = plants.reduce((sum: number, p: any) => sum + (Number(p.count) || 0), 0);
    this.setData({ layoutDetail: { zone: detail.zone || '', plants, totalCount } });
  },

  onBudgetChange(e: any) {
    this.setData({ budget: Number(e.detail.value) });
    this.debounceCompute();
  },

  onLevelChange(e: any) {
    const level = Number(e.detail.value);
    this.setData({ level, levelLabel: LEVEL_LABEL[level - 1] || '均衡' });
    this.debounceCompute();
  },

  debounceCompute() {
    if (this.computeTimer) clearTimeout(this.computeTimer);
    this.computeTimer = setTimeout(() => this.compute(), 300);
  },

  onUnload() {
    if (this.computeTimer) clearTimeout(this.computeTimer);
    this.requestSeq = (this.requestSeq || 0) + 1;
  },

  toggleCompare(e: any) {
    const id = e.currentTarget.dataset.id;
    const comparing = this.data.comparing.slice();
    const idx = comparing.indexOf(id);
    if (idx >= 0) {
      comparing.splice(idx, 1);
    } else {
      if (comparing.length >= 2) {
        wx.showToast({ title: '最多选择 2 个方案', icon: 'none' });
        return;
      }
      comparing.push(id);
    }
    this.setData({ comparing });
  },

  openCompare() {
    if (this.data.comparing.length < 2) {
      wx.showToast({ title: '请选择 2 个方案', icon: 'none' });
      return;
    }
    const comparePlans = this.data.comparing
      .map((id) => this.data.plans.find((p: any) => p.id === id))
      .filter(Boolean);
    this.setData({ compareVisible: true, comparePlans });
  },

  closeCompare() { this.setData({ compareVisible: false }); },

  toggleList(e: any) {
    const id = e.currentTarget.dataset.id;
    if (this.data.listPlanId === id) {
      this.setData({ listPlanId: '', listPlan: null });
    } else {
      const listPlan = this.data.plans.find((p: any) => p.id === id) || null;
      this.setData({ listPlanId: id, listPlan });
    }
  },

  closeList() { this.setData({ listPlanId: '', listPlan: null }); },

  async onGeneratePoster(e: any) {
    if (this.data.generating) return;
    const id = e.currentTarget.dataset.id;
    const plan = this.data.plans.find((p: any) => p.id === id);
    if (!plan) return;
    this.setData({ generating: true, generatingId: id });

    let codeUrl = '';
    if (hasToken()) {
      try {
        const scene = plan.schemeId ? `g${plan.schemeId}` : 'share';
        const res: any = await request('/share/wxacode', 'POST', { page: 'pages/home/index', scene });
        codeUrl = res?.image_url || '';
      } catch (err) {
        codeUrl = '';
      }
    }

    try {
      const tempFilePath = await this.drawPoster(plan, codeUrl);
      this.savePoster(tempFilePath);
    } catch (err) {
      wx.showToast({ title: '海报生成失败，请重试', icon: 'none' });
    } finally {
      this.setData({ generating: false, generatingId: '' });
    }
  },

  drawPoster(plan: any, codeUrl: string): Promise<string> {
    return new Promise((resolve, reject) => {
      wx.createSelectorQuery()
        .select('#posterCanvas')
        .fields({ node: true, size: true })
        .exec((res) => {
          const canvas = res?.[0]?.node;
          if (!canvas) return reject(new Error('no canvas node'));
          const ctx = canvas.getContext('2d');
          canvas.width = POSTER_W;
          canvas.height = POSTER_H;
          drawPosterScene(ctx, POSTER_W, POSTER_H, plan);

          const finish = () => {
            wx.canvasToTempFilePath({
              canvas,
              destWidth: POSTER_W,
              destHeight: POSTER_H,
              fileType: 'png',
              success: (r: any) => resolve(r.tempFilePath),
              fail: reject,
            });
          };

          if (!codeUrl) {
            drawBrand(ctx, POSTER_W, POSTER_H);
            return finish();
          }

          const img = canvas.createImage();
          img.onload = () => {
            try {
              const size = 180;
              const x = POSTER_W - 40 - size;
              const y = POSTER_H - 40 - size;
              ctx.fillStyle = '#FFFFFF';
              ctx.fillRect(x - 12, y - 12, size + 24, size + 24);
              ctx.strokeStyle = '#EEF4F0';
              ctx.lineWidth = 2;
              ctx.strokeRect(x - 12, y - 12, size + 24, size + 24);
              ctx.drawImage(img, x, y, size, size);
            } catch (err) {
              drawBrand(ctx, POSTER_W, POSTER_H);
            }
            finish();
          };
          img.onerror = () => {
            drawBrand(ctx, POSTER_W, POSTER_H);
            finish();
          };
          img.src = fileUrl(codeUrl);
        });
    });
  },

  savePoster(tempFilePath: string) {
    const preview = () => wx.previewImage({ urls: [tempFilePath] });

    wx.getSetting({
      success: (res) => {
        if (res.authSetting['scope.writePhotosAlbum'] === false) {
          wx.showModal({
            title: '需要相册权限',
            content: '保存海报需要相册权限，是否前往设置开启？',
            confirmText: '去设置',
            success: (r) => {
              if (r.confirm) wx.openSetting();
              preview();
            },
            fail: preview,
          });
          return;
        }
        this.saveImage(tempFilePath, preview);
      },
      fail: () => {
        wx.showToast({ title: '可长按海报图片保存', icon: 'none' });
        preview();
      },
    });
  },

  saveImage(tempFilePath: string, preview: () => void) {
    wx.saveImageToPhotosAlbum({
      filePath: tempFilePath,
      success: () => {
        wx.showToast({ title: '已保存到相册', icon: 'success' });
        preview();
      },
      fail: (err: any) => {
        const msg = String(err?.errMsg || '');
        if (/auth\s*deny|auth\s*denied|authorize|permission/i.test(msg)) {
          wx.showModal({
            title: '需要相册权限',
            content: '保存海报需要相册权限，是否前往设置开启？',
            confirmText: '去设置',
            success: (r) => {
              if (r.confirm) wx.openSetting();
              preview();
            },
            fail: preview,
          });
        } else {
          wx.showToast({ title: '保存失败，可长按海报图片保存', icon: 'none' });
          preview();
        }
      },
    });
  },

  noop() {},
});
