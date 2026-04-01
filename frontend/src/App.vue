<!--
  根组件 App.vue
  提供全局布局：顶部导航 + RouterView + Toast 通知
-->
<template>
  <div id="app">
    <!-- 顶部导航 -->
    <nav class="global-nav">
      <div class="nav-brand">
        <span>🎬 JuCut</span>
        <span class="nav-subtitle">短剧智能剪辑</span>
      </div>
      <div class="nav-links">
        <router-link to="/jobs">任务列表</router-link>
        <router-link to="/upload">上传视频</router-link>
      </div>
    </nav>

    <!-- 主内容区 -->
    <main>
      <RouterView />
    </main>

    <!-- 全局 Toast 通知 -->
    <div class="toast-container">
      <div
        v-for="toast in uiStore.toasts"
        :key="toast.id"
        class="toast"
        :class="`toast-${toast.type}`"
      >
        {{ toast.message }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { RouterView } from 'vue-router'
import { useUIStore } from './stores/ui'

const uiStore = useUIStore()
</script>

<style>
/* 全局样式 */
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color: #111; background: #f9fafb; }
.global-nav { display: flex; justify-content: space-between; align-items: center; padding: 16px 32px; background: #fff; border-bottom: 1px solid #e5e7eb; position: sticky; top: 0; z-index: 100; }
.nav-brand { display: flex; align-items: center; gap: 8px; font-size: 18px; font-weight: 700; }
.nav-subtitle { font-size: 13px; color: #6b7280; font-weight: 400; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { text-decoration: none; color: #374151; font-size: 14px; }
.nav-links a.router-link-active { color: #3b82f6; font-weight: 600; }
main { padding: 0 16px; }
.toast-container { position: fixed; bottom: 24px; right: 24px; display: flex; flex-direction: column; gap: 8px; z-index: 999; }
.toast { padding: 12px 20px; border-radius: 8px; color: #fff; font-size: 14px; }
.toast-info { background: #3b82f6; }
.toast-success { background: #10b981; }
.toast-error { background: #ef4444; }
</style>
