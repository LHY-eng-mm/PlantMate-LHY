import { ensureLogin, errorMessage, request } from '../../utils/api';

const fallbackQuestions = [
  {key:'room',icon:'🏡',title:'你想把植物放在哪里？',desc:'不同空间的光照与空气流动不一样',options:[['living','客厅'],['bedroom','卧室'],['balcony','阳台'],['desk','书桌']]},
  {key:'light',icon:'☀️',title:'这个位置的自然光如何？',desc:'白天不开灯时观察最准确',options:[['low','偏暗'],['medium','明亮散射光'],['bright','光线充足']]},
  {key:'direct_sun',icon:'🌤️',title:'每天能晒到多久太阳？',desc:'指阳光直接照在叶片上的时间',options:[['none','几乎没有'],['short','1–3 小时'],['long','4 小时以上']]},
  {key:'ventilation',icon:'💨',title:'空间通风情况怎么样？',desc:'空气流通能减少病虫害',options:[['weak','较封闭'],['normal','一般'],['good','经常通风']]},
  {key:'experience',icon:'🌱',title:'你的养植物经验？',desc:'我们会调整推荐难度',options:[['beginner','第一次养'],['some','养过几盆'],['expert','经验丰富']]},
  {key:'care_time',icon:'⏰',title:'每周愿意花多少时间养护？',desc:'诚实回答，植物才能陪你更久',options:[['little','10 分钟以内'],['medium','10–30 分钟'],['much','30 分钟以上']]},
  {key:'watering',icon:'💧',title:'你通常会怎样浇水？',desc:'没有好坏，匹配植物习性最重要',options:[['forget','经常忘记'],['regular','会定期检查'],['frequent','忍不住常浇']]},
  {key:'has_pet',icon:'🐾',title:'家里有猫或狗吗？',desc:'有宠物时优先筛选相对安全的植物',options:[['yes','有宠物'],['no','没有宠物']]},
  {key:'temperature',icon:'🌡️',title:'室内冬季通常多暖？',desc:'低温环境需要选择更耐寒的品种',options:[['cool','低于 12℃'],['normal','12–18℃'],['warm','18℃以上']]},
  {key:'preference',icon:'🎨',title:'你更喜欢哪类植物？',desc:'最后一点，选最让你心动的类型',options:[['foliage','清新观叶'],['flower','精致开花'],['succulent','可爱多肉'],['any','都可以']]}
];

Page({
  transitionTimer:0 as any,
  data:{questions:fallbackQuestions,index:0,current:fallbackQuestions[0],answers:{} as Record<string,string>,progress:10,submitting:false,answerLocked:false},
  async onLoad(){
    try { await ensureLogin(); const rows=await request<any[]>('/questionnaire/questions');const questions=rows.map(q=>({...q,key:q.code,desc:q.description,options:q.options.map((o:any)=>[o.code,o.label])}));if(questions.length)this.setData({questions,current:questions[0],progress:100/questions.length}); }
    catch (error) { wx.showToast({title:errorMessage(error),icon:'none'}); }
  },
  choose(e:any){
    if(this.data.submitting||this.data.answerLocked)return;
    const currentIndex=this.data.index;
    const questions=this.data.questions;const question=questions[currentIndex];
    if(!question)return;
    const answers={...this.data.answers,[question.key]:String(e.currentTarget.dataset.value)};
    this.setData({answers,answerLocked:true});
    if(currentIndex>=questions.length-1){this.submit(answers);return;}
    this.transitionTimer=setTimeout(()=>{
      const nextIndex=currentIndex+1;
      this.setData({index:nextIndex,current:questions[nextIndex],progress:(nextIndex+1)*100/questions.length,answerLocked:false});
    },180);
  },
  back(){
    if(this.data.submitting)return;
    if(this.transitionTimer){clearTimeout(this.transitionTimer);this.transitionTimer=0;}
    if(this.data.index===0){wx.navigateBack();return;}
    const questions=this.data.questions;const index=Math.max(0,Math.min(questions.length-1,this.data.index-1));
    this.setData({index,current:questions[index],progress:(index+1)*100/questions.length,answerLocked:false});
  },
  async submit(answers:Record<string,string>){
    const questions=this.data.questions;const missing=questions.filter((question:any)=>answers[question.key]===undefined);
    if(missing.length){
      const index=questions.indexOf(missing[0]);
      this.setData({index,current:questions[index],progress:(index+1)*100/questions.length,answerLocked:false});
      wx.showToast({title:'请完成全部题目',icon:'none'});
      return;
    }
    const payload={answers};
    this.setData({submitting:true});
    try{
      await request('/me/recommendations','POST',payload);
      wx.switchTab({url:'/pages/recommend/index'});
    }catch(error){
      wx.showToast({title:errorMessage(error,'生成推荐失败'),icon:'none',duration:3000});
    }finally{
      this.setData({submitting:false,answerLocked:false});
    }
  },
  onUnload(){
    if(this.transitionTimer)clearTimeout(this.transitionTimer);
  }
});
