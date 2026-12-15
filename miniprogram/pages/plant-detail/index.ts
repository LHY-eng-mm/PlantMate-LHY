import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';

Page({
  data:{id:0,card:null as any,image:'',saved:false,loading:true,changing:false,adding:false,owned:false},
  async onLoad(options:any){
    const id=Number(options.id);
    if(!id){wx.showToast({title:'植物参数不正确',icon:'none'});return;}
    this.setData({id,saved:options.saved==='1'});
    try{
      await ensureLogin();
      const [card, myPlants] = await Promise.all([
        request<any>(`/plants/${id}/recommendation-card`),
        request<any[]>('/me/plants')
      ]);
      const owned = myPlants.some((p:any)=>p.species_id===id);
      this.setData({card,image:imageFor(card.image_key),owned});
    }catch(error){wx.showToast({title:errorMessage(error,'植物信息加载失败'),icon:'none'});}
    finally{this.setData({loading:false});}
  },
  async toggleSaved(){
    if(this.data.changing)return;
    this.setData({changing:true});
    try{
      if(this.data.saved){
        await request(`/me/recommendations/${this.data.id}/save`,'DELETE');
        this.setData({saved:false});wx.showToast({title:'已取消首页推荐',icon:'success'});
      }else{
        await request(`/me/recommendations/${this.data.id}/save`,'POST');
        this.setData({saved:true});wx.showToast({title:'已导入首页',icon:'success'});
      }
    }catch(error){wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});}
    finally{this.setData({changing:false});}
  },
  addToMyPlants(){
    if(this.data.adding||this.data.owned||!this.data.card)return;
    wx.showModal({
      title:'确认添加',
      content:'确定你已经拥有这盆植物了吗？添加后会自动为你生成养护计划。',
      confirmText:'确定拥有',
      success: async (r) => {
        if(!r.confirm) return;
        this.setData({adding:true});
        try{
          await request('/me/plants','POST',{
            species_id:this.data.id,
            nickname:this.data.card.plant.common_name,
            location_name:'未命名位置'
          });
          this.setData({owned:true});
          wx.showToast({title:'已添加到我的植物',icon:'success'});
        }catch(error){
          wx.showToast({title:errorMessage(error,'添加失败'),icon:'none'});
        }finally{
          this.setData({adding:false});
        }
      }
    });
  }
});