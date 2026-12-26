import { apiOrigin, authHeader, errorMessage, imageFor, request } from '../../utils/api';

function lightAdvice(plant: any) {
  const level = String(plant.light_level || '').toLowerCase();
  const placeholders: any = {
    bright_indirect: '例如：东向窗边、明亮客厅（避开正午暴晒）',
    bright_indirect_to_sun: '例如：南向窗边（可适当晒上午太阳）',
    bright_light: '例如：南向或西向明亮窗边',
    bright_light_to_sun: '例如：南向阳台窗边（可晒到太阳）',
    low_to_bright_indirect: '例如：室内靠窗明亮处（避免直射）',
    low_to_medium_indirect: '例如：明亮客厅、距窗 1–2 米处',
    medium_indirect: '例如：东向窗边、明亮书桌旁',
    medium_to_bright_indirect: '例如：靠窗明亮处（避开强烈直射）',
  };
  const fallback: any = {
    bright_indirect: '适合明亮散射光，靠近窗边摆放并避开正午强光。',
    bright_indirect_to_sun: '需要明亮光线，可接受温和直射光，避免盛夏正午暴晒。',
    bright_light: '喜欢充足明亮光线，建议放在采光良好的窗边。',
    bright_light_to_sun: '喜欢充足光照，建议放在可获得直射阳光的位置。',
    low_to_bright_indirect: '喜欢明亮散射光，室内靠窗摆放即可，避免强烈直射。',
    low_to_medium_indirect: '耐半阴，放在室内明亮通风处，避免直射阳光。',
    medium_indirect: '适合柔和散射光，避免强烈直射阳光。',
    medium_to_bright_indirect: '适合中等至明亮散射光，靠近窗边并避免正午暴晒。',
  };
  return { tip: `${plant.common_name}：${plant.light_care || fallback[level] || '放在室内明亮通风处，避免强烈直射阳光。'}`, placeholder: placeholders[level] || '例如：客厅窗边、明亮书桌旁' };
}

Page({
  data: {
    nickname: '',
    location: '',
    photoPath: '',
    species: [] as any[],
    filteredSpecies: [] as any[],
    speciesQuery: '',
    speciesId: null as number | null,
    speciesName: '',
    speciesImage: '',
    speciesVisible: false,
    speciesLoadError: false,
    speciesTip: '',
    locationPlaceholder: '例如：客厅窗台',
    submitting: false,
    errors: { nickname: '', species: '', location: '' },
    successShow: false,
    successPlantId: 0,
    successNickname: '',
  },

  async onLoad() { await this.loadSpecies(); },

  async loadSpecies() {
    this.setData({ speciesLoadError: false });
    try {
      const species = await request<any[]>('/plants');
      species.sort((a, b) => a.common_name.localeCompare(b.common_name, 'zh-Hans-CN-u-co-pinyin'));
      const mapped = species.map((s: any) => ({ ...s, thumb: imageFor(s.image_key || '') }));
      this.setData({ species: mapped, filteredSpecies: mapped });
    } catch (_) {
      this.setData({ speciesLoadError: true });
    }
  },

  reloadSpecies() { this.loadSpecies(); },

  onNickname(e: any) { this.setData({ nickname: e.detail.value, 'errors.nickname': '' }); },
  onLocation(e: any) { this.setData({ location: e.detail.value, 'errors.location': '' }); },
  choosePhoto() {
    wx.chooseMedia({ count: 1, mediaType: ['image'], sourceType: ['album', 'camera'], success: (r) => this.setData({ photoPath: r.tempFiles[0].tempFilePath }) });
  },
  removePhoto() { this.setData({ photoPath: '' }); },

  showSpecies() { this.setData({ speciesVisible: true, speciesQuery: '', filteredSpecies: this.data.species }); },
  closeSpecies() { this.setData({ speciesVisible: false }); },
  noop() {},
  onSpeciesSearch(e: any) {
    const key = e.detail.value.trim().toLowerCase();
    this.setData({
      speciesQuery: e.detail.value,
      filteredSpecies: this.data.species.filter((p: any) => !key || p.common_name.toLowerCase().includes(key) || p.scientific_name.toLowerCase().includes(key)),
    });
  },
  selectSpecies(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const plant = this.data.species.find((p: any) => p.id === id);
    if (!plant) return;
    const advice = lightAdvice(plant);
    this.setData({
      speciesId: id,
      speciesName: plant.common_name,
      speciesImage: plant.thumb,
      speciesQuery: plant.common_name,
      speciesVisible: false,
      speciesTip: advice.tip,
      locationPlaceholder: advice.placeholder,
      'errors.species': '',
    });
  },

  validate() {
    const errors = { nickname: '', species: '', location: '' };
    if (!this.data.nickname.trim()) errors.nickname = '请给植物起个名字';
    if (!this.data.speciesId) errors.species = '请选择品种';
    if (!this.data.location.trim()) errors.location = '请填写摆放位置';
    return errors;
  },

  scrollToError(errors: any) {
    const first = ['species', 'nickname', 'location'].find((k) => errors[k]);
    const idMap: any = { species: 'field-species', nickname: 'field-nickname', location: 'field-location' };
    if (first) wx.pageScrollTo({ selector: '#' + idMap[first], duration: 300 });
  },

  async submit() {
    if (this.data.submitting) return;
    const errors = this.validate();
    if (errors.nickname || errors.species || errors.location) {
      this.setData({ errors });
      this.scrollToError(errors);
      return;
    }
    this.setData({ submitting: true });
    try {
      const plant: any = await request('/me/plants', 'POST', {
        nickname: this.data.nickname.trim(),
        location_name: this.data.location.trim(),
        species_id: this.data.speciesId,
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
      this.setData({ successShow: true, successPlantId: plant.id, successNickname: this.data.nickname.trim() });
    } catch (error) {
      wx.showToast({ title: errorMessage(error, '添加失败'), icon: 'none' });
    } finally {
      this.setData({ submitting: false });
    }
  },

  successGoPlan() {
    if (this.data.successPlantId) {
      wx.redirectTo({ url: `/pages/care-plan/index?id=${this.data.successPlantId}&nickname=${encodeURIComponent(this.data.successNickname)}` });
    } else {
      wx.switchTab({ url: '/pages/plants/index' });
    }
  },
  successGoHome() { wx.switchTab({ url: '/pages/home/index' }); },
});
