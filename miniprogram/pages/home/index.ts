import { ensureLogin, errorMessage, imageFor, request } from '../../utils/api';

Page({
  data:{
    completed:false, saved:[] as any[], taskGroups:[] as any[], loading:true, processingTaskId:0,
    bannerList:[
      { src:'/assets/banner/banner-01.jpg' },
      { src:'/assets/banner/banner-02.jpg' },
      { src:'/assets/banner/banner-03.jpg' },
      { src:'/assets/banner/banner-04.jpg' },
      { src:'/assets/banner/banner-05.jpg' }
    ] as any[]
  },
  onBannerTap(e:any){
    // 预留：后续在这里加轮播图点击跳转逻辑
  },
  async onShow(){
    this.setData({loading:true});
    try{
      await ensureLogin();
      const status = await request<any>('/me/recommendations/status');
      if(!status.completed){
        this.setData({completed:false, saved:[], taskGroups:[]});
        return;
      }
      const [saved, taskGroups] = await Promise.all([
        request<any[]>('/me/recommendations/saved'),
        request<any[]>('/me/tasks')
      ]);
      this.setData({
        completed:true,
        saved: saved.map((item:any)=>({...item, image: imageFor(item.image_key)})),
        taskGroups: taskGroups.map((group:any)=>({
          ...group,
          image: imageFor(group.image_key),
          tasks: group.tasks.map((task:any)=>({...task, action_label:this.taskAction(task)})),
        }))
      });
      this.updateBadge();
    }catch(error){
      wx.showToast({title:errorMessage(error,'加载首页失败'),icon:'none'});
    }finally{
      this.setData({loading:false});
    }
  },
  updateBadge(){
    try{
      const pendingCount = this.data.taskGroups.reduce((sum:number, g:any) =>
        sum + g.tasks.filter((t:any)=>t.status!=='completed'&&t.status!=='skipped').length, 0);
      if(pendingCount > 0){
        wx.setTabBarBadge({index:0, text:String(pendingCount)});
      }else{
        wx.removeTabBarBadge({index:0});
      }
    }catch(_){ /* tabBar 角标接口偶尔在非 tabBar 页面上下文报错，忽略即可 */ }
  },
  goQuiz(){ wx.navigateTo({url:'/pages/questionnaire/index'}); },
  goRecommend(){ wx.switchTab({url:'/pages/recommend/index'}); },
  openPlant(e:any){
    const id = Number(e.currentTarget.dataset.id);
    const item = this.data.saved.find((s:any)=>s.plant.id===id);
    wx.navigateTo({url:`/pages/plant-detail/index?id=${id}&saved=${item&&item.saved?1:0}`});
  },
  updateTask(id:number, patch:any){
    this.setData({
      taskGroups: this.data.taskGroups.map((group:any)=>({
        ...group,
        tasks: group.tasks.map((t:any)=>t.id===id?{...t,...patch}:t)
      }))
    }, () => this.updateBadge());
  },
  taskAction(task:any){
    const actions:any={watering:'浇水：检查盆土干湿后浇透',fertilizing:'施肥：补充稀释肥液',pruning:'修剪：清理枯黄叶片',repotting:'换盆：检查根系与盆土'};
    return task.note || actions[task.care_type] || '完成本次养护操作';
  },
  async complete(e:any){
    const id = Number(e.currentTarget.dataset.id);
    if(this.data.processingTaskId===id) return;
    this.setData({processingTaskId:id});
    try{
      await request(`/me/tasks/${id}/complete`,'POST');
      this.updateTask(id, {status:'completed'});
    }catch(error){
      wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});
    }finally{this.setData({processingTaskId:0});}
  },
  postpone(e:any){
    const id = Number(e.currentTarget.dataset.id);
    if(this.data.processingTaskId===id) return;
    wx.showModal({
      title:'延期任务',
      content:'延期 3 天后再提醒你完成这项养护？',
      confirmText:'延期 3 天',
      success: async (r) => {
        if(!r.confirm) return;
        this.setData({processingTaskId:id});
        try{
          const newDate = new Date(Date.now() + 3*24*60*60*1000).toISOString();
          await request(`/me/tasks/${id}/postpone`,'POST',{scheduled_at:newDate});
          this.setData({
            taskGroups: this.data.taskGroups
              .map((group:any)=>({...group, tasks: group.tasks.filter((t:any)=>t.id!==id)}))
              .filter((group:any)=>group.tasks.length)
          }, () => this.updateBadge());
          wx.showToast({title:'已延期 3 天',icon:'success'});
        }catch(error){
          wx.showToast({title:errorMessage(error,'延期失败'),icon:'none'});
        }finally{this.setData({processingTaskId:0});}
      }
    });
  },
  skip(e:any){
    const id = Number(e.currentTarget.dataset.id);
    if(this.data.processingTaskId===id) return;
    wx.showModal({
      title:'跳过任务',
      content:'确定跳过这项养护任务吗？',
      confirmColor:'#b3261e',
      success: async (r) => {
        if(!r.confirm) return;
        this.setData({processingTaskId:id});
        try{
          await request(`/me/tasks/${id}/skip`,'POST',{});
          this.updateTask(id, {status:'skipped'});
          wx.showToast({title:'已跳过',icon:'success'});
        }catch(error){
          wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});
        }finally{this.setData({processingTaskId:0});}
      }
    });
  }
});
