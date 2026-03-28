<template>
  <el-container class="app-container">
    <!-- 顶部导航 -->
    <el-header class="app-header">
      <div class="header-content">
        <div class="logo" @click="$router.push('/')">
          <el-icon size="24"><VideoCamera /></el-icon>
          <span class="logo-text">短剧广告剪辑 Agent</span>
        </div>
        <nav class="nav-links">
          <router-link to="/" class="nav-link">上传视频</router-link>
          <router-link to="/jobs" class="nav-link">任务列表</router-link>
        </nav>
      </div>
    </el-header>

    <!-- 主内容区 -->
    <el-main class="app-main">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
// App 根组件：布局 + 路由出口
</script>

<style scoped>
.app-container {
  min-height: 100vh;
  background: var(--el-bg-color-page);
}

.app-header {
  background: #fff;
  border-bottom: 1px solid var(--el-border-color-lighter);
  padding: 0 24px;
  display: flex;
  align-items: center;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.header-content {
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: var(--el-color-primary);
  font-weight: 600;
  font-size: 18px;
  text-decoration: none;
}

.logo-text {
  font-size: 16px;
  font-weight: 700;
}

.nav-links {
  display: flex;
  gap: 24px;
}

.nav-link {
  color: var(--el-text-color-regular);
  text-decoration: none;
  font-size: 14px;
  padding: 4px 0;
  border-bottom: 2px solid transparent;
  transition: all 0.2s;
}

.nav-link:hover,
.nav-link.router-link-active {
  color: var(--el-color-primary);
  border-bottom-color: var(--el-color-primary);
}

.app-main {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
  width: 100%;
}
</style>
