<!--
  Views - JobListView
  任务列表页：展示所有任务及其状态，可跳转到详情页
-->
<template>
  <div class="job-list-view">
    <div class="header">
      <h1>剪辑任务列表</h1>
      <router-link to="/upload">
        <button>+ 新建任务</button>
      </router-link>
    </div>

    <!-- 加载中 -->
    <div v-if="jobsStore.loading">加载中...</div>

    <!-- 错误 -->
    <div v-else-if="jobsStore.error" class="error">{{ jobsStore.error }}</div>

    <!-- 空状态 -->
    <div v-else-if="!jobsStore.jobList.length" class="empty">
      暂无任务，点击"新建任务"上传视频
    </div>

    <!-- 任务列表 -->
    <ul v-else class="job-list">
      <li
        v-for="job in jobsStore.jobList"
        :key="job.job_id"
        class="job-item"
        @click="goToDetail(job.job_id)"
      >
        <div class="job-name">{{ job.original_filename }}</div>
        <div class="job-status" :class="statusClass(job.status)">
          {{ statusLabel(job.status) }}
        </div>
        <div class="job-progress">{{ job.progress_pct }}%</div>
        <div class="job-time">{{ formatTime(job.created_at) }}</div>
      </li>
    </ul>

    <!-- 分页 TODO -->
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useJobsStore } from '../stores/jobs'

const router = useRouter()
const jobsStore = useJobsStore()

onMounted(() => {
  jobsStore.fetchJobList()
})

function goToDetail(jobId) {
  router.push({ name: 'JobDetail', params: { jobId } })
}

// TODO: 抽取到 utils/status.js
function statusLabel(status) {
  const map = {
    CREATED: '已创建',
    AUDIO_EXTRACTING: '提取音频中',
    ASR_PROCESSING: '语音识别中',
    ANALYZING: '剧情分析中',
    SCRIPT_GENERATING: '脚本生成中',
    RENDERING: '视频渲染中',
    SUCCEEDED: '✅ 完成',
    FAILED: '❌ 失败',
  }
  return map[status] || status
}

function statusClass(status) {
  if (status === 'SUCCEEDED') return 'status-success'
  if (status === 'FAILED') return 'status-failed'
  return 'status-processing'
}

function formatTime(ts) {
  if (!ts) return ''
  return new Date(ts).toLocaleString()
}
</script>

<style scoped>
/* TODO: 实现样式 */
.job-list-view { max-width: 900px; margin: 40px auto; padding: 24px; }
.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.job-list { list-style: none; padding: 0; }
.job-item { display: flex; gap: 16px; align-items: center; padding: 16px; border: 1px solid #eee; border-radius: 8px; margin-bottom: 8px; cursor: pointer; }
.job-item:hover { background: #f9fafb; }
.job-name { flex: 1; font-weight: 500; }
.status-success { color: #10b981; }
.status-failed { color: #ef4444; }
.status-processing { color: #f59e0b; }
.error { color: red; }
.empty { text-align: center; padding: 48px; color: #888; }
</style>
