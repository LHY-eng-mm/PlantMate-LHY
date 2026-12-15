import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';

Page({
  data:{cards:[] as any[],current:0,loading:true,changingId:0,adding:false},
  async onShow(){
    try{
      await ensureLogin();
      const [cards, myPlants] = await Promise.all([
        request<any[]>('/me/recommendations'),
        request<any[]>('/me/plants').catch(()=>[]),
      ]);
      const ownedIds = new Set(myPlants.map((p:any)=>p.species_id));
      this.setData({cards:cards.map(card=>({...card,image:imageFor(card.image_key),owned:ownedIds.has(card.plant.id)}))});
    }catch(error){wx.showToast({title:errorMessage(error,'加载推荐失败'),icon:'none'});}
    finally{this.setData({loading:false});}
  },
  change(e:any){this.setData({current:e.detail.current});},
  quiz(){wx.navigateTo({url:'/pages/questionnaire/index'});},
  openDetail(e:any){
    const card=this.data.cards.find((item:any)=>item.plant.id===e.currentTarget.dataset.id);
    wx.navigateTo({url:`/pages/plant-detail/index?id=${card.plant.id}&saved=${card.saved?1:0}`});
  },
  async toggleSaved(e:any){
    const id=Number(e.currentTarget.dataset.id);
    if(this.data.changingId)return;
    const current=this.data.cards.find((item:any)=>item.plant.id===id);
    this.setData({changingId:id});
    try{
      await request(`/me/recommendations/${id}/save`,current.saved?'DELETE':'POST');
      this.setData({cards:this.data.cards.map((item:any)=>item.plant.id===id?{...item,saved:!item.saved}:item)});
      wx.showToast({title:current.saved?'已取消导入':'已导入首页',icon:'success'});
    }catch(error){wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});}
    finally{this.setData({changingId:0});}
  },
  addToMyPlants(){
    const card = this.data.cards[this.data.current];
    if(!card || card.owned || this.data.adding) return;
    wx.showModal({
      title:'确认添加',
      content:'确定你已经拥有这盆植物了吗？添加后会自动为你生成养护计划。',
      confirmText:'确定拥有',
      success: async (r) => {
        if(!r.confirm) return;
        this.setData({adding:true});
        try{
          await request('/me/plants','POST',{
            species_id: card.plant.id, nickname: card.plant.common_name, location_name:'未命名位置',
          });
          this.setData({ cards: this.data.cards.map((item:any)=>item.plant.id===card.plant.id?{...item,owned:true}:item) });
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