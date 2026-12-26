<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { api } from '../api';

const RELATIONS = [
  { value: 'complementary', label: '互补', score: 12 },
  { value: 'compatible', label: '兼容', score: 5 },
  { value: 'conflict', label: '冲突', score: -30 },
];

const activeTab = ref('cost');
const costQ = ref('');
const costs = ref<any[]>([]);
const costLoading = ref(false);
const speciesOptions = ref<any[]>([]);

const ruleQ = ref('');
const ruleRelation = ref('');
const rules = ref<any[]>([]);
const ruleLoading = ref(false);

const dialogVisible = ref(false);
const editingId = ref<number | null>(null);
const saving = ref(false);
const scoreTouched = ref(false);
const form = reactive<any>({ species_a_id: null, species_b_id: null, relation: 'compatible', reason: '', score_delta: 5 });

async function loadCosts() {
  costLoading.value = true;
  try {
    const { data } = await api.get('/admin/plant-costs', { params: { q: costQ.value || undefined } });
    costs.value = data;
    if (!speciesOptions.value.length) {
      speciesOptions.value = data.map((x: any) => ({ id: x.species_id, name: x.common_name }));
    }
  } finally { costLoading.value = false; }
}

async function saveCost(row: any) {
  try {
    await api.put(`/admin/plant-costs/${row.species_id}`, {
      seedling_price: row.seedling_price ?? 0,
      pot_price: row.pot_price ?? 0,
      soil_price: row.soil_price ?? 0,
      install_price: row.install_price ?? 0,
    });
    ElMessage.success('已保存');
    loadCosts();
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '保存失败'); }
}

async function loadRules() {
  ruleLoading.value = true;
  try {
    const { data } = await api.get('/admin/plant-pair-rules', {
      params: { q: ruleQ.value || undefined, relation: ruleRelation.value || undefined },
    });
    rules.value = data;
  } finally { ruleLoading.value = false; }
}

function relationTag(rel: string) {
  return rel === 'complementary' ? 'success' : rel === 'compatible' ? 'primary' : 'danger';
}

function relationLabel(rel: string) {
  const r = RELATIONS.find((x) => x.value === rel);
  return r ? r.label : rel;
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, { species_a_id: null, species_b_id: null, relation: 'compatible', reason: '', score_delta: 5 });
  scoreTouched.value = false;
  dialogVisible.value = true;
}

function openEdit(row: any) {
  editingId.value = row.id;
  Object.assign(form, { species_a_id: row.species_a_id, species_b_id: row.species_b_id, relation: row.relation, reason: row.reason, score_delta: row.score_delta });
  scoreTouched.value = true;
  dialogVisible.value = true;
}

function onRelationChange() {
  if (!scoreTouched.value) {
    const r = RELATIONS.find((x) => x.value === form.relation);
    form.score_delta = r ? r.score : 0;
  }
}

function onScoreChange() { scoreTouched.value = true; }

async function saveRule() {
  if (!form.reason || !String(form.reason).trim()) { ElMessage.warning('请填写搭配理由'); return; }
  saving.value = true;
  try {
    if (editingId.value) {
      await api.put(`/admin/plant-pair-rules/${editingId.value}`, { relation: form.relation, reason: form.reason, score_delta: form.score_delta });
    } else {
      await api.post('/admin/plant-pair-rules', { species_a_id: form.species_a_id, species_b_id: form.species_b_id, relation: form.relation, reason: form.reason, score_delta: form.score_delta });
    }
    ElMessage.success('已保存');
    dialogVisible.value = false;
    loadRules();
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '保存失败'); }
  finally { saving.value = false; }
}

async function removeRule(row: any) {
  try {
    await ElMessageBox.confirm('确定删除该搭配规则吗？', '删除', { type: 'warning' });
    await api.delete(`/admin/plant-pair-rules/${row.id}`);
    ElMessage.success('已删除');
    loadRules();
  } catch (e: any) { if (e !== 'cancel') ElMessage.error(e.response?.data?.detail || '删除失败'); }
}

onMounted(() => { loadCosts(); loadRules(); });
</script>

<template>
  <div class="page-head">
    <h2 class="page-title">花园配置数据</h2>
  </div>
  <el-card>
    <el-tabs v-model="activeTab">
      <el-tab-pane label="建设成本" name="cost">
        <div class="toolbar">
          <el-input v-model="costQ" placeholder="搜索中文名" clearable style="width:260px" @keyup.enter="loadCosts" @clear="loadCosts"/>
          <el-button @click="loadCosts">查询</el-button>
        </div>
        <el-table :data="costs" v-loading="costLoading" border>
          <el-table-column prop="species_id" label="ID" width="70"/>
          <el-table-column prop="common_name" label="中文名"/>
          <el-table-column prop="plant_category" label="分类" width="100"/>
          <el-table-column label="苗价" width="140">
            <template #default="s"><el-input-number v-model="s.row.seedling_price" :min="0" :max="99999" :controls="false" size="small"/></template>
          </el-table-column>
          <el-table-column label="盆价" width="140">
            <template #default="s"><el-input-number v-model="s.row.pot_price" :min="0" :max="99999" :controls="false" size="small"/></template>
          </el-table-column>
          <el-table-column label="基质" width="140">
            <template #default="s"><el-input-number v-model="s.row.soil_price" :min="0" :max="99999" :controls="false" size="small"/></template>
          </el-table-column>
          <el-table-column label="安装" width="140">
            <template #default="s"><el-input-number v-model="s.row.install_price" :min="0" :max="99999" :controls="false" size="small"/></template>
          </el-table-column>
          <el-table-column label="更新时间" min-width="160">
            <template #default="s">{{ s.row.updated_at || '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="90" fixed="right">
            <template #default="s"><el-button link type="primary" @click="saveCost(s.row)">保存</el-button></template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="搭配规则" name="rule">
        <div class="toolbar">
          <el-input v-model="ruleQ" placeholder="植物名 / 理由关键字" clearable style="width:260px" @keyup.enter="loadRules" @clear="loadRules"/>
          <el-select v-model="ruleRelation" placeholder="关系" clearable style="width:160px" @change="loadRules">
            <el-option v-for="r in RELATIONS" :key="r.value" :value="r.value" :label="r.label"/>
          </el-select>
          <el-button @click="loadRules">查询</el-button>
          <el-button type="primary" @click="openCreate">新增规则</el-button>
        </div>
        <el-table :data="rules" v-loading="ruleLoading" border>
          <el-table-column prop="id" label="ID" width="70"/>
          <el-table-column prop="species_a_name" label="植物 A"/>
          <el-table-column prop="species_b_name" label="植物 B"/>
          <el-table-column label="关系" width="90">
            <template #default="s"><el-tag :type="relationTag(s.row.relation)" size="small">{{ relationLabel(s.row.relation) }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="reason" label="理由" min-width="240"/>
          <el-table-column prop="score_delta" label="分值" width="80"/>
          <el-table-column label="操作" width="130" fixed="right">
            <template #default="s">
              <el-button link type="primary" @click="openEdit(s.row)">编辑</el-button>
              <el-button link type="danger" @click="removeRule(s.row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>
  </el-card>

  <el-dialog v-model="dialogVisible" :title="editingId ? '编辑搭配规则' : '新增搭配规则'" width="560px" destroy-on-close>
    <el-form label-position="top">
      <div class="pair-row" v-if="!editingId">
        <el-form-item label="植物 A">
          <el-select v-model="form.species_a_id" filterable style="width:100%">
            <el-option v-for="s in speciesOptions" :key="s.id" :value="s.id" :label="`${s.name} (ID ${s.id})`"/>
          </el-select>
        </el-form-item>
        <el-form-item label="植物 B">
          <el-select v-model="form.species_b_id" filterable style="width:100%">
            <el-option v-for="s in speciesOptions" :key="s.id" :value="s.id" :label="`${s.name} (ID ${s.id})`"/>
          </el-select>
        </el-form-item>
      </div>
      <el-form-item label="搭配关系">
        <el-select v-model="form.relation" style="width:100%" @change="onRelationChange">
          <el-option v-for="r in RELATIONS" :key="r.value" :value="r.value" :label="r.label"/>
        </el-select>
      </el-form-item>
      <el-form-item label="搭配理由（必填）">
        <el-input v-model="form.reason" type="textarea" :rows="2" maxlength="255" show-word-limit/>
      </el-form-item>
      <el-form-item label="搭配分值">
        <el-input-number v-model="form.score_delta" :min="-50" :max="50" @change="onScoreChange"/>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible=false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="saveRule">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.toolbar{display:flex;gap:12px;margin-bottom:16px;align-items:center}
.pair-row{display:flex;gap:16px}
.pair-row .el-form-item{flex:1}
</style>
