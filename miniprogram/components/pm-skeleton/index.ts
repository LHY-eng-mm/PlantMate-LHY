Component({
  properties: {
    type: { type: String, value: 'card' },
    rows: { type: Number, value: 3 }
  },
  data: { rowList: [] as number[] },
  observers: {
    rows: function (rows: number) {
      this.buildRows(rows);
    }
  },
  lifetimes: {
    attached() {
      this.buildRows(this.data.rows);
    }
  },
  methods: {
    buildRows(rows: number) {
      const n = Math.max(1, rows || 1);
      const rowList: number[] = [];
      for (let i = 0; i < n; i++) rowList.push(i);
      this.setData({ rowList });
    }
  }
});
