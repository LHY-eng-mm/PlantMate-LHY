import { authHeader, apiOrigin, ensureLogin, errorMessage, fileUrl, imageFor, request } from '../../utils/api';

function formatDate(iso: string) {
  const d = new Date(iso);
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
}

Page({
  data:{ plants:[] as any[] },
  async onShow(){
    try{
      await ensureLogin();
      const list = await request<any[]>('/me/plants');
      this.setData({
        plants: list.map((p:any) => ({
          ...p,
          photo: p.photo_url ? fileUrl(p.photo_url) : imageFor(p.image_key),
          created_date: formatDate(p.created_at),
        })),
      });
    }catch(e){
      wx.showToast({title:'加载失败',icon:'none'});
    }
  },
  remove(e:any){
    const id = Number(e.currentTarget.dataset.id);
    const name = e.currentTarget.dataset.name;
    wx.showModal({
      title:'移除植物',
      content:`确定要移除"${name}"吗？移除后会同时取消它尚未完成的养护任务。`,
      confirmColor:'#b3261e',
      success: async (r) => {
        if(!r.confirm) return;
        try{
          await request(`/me/plants/${id}`,'DELETE');
          this.setData({plants:this.data.plants.filter((p:any)=>p.id!==id)});
          wx.showToast({title:'已移除',icon:'success'});
        }catch(error){
          wx.showToast({title:errorMessage(error,'移除失败'),icon:'none'});
        }
      }
    });
  },
  viewPlan(e:any){
    const id = e.currentTarget.dataset.id;
    const name = e.currentTarget.dataset.name;
    wx.navigateTo({url:`/pages/care-plan/index?id=${id}&nickname=${encodeURIComponent(name)}`});
  },
  personalCare(e:any){
    const id=Number(e.currentTarget.dataset.id); const name=e.currentTarget.dataset.name; const enabled=e.currentTarget.dataset.enabled===true||e.currentTarget.dataset.enabled==='true';
    if(!enabled){ wx.navigateTo({url:`/pages/personal-care/index?id=${id}&nickname=${encodeURIComponent(name)}`}); return; }
    wx.showModal({title:'取消个性化养护',content:'将删除自定义周期并恢复植物的标准养护计划，是否继续？',success:async(r)=>{if(!r.confirm)return;try{await request(`/me/plants/${id}/personal-care`,'DELETE');this.setData({plants:this.data.plants.map((p:any)=>p.id===id?{...p,personalized_care:false}:p)});wx.showToast({title:'已恢复标准养护',icon:'success'});}catch(error){wx.showToast({title:errorMessage(error,'操作失败'),icon:'none'});}}});
  },
  changePhoto(e:any){
    const id = Number(e.currentTarget.dataset.id);
    wx.chooseMedia({
      count:1, mediaType:['image'], sourceType:['album','camera'],
      success:(res)=>{
        const tempPath = res.tempFiles[0].tempFilePath;
        wx.showLoading({title:'上传中…'});
        wx.uploadFile({
          url: apiOrigin() + `/me/plants/${id}/photo`,
          filePath: tempPath,
          name: 'file',
          header: authHeader(),
          success:(uploadRes)=>{
            wx.hideLoading();
            if(uploadRes.statusCode>=400){ wx.showToast({title:'上传失败',icon:'none'}); return; }
            try{
              const data = JSON.parse(uploadRes.data);
              this.setData({
                plants: this.data.plants.map((p:any)=>p.id===id?{...p, photo: fileUrl(data.photo_url), photo_url: data.photo_url}:p)
              });
              wx.showToast({title:'照片已更新',icon:'success'});
            }catch(err){
              wx.showToast({title:'上传失败',icon:'none'});
            }
          },
          fail:()=>{ wx.hideLoading(); wx.showToast({title:'上传失败',icon:'none'}); }
        });
      }
    });
  },
  goAdd(){ wx.navigateTo({url:'/pages/add-plant/index'}); },
  goAssistant(){ wx.navigateTo({url:'/pages/ai-assistant/index'}); }
});
