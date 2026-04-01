<!--
  Views - JobDetailView
  任务详情页：
    - 展示实时进度（ProgressStepper）
    - 展示 SSE 日志流
    - 任务完成后展示 ScriptPanel + ClipList
-->
<template>
  <div class="job-detail-view">
    <!-- 顶部导航 -->
    <div class="nav">
      <router-link to="/jobs">← 返回列表</router-link>
    </div>

    <!-- 加载中 -->
    <div v-if="jobsStore.loading && !jobsStore.currentJob">加载中...</div>

    <template v-else-if="jobsStore.currentJob">
      <h2>{{ jobsStore.currentJob.original_filename }}</h2>

      <!-- 进度步骤条 -->
      <ProgressStepper
        :status="jobsStore.currentJob.status"
        :progress-pct="jobsStore.progressPct"
        :stage-label="jobsStore.currentJob.stage_label"
        :failure-reason="jobsStore.currentJob.failure_reason"
      />

      <!-- SSE 执行日志面板 -->
      <div class="log-panel" v-if="!jobsStore.isTerminal || jobsStore.logMessages.length">
        <h4>执行日志</h4>
        <div class="log-list">
          <div
            v-for="(log, i) in jobsStore.logMessages"
            :key="i"
            :class="['log-item', `log-${log.level?.toLowerCase()}`]"
          >
            [{{ log.level }}] {{ log.message }}
          </div>
        </div>
      </div>

      <!-- 成功结果展示 -->
      <template v-if="jobsStore.currentJob.status === 'SUCCEEDED' && jobsStore.currentResult">
        <div class="result-section">
          <!-- 成片视频 -->
          <div class="video-section">
            <h3>广告成片</h3>
            <video
              controls
              :src="jobsStore.currentResult.output_video_url"
              style="width: 100%; max-width: 720px"
            ></video>
          </div>

          <!-- 剪辑脚本 -->
          <ScriptPanel :script="jobsStore.currentResult.edit_script" />

          <!-- 片段列表 -->
          <ClipList :clips="jobsStore.currentResult.edit_script?.timeline || []" />
        </div>
      </template>

      <!-- 失败信息 -->
      <div v-if="jobsStore.currentJob.status === 'FAILED'" class="failed-panel">
        <h3>❌ 任务失败</h3>
        <p>失败阶段：{{ jobsStore.currentJob.failure_step }}</p>
        <p>失败原因：{{ jobsStore.currentJob.failure_reason }}</p>
      </div>
    </template>

    <!-- 错误 -->
    <div v-else-if="jobsStore.error" class="error">{{ jobsStore.error }}</div>
  </div>
</template>

<script setup>
import { onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useJobsStore } from '../stores/jobs'
import { useJobSSE } from '../composables/useJobSSE'
import ProgressStepper from '../components/ProgressStepper.vue'
import ScriptPanel from '../components/ScriptPanel.vue'
import ClipList from '../components/ClipList.vue'

const route = useRoute()
const jobsStore = useJobsStore()
const { connect, disconnect } = useJobSSE()

onMounted(async () => {
  const jobId = route.params.jobId
  await jobsStore.fetchJob(jobId)

  // 非终态才建立 SSE（参考 docs/SSE任务执行情况响应.md § 3.2）
  if (!jobsStore.isTerminal) {
    connect(jobId)
  }
})
</script>

<style scoped>
/* TODO: 实现样式 */
.job-detail-view { max-width: 900px; margin: 40px auto; padding: 24px; }
.nav { margin-bottom: 24px; }
.log-panel { background: #1e1e1e; color: #d4d4d4; border-radius: 8px; padding: 16px; margin: 24px 0; max-height: 200px; overflow-y: auto; font-family: monospace; font-size: 12px; }
.log-item { margin-bottom: 4px; }
.log-warning { color: #fbbf24; }
.log-error { color: #f87171; }
.failed-panel { border: 1px solid #f87171; border-radius: 8px; padding: 16px; background: #fef2f2; }
.result-section { margin-top: 32px; }
.error { color: red; }
</style>
