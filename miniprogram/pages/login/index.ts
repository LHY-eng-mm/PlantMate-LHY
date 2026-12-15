import { apiOrigin, authHeader, errorMessage, hasToken, loginWithWechat, request } from '../../utils/api';

Page({
  data:{ agreed:false, loading:false, avatarUrl:'', avatarTemp:'', nickname:'', defaultAvatar:'/assets/plants/plant-default.jpg', sheetVisible:false },
  async onShow(){
    if(!hasToken()) return;
    try{
      const status = await request<any>('/me/recommendations/status');
      status.completed ? wx.switchTab({url:'/pages/home/index'}) : wx.redirectTo({url:'/pages/questionnaire/index'});
    }catch(_){}
  },
  toggle(){ this.setData({agreed:!this.data.agreed}); },
  openSheet(){
    if(!this.data.agreed){ wx.showToast({title:'请先阅读并同意用户协议',icon:'none'}); return; }
    this.authorize();
  },
  closeSheet(){ this.setData({sheetVisible:false}); },
  onChooseAvatar(e:any){
    this.setData({ avatarUrl: e.detail.avatarUrl, avatarTemp: e.detail.avatarUrl });
  },
  onNicknameInput(e:any){
    this.setData({ nickname: e.detail.value });
  },
  async authorize(){
    if(this.data.loading) return;
    this.setData({loading:true});
    try{
      const auth = await loginWithWechat();
      if(auth.is_new_user){
        this.setData({sheetVisible:true});
        return;
      }
      await this.finishLogin();
    }catch(error){
      wx.showModal({title:'登录未完成', content:errorMessage(error,'请检查网络后重试'), showCancel:false});
    }finally{
      this.setData({loading:false});
    }
  },
  async finishLogin(){
    const status = await request<any>('/me/recommendations/status');
    status.completed ? wx.switchTab({url:'/pages/home/index'}) : wx.redirectTo({url:'/pages/questionnaire/index'});
  },
  async login(){
    if(this.data.loading) return;
    this.setData({loading:true});
    try{
      await loginWithWechat({ nickName: this.data.nickname || undefined });
      if(this.data.avatarTemp){
        try{
          await new Promise((resolve,reject)=>{
            wx.uploadFile({
              url: apiOrigin() + '/me/avatar',
              filePath: this.data.avatarTemp,
              name: 'file',
              header: authHeader(),
              success: resolve,
              fail: reject,
            });
          });
        }catch(_){ /* 头像上传失败不阻塞登录流程 */ }
      }
      await this.finishLogin();
    }catch(error){
      wx.showModal({title:'登录未完成', content:errorMessage(error,'请检查网络后重试'), showCancel:false});
    }finally{
      this.setData({loading:false});
    }
  }
});
