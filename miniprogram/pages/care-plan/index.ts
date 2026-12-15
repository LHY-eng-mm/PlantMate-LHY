import { ensureLogin, errorMessage, request } from '../../utils/api';

function formatShort(iso: string) {
  const d = new Date(iso);
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
}

const STATUS_LABEL: Record<string,string> = {
  completed:'已完成', skipped:'已跳过', cancelled:'已取消', postponed:'已延期', pending:'待处理',
};

const CARE_ACTION: Record<string,string> = {
  watering:'浇水：检查盆土干湿后浇透',
  fertilizing:'施肥：按建议补充稀释肥液',
  pruning:'修剪：清理枯黄叶片并整理株形',
  repotting:'换盆：检查根系并更换合适盆土',
  setup:'摆放检查：确认光照与通风条件',
};

Page({
  data:{ tasks:[] as any[], loading:true, nickname:'' },
  async onLoad(options:any){
    const id = Number(options.id);
    const nickname = decodeURIComponent(options.nickname || '');
    this.setData({nickname});
    try{
      await ensureLogin();
      const tasks = await request<any[]>(`/me/plants/${id}/tasks`);
      this.setData({ tasks: tasks.map((t:any)=>({
        ...t,
        date_label: formatShort(t.scheduled_at),
        status_label: STATUS_LABEL[t.status]||t.status,
        action_label: CARE_ACTION[t.care_type] || '完成本次养护操作',
      })) });
    }catch(error){
      wx.showToast({title:errorMessage(error,'加载失败'),icon:'none'});
    }finally{
      this.setData({loading:false});
    }
  }
});
