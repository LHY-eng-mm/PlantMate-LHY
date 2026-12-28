const TOKEN_KEY='wechat_access_token_v1';
const app=()=>getApp<{globalData:{apiBase:string;token:string}}>();
let redirecting=false;
function goLogin(){if(redirecting)return;redirecting=true;app().globalData.token='';wx.removeStorageSync(TOKEN_KEY);wx.reLaunch({url:'/pages/login/index',complete:()=>setTimeout(()=>redirecting=false,500)})}
export function request<T>(path:string,method:'GET'|'POST'|'DELETE'|'PUT'='GET',data?:any):Promise<T>{return new Promise((resolve,reject)=>wx.request({url:app().globalData.apiBase+path,method,data,header:app().globalData.token?{Authorization:`Bearer ${app().globalData.token}`}:{},success:r=>{if(r.statusCode===401&&!path.startsWith('/auth/'))goLogin();r.statusCode<400?resolve(r.data as T):reject(r.data)},fail:reject}))}
export function errorMessage(error:any,fallback='请求失败'){if(typeof error?.detail==='string')return error.detail;if(Array.isArray(error?.detail)&&error.detail.length){const field=error.detail[0]?.loc?.slice(-1)?.[0];return field?`参数 ${field} 填写不正确`:fallback}return error?.errMsg||fallback}
export async function ensureLogin(){if(app().globalData.token)return;goLogin();throw {detail:'请先完成微信授权登录'}}
function wxCode(){return new Promise<string>((resolve,reject)=>wx.login({success:r=>r.code?resolve(r.code):reject({detail:'未取得微信登录凭证'}),fail:reject}))}
export async function loginWithWechat(profile?:{nickName?:string;avatarUrl?:string}){
  let lastError:any;
  for(let attempt=0;attempt<2;attempt++){
    try{
      const code=await wxCode();
      const auth=await request<any>('/auth/wechat-login','POST',{code,nickname:profile?.nickName,avatar_url:profile?.avatarUrl});
      app().globalData.token=auth.access_token;wx.setStorageSync(TOKEN_KEY,auth.access_token);return auth
    }catch(error){lastError=error;if(!String((error as any)?.detail||'').includes('40029'))throw error}
  }
  throw lastError
}
export function logout(){goLogin()}
export function imageFor(key:string){if(/^plant-\d{2}$/.test(key))return `/assets/plants/${key}.jpg`;const map:any={pothos:'/assets/plants/plant-01.jpg',spider:'/assets/plants/plant-02.jpg',monstera:'/assets/plants/plant-05.jpg','money-tree':'/assets/plants/plant-08.jpg'};return map[key]||'/assets/plants/plant-default.jpg'}
export function fileUrl(path:string){if(!path)return '';if(/^https?:\/\//.test(path))return path;const base=app().globalData.apiBase.replace(/\/api\/v1$/,'');return base+path}
export function apiOrigin(){return app().globalData.apiBase}
export function authHeader(){return app().globalData.token?{Authorization:`Bearer ${app().globalData.token}`}:{}}
export function hasToken(){return !!app().globalData.token}
export function uploadImage(path:string,endpoint:string):Promise<any>{return new Promise((resolve,reject)=>{wx.uploadFile({url:app().globalData.apiBase+endpoint,filePath:path,name:'file',header:authHeader(),success:r=>{let data:any={};try{data=JSON.parse(r.data||'{}')}catch(_){data={detail:'服务返回格式异常'}};if(r.statusCode===401&&!endpoint.startsWith('/auth/')){goLogin();reject(data);return}r.statusCode<400?resolve(data):reject(data)},fail:reject})})}