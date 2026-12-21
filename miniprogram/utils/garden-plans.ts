// 花园方案数据（纯前端演示）。植物名称与图片均来自项目真实种子数据（database/plantmate_complete.sql 的 plant_species）。
// 图片路径 /assets/plants/plant-NN.jpg 与物种 id 一一对应（如 id=1 绿萝 → plant-01.jpg）。

export interface GardenPlant {
  name: string;
  image: string;
  layer: string;
  count: number;
  petSafe: boolean;
}

export interface GardenPlan {
  id: string;
  name: string;
  price: number;
  layerCount: number;
  totalCount: number;
  speciesCount: number;
  landscape: number;
  difficulty: string;
  petSafe: boolean;
  plants: GardenPlant[];
  budget: { plant: number; pot: number; soil: number; install: number };
}

interface PlantDef { name: string; image: string; petSafe: boolean; }

const PLANT: Record<string, PlantDef> = {
  moneyTree: { name: '发财树', image: '/assets/plants/plant-08.jpg', petSafe: true },
  monstera: { name: '龟背竹', image: '/assets/plants/plant-05.jpg', petSafe: false },
  areca: { name: '散尾葵', image: '/assets/plants/plant-10.jpg', petSafe: true },
  parlorPalm: { name: '袖珍椰子', image: '/assets/plants/plant-11.jpg', petSafe: true },
  snake: { name: '虎尾兰', image: '/assets/plants/plant-03.jpg', petSafe: false },
  aloe: { name: '芦荟', image: '/assets/plants/plant-20.jpg', petSafe: false },
  jade: { name: '玉树', image: '/assets/plants/plant-21.jpg', petSafe: false },
  christmas: { name: '蟹爪兰', image: '/assets/plants/plant-23.jpg', petSafe: true },
  pothos: { name: '绿萝', image: '/assets/plants/plant-01.jpg', petSafe: false },
  bostonFern: { name: '波士顿蕨', image: '/assets/plants/plant-12.jpg', petSafe: true },
};

interface Tier {
  id: string;
  name: string;
  factor: number;
  landscape: number;
  difficulty: string;
  budget: { plant: number; pot: number; soil: number; install: number };
  plants: { key: string; layer: string }[];
}

const TIERS: Tier[] = [
  {
    id: 'economy', name: '经济', factor: 0.6, landscape: 3.4, difficulty: '低',
    budget: { plant: 55, pot: 20, soil: 14, install: 11 },
    plants: [
      { key: 'moneyTree', layer: '上层' },
      { key: 'parlorPalm', layer: '中层' },
      { key: 'snake', layer: '地被' },
      { key: 'pothos', layer: '垂吊' },
    ],
  },
  {
    id: 'comfort', name: '舒适', factor: 1, landscape: 4.2, difficulty: '中',
    budget: { plant: 60, pot: 18, soil: 12, install: 10 },
    plants: [
      { key: 'areca', layer: '上层' },
      { key: 'parlorPalm', layer: '中层' },
      { key: 'snake', layer: '地被' },
      { key: 'bostonFern', layer: '垂吊' },
    ],
  },
  {
    id: 'premium', name: '臻选', factor: 1.6, landscape: 4.8, difficulty: '中',
    budget: { plant: 62, pot: 17, soil: 11, install: 10 },
    plants: [
      { key: 'areca', layer: '上层' },
      { key: 'monstera', layer: '上层' },
      { key: 'parlorPalm', layer: '中层' },
      { key: 'christmas', layer: '中层' },
      { key: 'aloe', layer: '地被' },
      { key: 'bostonFern', layer: '垂吊' },
    ],
  },
];

// 中层/垂吊不可用时的降级层次
const FALLBACK: Record<string, string> = { 中层: '上层', 垂吊: '地被' };

function activeLayers(level: number): string[] {
  if (level <= 2) return ['上层', '地被'];
  if (level <= 4) return ['上层', '中层', '地被'];
  return ['上层', '中层', '地被', '垂吊'];
}

function totalFor(tierId: string, level: number): number {
  const l = Math.max(1, Math.min(5, level));
  if (tierId === 'economy') return 4;
  if (tierId === 'comfort') return l >= 5 ? 7 : (l >= 3 ? 6 : 5);
  return l >= 5 ? 11 : (l >= 4 ? 10 : (l >= 3 ? 9 : 8));
}

function landscapeFor(base: number, level: number): number {
  const l = Math.max(1, Math.min(5, level));
  const offset = (l - 3) * 0.15;
  return Math.min(5.0, Math.round((base + offset) * 10) / 10);
}

function priceFor(tier: Tier, budget: number): number {
  if (tier.id === 'premium') return Math.min(8000, Math.round((budget * tier.factor) / 50) * 50);
  return Math.round((budget * tier.factor) / 50) * 50;
}

export function computePlans(budget: number, level: number): GardenPlan[] {
  return TIERS.map((tier) => {
    const layers = activeLayers(level);
    const layerSet = new Set(layers);

    // 选择植物并分配层次（不可用层次降级）
    const assigned = tier.plants.map((p) => {
      let layer = p.layer;
      if (!layerSet.has(layer)) layer = FALLBACK[layer] || '地被';
      return { ...PLANT[p.key], layer, count: 1 };
    });

    const speciesCount = assigned.length;
    const totalCount = totalFor(tier.id, level);

    // 分配数量：基础数 + 余数逐个加 1
    const base = Math.floor(totalCount / speciesCount);
    let remainder = totalCount - base * speciesCount;
    const plants: GardenPlant[] = assigned.map((p) => {
      const count = base + (remainder > 0 ? 1 : 0);
      if (remainder > 0) remainder--;
      return { ...p, count };
    });

    const layerCount = new Set(plants.map((p) => p.layer)).size;

    return {
      id: tier.id,
      name: tier.name,
      price: priceFor(tier, budget),
      layerCount,
      totalCount,
      speciesCount,
      landscape: landscapeFor(tier.landscape, level),
      difficulty: tier.difficulty,
      petSafe: plants.every((p) => p.petSafe),
      plants,
      budget: tier.budget,
    };
  });
}
