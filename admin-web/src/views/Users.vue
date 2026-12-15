<script setup lang="ts">
import {onMounted, ref} from 'vue';
import {ElMessage} from 'element-plus';
import {api} from '../api';

const rows=ref<any[]>([]),q=ref(''),loading=ref(false),detailLoading=ref(false),visible=ref(false),detail=ref<any>(null);
const answerLabels:Record<string,string>={room:'房间类型',light:'光照条件',direct_sun:'直射阳光',ventilation:'通风情况',experience:'养护经验',care_time:'养护时间',watering:'浇水习惯',has_pet:'是否有宠物',temperature:'环境温度',preference:'植物偏好'};
const valueLabels:Record<string,string>={living:'客厅',bedroom:'卧室',balcony:'阳台',office:'办公室',low:'光线较弱',medium:'普通散射光',bright:'光线明亮',none:'没有直射光',short:'少量直射光',long:'长时间直射光',weak:'较弱',normal:'一般',good:'良好',beginner:'新手',some:'有一定经验',expert:'经验丰富',little:'较少',moderate:'适中',much:'较多',forget:'经常忘记',regular:'正常浇水',frequent:'经常浇水',cool:'偏冷',warm:'偏暖',foliage:'观叶植物',flower:'开花植物',succulent:'多肉植物',any:'没有偏好'};
function showValue(value:any){if(typeof value==='boolean')return value?'有':'没有';return valueLabels[String(value)]||value||'-'}
async function load(){loading.value=true;try{rows.value=(await api.get('/admin/users',{params:{q:q.value.trim()||undefined}})).data}catch(e:any){ElMessage.error(e.response?.data?.detail||'用户加载失败')}finally{loading.value=false}}
async function open(row:any){visible.value=true;detail.value=null;detailLoading.value=true;try{detail.value=(await api.get(`/admin/users/${row.id}`)).data}catch(e:any){ElMessage.error(e.response?.data?.detail||'用户详情加载失败');visible.value=false}finally{detailLoading.value=false}}
onMounted(load);
</script>

<template>
  <h2 class="page-title">用户管理</h2>
  <el-card>
    <div class="toolbar">
      <el-input v-model="q" placeholder="输入用户昵称" clearable @clear="load" @keyup.enter="load"/>
      <el-button type="primary" @click="load">搜索</el-button>
    </div>
    <el-table :data="rows" v-loading="loading">
      <el-table-column prop="id" label="用户 ID" width="100"/>
      <el-table-column label="头像" width="90"><template #default="s"><el-avatar :size="42" :src="s.row.avatar_url||''">{{s.row.nickname?.slice(0,1)}}</el-avatar></template></el-table-column>
      <el-table-column prop="nickname" label="昵称"/>
      <el-table-column label="植物测评" width="130"><template #default="s"><el-tag :type="s.row.questionnaire_completed?'success':'info'">{{s.row.questionnaire_completed?'已完成':'未完成'}}</el-tag></template></el-table-column>
      <el-table-column label="操作" width="100"><template #default="s"><el-button link type="primary" @click="open(s.row)">查看详情</el-button></template></el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="visible" title="用户详情" width="820px" destroy-on-close>
    <div v-loading="detailLoading">
      <template v-if="detail">
        <div class="user-summary"><el-avatar :size="56" :src="detail.avatar_url||''">{{detail.nickname?.slice(0,1)}}</el-avatar><div><strong>{{detail.nickname}}</strong><div class="muted">用户 ID：{{detail.id}}</div></div></div>
        <el-tabs>
          <el-tab-pane label="测评结果">
            <el-empty v-if="!detail.questionnaire_completed" description="该用户尚未完成植物测评"/>
            <template v-else>
              <el-descriptions :column="2" border>
                <el-descriptions-item v-for="(value,key) in detail.answers" :key="key" :label="answerLabels[String(key)]||String(key)">{{showValue(value)}}</el-descriptions-item>
              </el-descriptions>
              <h3>推荐结果</h3>
              <el-table :data="detail.recommendations">
                <el-table-column prop="plant_name" label="植物"/>
                <el-table-column prop="score" label="推荐分数" width="110"/>
                <el-table-column label="推荐原因"><template #default="s">{{s.row.reasons.join('、')}}</template></el-table-column>
              </el-table>
            </template>
          </el-tab-pane>
          <el-tab-pane :label="`AI 聊天记录（${detail.ai_conversations.length}）`">
            <el-empty v-if="!detail.ai_conversations.length" description="暂无 AI 聊天记录"/>
            <el-collapse v-else>
              <el-collapse-item v-for="conversation in detail.ai_conversations" :key="conversation.id" :title="conversation.title" :name="conversation.id">
                <div v-for="message in conversation.messages" :key="message.id" class="chat-message" :class="message.role">
                  <b>{{message.role==='user'?'用户':'AI 助手'}}</b>
                  <el-tag v-if="message.role==='assistant'&&message.source" size="small" type="info">{{message.source==='qwen'?'千问':'FAQ'}}</el-tag>
                  <p>{{message.content}}</p>
                </div>
              </el-collapse-item>
            </el-collapse>
          </el-tab-pane>
        </el-tabs>
      </template>
    </div>
  </el-dialog>
</template>
