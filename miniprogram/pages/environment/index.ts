import { ensureLogin, errorMessage, request } from '../../utils/api';

const questions = [
  {key:'room',icon:'🏡',title:'植物放在哪里？',options:[['living','客厅'],['bedroom','卧室'],['balcony','阳台'],['desk','书桌']]},
  {key:'light',icon:'☀️',title:'这个位置的自然光如何？',options:[['low','偏暗'],['medium','明亮散射光'],['bright','光线充足']]},
  {key:'direct_sun',icon:'🌤️',title:'每天能晒到多久太阳？',options:[['none','几乎没有'],['short','1–3 小时'],['long','4 小时以上']]},
  {key:'ventilation',icon:'💨',title:'空间通风情况怎么样？',options:[['weak','较封闭'],['normal','一般'],['good','经常通风']]},
  {key:'experience',icon:'🌱',title:'你的养植物经验？',options:[['beginner','第一次养'],['some','养过几盆'],['expert','经验丰富']]},
  {key:'care_time',icon:'⏰',title:'每周愿意花多少时间养护？',options:[['little','10 分钟以内'],['medium','10–30 分钟'],['much','30 分钟以上']]},
  {key:'watering',icon:'💧',title:'你通常会怎样浇水？',options:[['forget','经常忘记'],['regular','会定期检查'],['frequent','忍不住常浇']]},
  {key:'has_pet',icon:'🐾',title:'家里有猫或狗吗？',options:[['yes','有宠物'],['no','没有宠物']]},
  {key:'temperature',icon:'🌡️',title:'室内冬季通常多暖？',options:[['cool','低于 12℃'],['normal','12–18℃'],['warm','18℃以上']]},
  {key:'preference',icon:'🎨',title:'你更喜欢哪类植物？',options:[['foliage','清新观叶'],['flower','精致开花'],['succulent','可爱多肉'],['any','都可以']]}
];

Page({
  data:{ questions, hasProfile:false, loading:true, saving:false, answers:{} as Record<string,string> },
  async onShow(){
    this.setData({loading:true});
    try{
      await ensureLogin();
      const profile = await request<any>('/me/environment');
      const answers:Record<string,string> = {};
      questions.forEach(q=>{
        if(q.key === 'has_pet'){ answers.has_pet = profile.has_pet ? 'yes' : 'no'; }
        else { answers[q.key] = String((profile as any)[q.key]); }
      });
      this.setData({ hasProfile:true, answers });
    }catch(error){
      this.setData({ hasProfile:false });
    }finally{
      this.setData({loading:false});
    }
  },
  choose(e:any){
    const key = e.currentTarget.dataset.key;
    const value = String(e.currentTarget.dataset.value);
    this.setData({ [`answers.${key}`]: value });
  },
  goQuiz(){ wx.navigateTo({url:'/pages/questionnaire/index'}); },
  async save(){
    const missing = questions.filter(q=>!this.data.answers[q.key]);
    if(missing.length){ wx.showToast({title:'请完成全部题目',icon:'none'}); return; }
    if(this.data.saving) return;
    this.setData({saving:true});
    try{
      const payload:any = {...this.data.answers, has_pet: this.data.answers.has_pet === 'yes'};
      await request('/me/environment','PUT',payload);
      wx.showToast({title:'已保存',icon:'success'});
    }catch(error){
      wx.showToast({title:errorMessage(error,'保存失败'),icon:'none'});
    }finally{
      this.setData({saving:false});
    }
  }
});