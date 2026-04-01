/**
 * 路由配置
 * 三个核心页面：上传、列表、详情
 */
import { createRouter, createWebHistory } from 'vue-router'
import UploadView from '../views/UploadView.vue'
import JobListView from '../views/JobListView.vue'
import JobDetailView from '../views/JobDetailView.vue'

const routes = [
  {
    path: '/',
    redirect: '/jobs',
  },
  {
    path: '/upload',
    name: 'Upload',
    component: UploadView,
    meta: { title: '上传视频' },
  },
  {
    path: '/jobs',
    name: 'JobList',
    component: JobListView,
    meta: { title: '任务列表' },
  },
  {
    path: '/jobs/:jobId',
    name: 'JobDetail',
    component: JobDetailView,
    meta: { title: '任务详情' },
    props: true,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 设置页面 Title
router.afterEach((to) => {
  document.title = `JuCut - ${to.meta.title || '智能剪辑'}`
})

export default router
