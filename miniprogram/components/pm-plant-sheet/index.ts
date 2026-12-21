import { apiOrigin, authHeader, request } from '../../utils/api';

Component({
  properties: {
    show: { type: Boolean, value: false },
    mode: { type: String, value: 'create' }, // create | edit
    speciesId: { type: Number, value: 0 },
    speciesName: { type: String, value: '' },
    plantId: { type: Number, value: 0 },
    initialNickname: { type: String, value: '' },
    initialLocation: { type: String, value: '' },
  },
  data: {
    nickname: '',
    location: '',
    photoPath: '',
    submitting: false,
    errorText: '',
  },
  observers: {
    show(show: boolean) {
      if (show) {
        this.setData({
          nickname: this.data.initialNickname,
          location: this.data.initialLocation,
          photoPath: '',
          errorText: '',
        });
      }
    },
  },
  methods: {
    onNickname(e: any) { this.setData({ nickname: e.detail.value, errorText: '' }); },
    onLocation(e: any) { this.setData({ location: e.detail.value }); },
    choosePhoto() {
      wx.chooseMedia({
        count: 1, mediaType: ['image'], sourceType: ['album', 'camera'],
        success: (r) => this.setData({ photoPath: r.tempFiles[0].tempFilePath }),
      });
    },
    removePhoto() { this.setData({ photoPath: '' }); },
    close() { if (!this.data.submitting) this.triggerEvent('close'); },
    noop() {},
    async submit() {
      if (this.data.submitting) return;
      const nickname = this.data.nickname.trim();
      if (!nickname) { this.setData({ errorText: '请给植物起个名字' }); return; }
      this.setData({ submitting: true, errorText: '' });
      try {
        if (this.data.mode === 'edit') {
          const plant: any = await request(`/me/plants/${this.data.plantId}`, 'PUT', {
            nickname,
            location_name: this.data.location.trim() || '未命名位置',
          });
          wx.showToast({ title: '已保存', icon: 'success' });
          this.triggerEvent('submitted', { id: this.data.plantId, plant });
        } else {
          const plant: any = await request('/me/plants', 'POST', {
            species_id: this.data.speciesId,
            nickname,
            location_name: this.data.location.trim() || '未命名位置',
          });
          if (this.data.photoPath) {
            try {
              await new Promise((resolve, reject) => wx.uploadFile({
                url: apiOrigin() + `/me/plants/${plant.id}/photo`,
                filePath: this.data.photoPath, name: 'file', header: authHeader(),
                success: (res) => (res.statusCode < 400 ? resolve(res) : reject(res)),
                fail: reject,
              }));
            } catch (_) {}
          }
          wx.showToast({ title: '小绿已入住', icon: 'success' });
          this.triggerEvent('submitted', { id: plant.id, speciesId: plant.species_id, plant });
        }
        this.setData({ submitting: false });
      } catch (error) {
        this.setData({ submitting: false, errorText: this.data.mode === 'edit' ? '保存失败，请重试' : '建档失败，请重试' });
      }
    },
  },
});
