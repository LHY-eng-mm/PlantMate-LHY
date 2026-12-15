import { ensureLogin, errorMessage, request } from '../../utils/api';

Page({
  data:{
    messages:[
      {role:'assistant', text:'你好，我是 PlantMate 养护小助手 🌿 可以问我“黄叶怎么办”“多久浇水”“怎么施肥”等问题。我会结合你的植物档案给出建议。'}
    ] as any[],
    input:'', sending:false, conversationId:0, conversations:[] as any[], historyVisible:false,
  },
  async onShow(){ await this.loadConversations(); },
  async loadConversations(){
    try{ await ensureLogin(); this.setData({conversations:await request<any[]>('/me/ai/conversations')}); }catch(_){}
  },
  toggleHistory(){ this.setData({historyVisible:!this.data.historyVisible}); },
  newConversation(){ this.setData({conversationId:0,historyVisible:false,messages:[{role:'assistant',text:'你好，我是 PlantMate 养护小助手 🌿 可以问我“黄叶怎么办”“多久浇水”“怎么施肥”等问题。我会结合你的植物档案给出建议。'}]}); },
  async openConversation(e:any){
    const id=Number(e.currentTarget.dataset.id);
    try{
      const messages=await request<any[]>(`/me/ai/conversations/${id}/messages`);
      this.setData({conversationId:id,historyVisible:false,messages:messages.map((m:any)=>({role:m.role,text:m.content}))});
    }catch(error){wx.showToast({title:errorMessage(error,'加载会话失败'),icon:'none'});}
  },
  deleteConversation(e:any){
    const id=Number(e.currentTarget.dataset.id);
    wx.showModal({title:'删除聊天记录',content:'删除后无法恢复，是否继续？',confirmColor:'#c65d54',success:async(r)=>{if(!r.confirm)return;try{await request(`/me/ai/conversations/${id}`,'DELETE');const conversations=this.data.conversations.filter((item:any)=>item.id!==id);this.setData({conversations});if(this.data.conversationId===id)this.newConversation();wx.showToast({title:'已删除',icon:'success'});}catch(error){wx.showToast({title:errorMessage(error,'删除失败'),icon:'none'});}}});
  },
  onInput(e:any){ this.setData({input:e.detail.value}); },
  async send(){
    const question = this.data.input.trim();
    if(!question || this.data.sending) return;
    this.setData({
      messages: [...this.data.messages, {role:'user', text:question}],
      input:'', sending:true,
    });
    try{
      await ensureLogin();
      const res = await request<any>('/me/ai/ask','POST',{question,conversation_id:this.data.conversationId||undefined});
      this.setData({conversationId:res.conversation_id});
      this.setData({ messages:[...this.data.messages, {role:'assistant', text:res.answer}] });
      this.loadConversations();
    }catch(error){
      this.setData({ messages:[...this.data.messages, {role:'assistant', text: errorMessage(error,'暂时无法回答，请稍后再试')}] });
    }finally{
      this.setData({sending:false});
    }
  }
});
