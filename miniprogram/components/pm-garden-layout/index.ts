const LAYER_CLASS: Record<string, string> = { 上层: 'up', 中层: 'mid', 地被: 'low', 垂吊: 'vine' };
const ROW_LABEL: Record<number, string> = { 2: '后排', 1: '中排', 0: '前排' };
const ZONE_BY_Y: Record<number, string> = { 2: '后排', 1: '中排', 0: '前排' };
const LEGEND_ORDER = ['上层', '中层', '地被', '垂吊'];

function initialOf(name: string): string {
  return name ? name.charAt(0) : '植';
}

function processLayout(layout: any) {
  if (!layout) return { hasData: false, cols: 3, rows: 3, gridRows: [] as any[], legend: [] as any[] };

  let cols = Number(layout.cols);
  if (cols !== 3 && cols !== 4) cols = 3;
  const rows = Number(layout.rows) || 3;
  const cells = Array.isArray(layout.cells) ? layout.cells : [];

  if (!cells.length) return { hasData: false, cols, rows, gridRows: [] as any[], legend: [] as any[] };

  // 按 (gridX, gridY) 分组；越界/非数字坐标忽略
  const bucket: Record<string, any[]> = {};
  const validCells: any[] = [];
  cells.forEach((cell: any) => {
    const x = Number(cell.gridX);
    const y = Number(cell.gridY);
    if (isNaN(x) || isNaN(y)) return;
    if (x < 0 || x >= cols || y < 0 || y >= rows) return;
    validCells.push({ ...cell, gridX: x, gridY: y });
    const key = `${x}-${y}`;
    if (!bucket[key]) bucket[key] = [];
    bucket[key].push({ ...cell, gridX: x, gridY: y });
  });

  // 逐行 y 从大到小（rows-1 → 0），行内 x 0..cols-1 全覆盖（空格也生成占位）
  const gridRows: any[] = [];
  const usedLayers = new Set<string>();
  for (let y = rows - 1; y >= 0; y--) {
    const rowCells: any[] = [];
    for (let x = 0; x < cols; x++) {
      const key = `${x}-${y}`;
      const plants = (bucket[key] || []).map((c: any) => ({
        ...c,
        initial: initialOf(c.name),
        layerClass: LAYER_CLASS[c.layer] || 'low',
        imgOk: true,
        imgKey: `${x}-${y}-${c.speciesId}`,
      }));
      const zones = Array.from(new Set(plants.map((p: any) => p.zone).filter(Boolean)));
      const zone = zones.length ? zones.join(' / ') : (ZONE_BY_Y[y] || '前排');
      plants.forEach((p: any) => usedLayers.add(p.layer));
      rowCells.push({ x, key, plants, hasPlants: plants.length > 0, zone });
    }
    gridRows.push({ y, label: ROW_LABEL[y] || '前排', cells: rowCells });
  }

  const legend = LEGEND_ORDER.filter((l) => usedLayers.has(l));
  return { hasData: true, cols, rows, gridRows, legend };
}

Component({
  properties: {
    layout: { type: Object, value: null },
  },

  data: {
    hasData: false,
    cols: 3,
    rows: 3,
    gridRows: [] as any[],
    legend: [] as any[],
    activeKey: '',
  },

  observers: {
    layout() { this.refresh(); },
  },

  lifetimes: {
    attached() { this.refresh(); },
  },

  imgPaths: {} as Record<string, string>,

  methods: {
    refresh() {
      const r = processLayout(this.data.layout);
      // 记录每个植物缩略图的 setData 路径，图片加载失败时可精确切换为首字占位
      const paths: Record<string, string> = {};
      r.gridRows.forEach((row: any, ri: number) => {
        row.cells.forEach((cell: any, ci: number) => {
          cell.plants.forEach((p: any, pi: number) => {
            paths[p.imgKey] = `gridRows[${ri}].cells[${ci}].plants[${pi}].imgOk`;
          });
        });
      });
      this.imgPaths = paths;
      this.setData({
        hasData: r.hasData, cols: r.cols, rows: r.rows,
        gridRows: r.gridRows, legend: r.legend, activeKey: '',
      });
    },

    onChipImgError(e: any) {
      const key = e.currentTarget.dataset.key;
      const path = key && this.imgPaths[key];
      if (path) this.setData({ [path]: false });
    },

    onCellTap(e: any) {
      const key = e.currentTarget.dataset.key;
      const x = Number(e.currentTarget.dataset.x);
      const y = Number(e.currentTarget.dataset.y);
      if (isNaN(x) || isNaN(y)) return;
      const row = (this.data.gridRows || []).find((r: any) => r.y === y);
      if (!row) return;
      const cell = row.cells.find((c: any) => c.x === x);
      if (!cell || !cell.hasPlants) return; // 空白格无动作
      this.setData({ activeKey: key });
      this.triggerEvent('zoneTap', {
        zone: cell.zone,
        gridX: x,
        gridY: y,
        plants: cell.plants.map((p: any) => ({
          speciesId: p.speciesId, name: p.name, image: p.image, layer: p.layer,
          zone: p.zone, gridX: p.gridX, gridY: p.gridY, count: p.count,
        })),
      });
    },
  },
});
