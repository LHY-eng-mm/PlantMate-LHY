import { ensureLogin, errorMessage, request } from '../../utils/api';

const TEMPLATE_ID = 'gMcTRqn6EST2x2gMaNCKGGJLzadLGQWAnzv7Uwp-VdQ';

function wateringFrequency(plant:any) {
  const min = plant.water_interval_min_days;
  const max = plant.water_interval_max_days;
  if (min && max) return `约每 ${min}–${max} 天检查一次盆土`;
  return '暂无固定周期，盆土表层干燥后再浇透';
}

Page({
  data:{ loading:true, enabled:false, subscribed:false, startTime:'09:00', endTime:'21:00', advanceMinutes:0, plants:[] as any[] },
  async onShow(){
    this.setData({loading:true});
    try{
      await ensureLogin();
      const [settings, plants] = await Promise.all([
        request<any>('/me/notification-settings'),
        request<any[]>('/me/plants').catch(()=>[]),
      ]);
      this.setData({
        enabled: settings.enabled, subscribed: settings.subscribed,
        startTime: settings.start_time, endTime: settings.end_time,
        advanceMinutes: settings.advance_minutes,
        plants: plants.map((plant:any) => ({ ...plant, watering_frequency: wateringFrequency(plant) })),
      });
    }catch(error){
      wx.showToast({title:errorMessage(error,'加载失败'),icon:'none'});
    }finally{
      this.setData({loading:false});
    }
  },
  async save(){
    try{
      await request('/me/notification-settings','PUT',{
        enabled:this.data.enabled, start_time:this.data.startTime,
        end_time:this.data.endTime, advance_minutes:this.data.advanceMinutes,
      });
    }catch(error){
      wx.showToast({title:errorMessage(error,'保存失败'),icon:'none'});
    }
  },
  toggleEnabled(e:any){ this.setData({enabled:e.detail.value}, ()=>this.save()); },
  onStartTime(e:any){ this.setData({startTime:e.detail.value}, ()=>this.save()); },
  onEndTime(e:any){ this.setData({endTime:e.detail.value}, ()=>this.save()); },
  chooseAdvance(e:any){ this.setData({advanceMinutes:Number(e.currentTarget.dataset.v)}, ()=>this.save()); },
  subscribe(){
    wx.requestSubscribeMessage({
      tmplIds:[TEMPLATE_ID],
      success: async (res:any) => {
        const granted = res[TEMPLATE_ID] === 'accept';
        try{
          await request('/me/notification-settings/subscribe-ack','POST',{granted});
          this.setData({subscribed:granted});
          wx.showToast({title: granted?'授权成功':'已取消授权', icon: granted?'success':'none'});
        }catch(error){
          wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});
        }
      },
      fail:()=>{ wx.showToast({title:'授权弹窗调起失败',icon:'none'}); }
    });
  },
  async togglePlant(e:any){
    const id = Number(e.currentTarget.dataset.id);
    const value = e.detail.value;
    try{
      await request(`/me/plants/${id}/reminder`,'PUT',{reminder_enabled:value});
      this.setData({ plants: this.data.plants.map((p:any)=>p.id===id?{...p,reminder_enabled:value}:p) });
    }catch(error){
      wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});
    }
  }
});
