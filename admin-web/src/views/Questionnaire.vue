<script setup lang="ts">
import{computed,onMounted,reactive,ref}from'vue';import{ElMessage}from'element-plus';import{api}from'../api';const rows=ref<any[]>([]),loading=ref(false),visible=ref(false),form=reactive<any>({});const total=computed(()=>rows.value.reduce((s,r)=>s+Number(r.weight||0),0));async function load(){loading.value=true;try{rows.value=(await api.get('/admin/questionnaire/questions')).data}catch(e:any){ElMessage.error(e.response?.data?.detail||'加载失败')}finally{loading.value=false}}function open(row:any){Object.assign(form,JSON.parse(JSON.stringify(row)));visible.value=true}async function save(){try{await api.put(`/admin/questionnaire/questions/${form.id}`,form);ElMessage.success('已保存');visible.value=false;load()}catch(e:any){ElMessage.error(e.response?.data?.detail||'保存失败')}}async function saveWeights(){try{await api.put('/admin/questionnaire/weights',{weights:rows.value.map((r,i)=>({id:r.id,weight:Number(r.weight),sort_order:i+1}))});ElMessage.success('已保存');load()}catch(e:any){ElMessage.error(e.response?.data?.detail||'保存失败')}}onMounted(load);
</script>
<template>
  <h2 class="page-title">植物测评题目</h2>
  <el-alert title="这里只维护现有题目的显示内容、顺序和权重。具体匹配条件与分值请在“推荐算法参数”中查看。" type="info" :closable="false" show-icon/>
  <el-card style="margin-top:16px">
    <div class="weight-head"><span>权重合计：<b :class="Math.abs(total-1)<0.0001?'ok':'bad'">{{total.toFixed(4)}}</b></span><el-button type="primary" @click="saveWeights">保存权重与顺序</el-button></div>
    <el-table class="question-table" :data="rows" v-loading="loading">
      <el-table-column type="index" label="顺序" width="64"/>
      <el-table-column prop="title" label="题目名称" width="340" show-overflow-tooltip/>
      <el-table-column prop="code" label="题目代码" width="150"/>
      <el-table-column label="权重" width="185"><template #default="s"><el-input-number v-model="s.row.weight" :min="0.0001" :max="1" :step="0.01" :precision="4"/></template></el-table-column>
      <el-table-column label="选项" min-width="480"><template #default="s"><div class="question-options"><el-tag v-for="o in s.row.options" :key="o.id">{{o.label}}</el-tag></div></template></el-table-column>
      <el-table-column label="操作" width="72" fixed="right"><template #default="s"><el-button link type="primary" @click="open(s.row)">编辑</el-button></template></el-table-column>
    </el-table>
  </el-card>
  <el-dialog v-model="visible" title="编辑题目" width="700px"><el-form label-position="top"><div class="grid"><el-form-item label="题目名称"><el-input v-model="form.title"/></el-form-item><el-form-item label="图标"><el-input v-model="form.icon"/></el-form-item></div><el-form-item label="题目说明"><el-input v-model="form.description"/></el-form-item><el-divider>选项名称</el-divider><el-form-item v-for="o in form.options" :key="o.id" :label="o.code"><el-input v-model="o.label"/></el-form-item></el-form><template #footer><el-button @click="visible=false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template></el-dialog>
</template>
