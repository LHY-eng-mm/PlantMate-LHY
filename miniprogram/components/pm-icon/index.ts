const NAMES = ['home','sparkle','plant','user','drop','sun','thermometer','flask','scissors','repot','calendar','clock','bell','check','camera','chat','send','book','shield','chart','edit','more','plus','chevron-right','chevron-left','close','paw','wind','leaf','image','trash','star'];
const TONES = ['gray','green','white','amber','red','blue','purple'];

Component({
  properties: {
    name: { type: String, value: 'leaf' },
    size: { type: Number, value: 40 },
    tone: { type: String, value: 'gray' }
  },
  data: { src: '' },
  observers: {
    'name, tone': function (name: string, tone: string) {
      this.applyIcon(name, tone);
    }
  },
  lifetimes: {
    attached() {
      this.applyIcon(this.data.name, this.data.tone);
    }
  },
  methods: {
    applyIcon(name: string, tone: string) {
      if (NAMES.indexOf(name) < 0) {
        this.setData({ src: '/assets/icons/leaf-gray.svg' });
        return;
      }
      const t = TONES.indexOf(tone) >= 0 ? tone : 'gray';
      this.setData({ src: `/assets/icons/${name}-${t}.svg` });
    },
    onError() {
      if (this.data.src !== '/assets/icons/leaf-gray.svg') {
        this.setData({ src: '/assets/icons/leaf-gray.svg' });
      }
    }
  }
});
