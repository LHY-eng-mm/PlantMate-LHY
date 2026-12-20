const TYPES: any = {
  empty: '/assets/illustrations/empty.svg',
  error: '/assets/illustrations/error.svg',
  offline: '/assets/illustrations/offline.svg'
};

Component({
  properties: {
    type: { type: String, value: 'empty' },
    title: { type: String, value: '' },
    desc: { type: String, value: '' },
    actionText: { type: String, value: '' },
    secondaryText: { type: String, value: '' }
  },
  data: {
    illustration: TYPES.empty,
    titleText: '',
    descText: '',
    actionLabel: ''
  },
  observers: {
    'type, title, desc, actionText': function (type: string, title: string, desc: string, actionText: string) {
      this.applyState(type, title, desc, actionText);
    }
  },
  lifetimes: {
    attached() {
      this.applyState(this.data.type, this.data.title, this.data.desc, this.data.actionText);
    }
  },
  methods: {
    applyState(type: string, title: string, desc: string, actionText: string) {
      const t = TYPES[type] ? type : 'empty';
      this.setData({
        illustration: TYPES[t],
        titleText: title || (t === 'error' ? '加载失败' : ''),
        descText: desc || (t === 'error' ? '请检查网络后重试' : ''),
        actionLabel: actionText || (t === 'error' ? '重新加载' : '')
      });
    },
    onAction() {
      this.triggerEvent('action');
    },
    onSecondary() {
      this.triggerEvent('secondary');
    }
  }
});
