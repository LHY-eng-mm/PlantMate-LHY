<script setup lang="ts">
import{useRoute}from'vue-router';import{DataAnalysis,User,Collection,DocumentChecked,MagicStick,ChatDotRound,Setting,Search,PriceTag}from'@element-plus/icons-vue';const route=useRoute();function logout(){localStorage.removeItem('admin_token');location.href='/login'}
</script>
<template>
  <router-view v-if="route.path==='/login'"/>
  <el-container v-else class="shell">
    <el-aside width="232px" class="sidebar">
      <div class="brand"><span class="brand-mark">🌿</span><div><strong>PlantMate</strong><small>植物养护管理系统</small></div></div>
      <el-menu router :default-active="route.path">
        <el-menu-item index="/"><el-icon><DataAnalysis/></el-icon><span>数据概览</span></el-menu-item>
        <el-menu-item index="/users"><el-icon><User/></el-icon><span>用户管理</span></el-menu-item>
        <el-menu-item index="/plants"><el-icon><Collection/></el-icon><span>植物知识库</span></el-menu-item>
        <el-menu-item index="/garden-data"><el-icon><PriceTag/></el-icon><span>花园配置数据</span></el-menu-item>
        <el-menu-item index="/questionnaire"><el-icon><DocumentChecked/></el-icon><span>测评题目管理</span></el-menu-item>
        <el-sub-menu index="/algorithm"><template #title><el-icon><MagicStick/></el-icon><span>推荐算法</span></template><el-menu-item index="/algorithm/parameters"><el-icon><Setting/></el-icon>推荐参数</el-menu-item><el-menu-item index="/algorithm/simulation"><el-icon><Search/></el-icon>模拟试算</el-menu-item></el-sub-menu>
        <el-sub-menu index="/ai"><template #title><el-icon><ChatDotRound/></el-icon><span>AI 助手</span></template><el-menu-item index="/ai/conversations"><el-icon><ChatDotRound/></el-icon>聊天记录</el-menu-item><el-menu-item index="/ai/diagnoses"><el-icon><DocumentChecked/></el-icon>诊断复核</el-menu-item></el-sub-menu>
      </el-menu>
      <div class="sidebar-foot">PlantMate Admin · v1.0</div>
    </el-aside>
    <el-container><el-header class="topbar"><div><strong>PlantMate 植物养护管理系统</strong><span>管理后台</span></div><el-button class="logout-button" @click="logout">退出登录</el-button></el-header><el-main><router-view/></el-main></el-container>
  </el-container>
</template>
