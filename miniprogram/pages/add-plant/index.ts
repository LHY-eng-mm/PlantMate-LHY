import { apiOrigin, authHeader, errorMessage, request } from '../../utils/api';

function lightAdvice(plant:any){
  const level = String(plant.light_level || '').toLowerCase();
  const placeholders:any = {
    bright_indirect:'例如：东向窗边、明亮客厅（避开正午暴晒）',
    bright_indirect_to_sun:'例如：南向窗边（可适当晒上午太阳）',
    bright_light:'例如：南向或西向明亮窗边',
    bright_light_to_sun:'例如：南向阳台窗边（可晒到太阳）',
    low_to_bright_indirect:'例如：室内靠窗明亮处（避免直射）',
    low_to_medium_indirect:'例如：明亮客厅、距窗 1–2 米处',
    medium_indirect:'例如：东向窗边、明亮书桌旁',
    medium_to_bright_indirect:'例如：靠窗明亮处（避开强烈直射）',
  };
  const fallback:any = {
    bright_indirect:'适合明亮散射光，靠近窗边摆放并避开正午强光。',
    bright_indirect_to_sun:'需要明亮光线，可接受温和直射光，避免盛夏正午暴晒。',
    bright_light:'喜欢充足明亮光线，建议放在采光良好的窗边。',
    bright_light_to_sun:'喜欢充足光照，建议放在可获得直射阳光的位置。',
    low_to_bright_indirect:'喜欢明亮散射光，室内靠窗摆放即可，避免强烈直射。',
    low_to_medium_indirect:'耐半阴，放在室内明亮通风处，避免直射阳光。',
    medium_indirect:'适合柔和散射光，避免强烈直射阳光。',
    medium_to_bright_indirect:'适合中等至明亮散射光，靠近窗边并避免正午暴晒。',
  };
  return { tip:`${plant.common_name}：${plant.light_care || fallback[level] || '放在室内明亮通风处，避免强烈直射阳光。'}`, placeholder:placeholders[level] || '例如：客厅窗边、明亮书桌旁' };
}

Page({
  data:{ nickname:'', speciesQuery:'', speciesId:null as number|null, location:'', photoPath:'', species:[] as any[], filteredSpecies:[] as any[], speciesVisible:false, speciesTip:'', locationPlaceholder:'例如：客厅窗台', submitting:false },
  async onLoad(){
    try{
      const species = await request<any[]>('/plants');
      species.sort((a,b)=>a.common_name.localeCompare(b.common_name, 'zh-Hans-CN-u-co-pinyin'));
      this.setData({species, filteredSpecies:species});
    }catch(_){ wx.showToast({title:'植物库加载失败',icon:'none'}); }
  },
  onNickname(e:any){ this.setData({nickname:e.detail.value}); },
  showSpecies(){ this.setData({speciesVisible:true}); },
  onSpeciesSearch(e:any){
    const speciesQuery=e.detail.value;
    const key=speciesQuery.trim().toLowerCase();
    this.setData({speciesQuery, speciesId:null, speciesTip:'', locationPlaceholder:'例如：客厅窗台', speciesVisible:true, filteredSpecies:this.data.species.filter((p:any)=>!key||p.common_name.toLowerCase().includes(key)||p.scientific_name.toLowerCase().includes(key))});
  },
  selectSpecies(e:any){ const id=Number(e.currentTarget.dataset.id); const plant=this.data.species.find((p:any)=>p.id===id); const advice=lightAdvice(plant); this.setData({speciesId:id,speciesQuery:plant.common_name,speciesVisible:false,speciesTip:advice.tip,locationPlaceholder:advice.placeholder}); },
  onLocation(e:any){ this.setData({location:e.detail.value}); },
  choosePhoto(){ wx.chooseMedia({count:1,mediaType:['image'],sourceType:['album','camera'],success:(r)=>this.setData({photoPath:r.tempFiles[0].tempFilePath})}); },
  async submit(){
    if(!this.data.nickname.trim()){ wx.showToast({title:'请给它起个名字',icon:'none'}); return; }
    if(!this.data.speciesId){ wx.showToast({title:'请从植物库中选择植物',icon:'none'}); return; }
    if(!this.data.location.trim()){ wx.showToast({title:'请填写摆放位置',icon:'none'}); return; }
    if(this.data.submitting) return;
    this.setData({submitting:true});
    try{
      const plant:any = await request('/me/plants','POST',{
        nickname:this.data.nickname.trim(),
        location_name:this.data.location.trim(),
        species_id:this.data.speciesId,
      });
      if(this.data.photoPath){
        await new Promise((resolve,reject)=>wx.uploadFile({url:apiOrigin()+`/me/plants/${plant.id}/photo`,filePath:this.data.photoPath,name:'file',header:authHeader(),success:(res)=>res.statusCode<400?resolve(res):reject(res),fail:reject}));
      }
      wx.showToast({title:'添加成功',icon:'success'});
      setTimeout(()=>wx.navigateBack(),600);
    }catch(error){
      wx.showToast({title:errorMessage(error,'添加失败'),icon:'none'});
    }finally{
      this.setData({submitting:false});
    }
  }
});
