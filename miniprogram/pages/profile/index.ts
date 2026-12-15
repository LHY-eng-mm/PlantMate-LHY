import {ensureLogin,fileUrl,logout,request} from '../../utils/api';
Page({
  data:{ user:{nickname:'微信用户',avatar_url:''}, avatarDisplay:'', recommendationCount:3 },
  async onShow(){
    try{
      await ensureLogin();
      const [user,config] = await Promise.all([request<any>('/me'),request<any>('/recommendation/config')]);
      this.setData({ user, avatarDisplay: user.avatar_url ? fileUrl(user.avatar_url) : '', recommendationCount:config.result_count });
    }catch(_){}
  },
  quiz(){wx.navigateTo({url:'/pages/questionnaire/index'})},
  goEnvironment(){wx.navigateTo({url:'/pages/environment/index'})},
  goReminderSettings(){wx.navigateTo({url:'/pages/reminder-settings/index'})},
  goEdit(){wx.navigateTo({url:'/pages/edit-profile/index'})},
  clear(){wx.showModal({title:'退出登录',content:'本机登录状态会清除，你的测评与收藏仍保存在当前微信账号中。',success:r=>{if(r.confirm)logout()}})}
})
