import { apiOrigin, authHeader, ensureLogin, errorMessage, fileUrl, request } from '../../utils/api';

Page({
  data:{ avatarUrl:'', avatarTemp:'', nickname:'', saving:false },
  async onShow(){
    try{
      await ensureLogin();
      const user = await request<any>('/me');
      this.setData({
        nickname: user.nickname || '',
        avatarUrl: user.avatar_url ? fileUrl(user.avatar_url) : '/assets/plants/plant-default.jpg',
      });
    }catch(_){}
  },
  onChooseAvatar(e:any){
    this.setData({avatarUrl: e.detail.avatarUrl, avatarTemp: e.detail.avatarUrl});
  },
  onNicknameInput(e:any){ this.setData({nickname: e.detail.value}); },
  async save(){
    if(this.data.saving) return;
    this.setData({saving:true});
    try{
      if(this.data.avatarTemp){
        await new Promise((resolve,reject)=>{
          wx.uploadFile({
            url: apiOrigin() + '/me/avatar',
            filePath: this.data.avatarTemp,
            name: 'file',
            header: authHeader(),
            success: resolve, fail: reject,
          });
        });
      }
      if(this.data.nickname.trim()){
        await request('/me','PUT',{nickname:this.data.nickname.trim()});
      }
      wx.showToast({title:'已保存',icon:'success'});
      setTimeout(()=>wx.navigateBack(),600);
    }catch(error){
      wx.showToast({title:errorMessage(error,'保存失败'),icon:'none'});
    }finally{
      this.setData({saving:false});
    }
  }
});