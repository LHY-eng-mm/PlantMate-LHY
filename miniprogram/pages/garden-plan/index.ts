import { applySenior } from '../../utils/senior';
import { computePlans, GardenPlan } from '../../utils/garden-plans';

const LAYER_ORDER = ['上层', '中层', '地被', '垂吊'];
const LEVEL_LABEL = ['简约', '清爽', '均衡', '丰富', '立体'];

function groupLayers(plants: any[]) {
  return LAYER_ORDER
    .map((layer) => ({ layer, plants: plants.filter((p: any) => p.layer === layer) }))
    .filter((g) => g.plants.length);
}

function decorate(plan: GardenPlan) {
  return {
    ...plan,
    layers: groupLayers(plan.plants),
    petSafeText: plan.petSafe ? '宠物友好' : '部分需远离宠物',
  };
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
  },

  computeTimer: 0 as any,

  onLoad() {
    applySenior(this);
    this.compute();
  },

  compute() {
    const plans = computePlans(this.data.budget, this.data.level).map(decorate);
    this.setData({ plans });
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

  noop() {},
});
