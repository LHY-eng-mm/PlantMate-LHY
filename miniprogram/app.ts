App<{globalData:{apiBase:string;token:string}}>({
  globalData:{apiBase:'http://127.0.0.1:8100/api/v1',token:''},
  onLaunch(){wx.removeStorageSync('token');this.globalData.token=wx.getStorageSync('wechat_access_token_v1')||''}
})
