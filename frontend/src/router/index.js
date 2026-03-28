import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'upload',
      component: () => import('../views/UploadView.vue'),
      meta: { title: '上传视频' },
    },
    {
      path: '/jobs',
      name: 'job-list',
      component: () => import('../views/JobListView.vue'),
      meta: { title: '任务列表' },
    },
    {
      path: '/jobs/:id',
      name: 'job-detail',
      component: () => import('../views/JobDetailView.vue'),
      meta: { title: '任务详情' },
    },
  ],
})

// 更新页面标题
router.afterEach((to) => {
  const title = to.meta?.title
  document.title = title ? `${title} — 短剧广告剪辑 Agent` : '短剧广告剪辑 Agent'
})

export default router
