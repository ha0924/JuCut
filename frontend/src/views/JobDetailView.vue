<template>
  <div class="job-detail-view">
    <!-- 任务不存在 -->
    <el-result v-if="notFound" icon="warning" title="任务不存在">
      <template #extra>
        <el-button type="primary" @click="$router.push('/jobs')">返回列表</el-button>
      </template>
    </el-result>

    <template v-else>
      <!-- 顶部信息栏 -->
      <div class="job-header">
        <div>
          <h2>{{ store.currentJob?.original_filename ?? '任务详情' }}</h2>
          <JobStatusBadge
            :status="sseStatus ?? store.currentJob?.status"
            :progress="sseProgress ?? store.currentJob?.progress_pct"
          />
        </div>
        <el-button @click="$router.push('/jobs')">
          <el-icon><ArrowLeft /></el-icon>
          返回列表
        </el-button>
      </div>

      <!-- 流水线进度步骤条 -->
      <el-card shadow="never" style="margin-bottom: 20px">
        <ProgressStepper
          :status="sseStatus ?? store.currentJob?.status"
          :stage-label="sseStageLabel"
        />
      </el-card>

      <!-- 实时日志（进行中展示） -->
      <el-card
        v-if="!isDone"
        shadow="never"
        style="margin-bottom: 20px"
      >
        <template #header>
          <span>实时进度</span>
          <el-tag style="margin-left: 8px" size="small" type="info">{{ sseStageLabel }}</el-tag>
        </template>
        <el-progress
          :percentage="sseProgress ?? 0"
          status="striped"
          striped-flow
          :duration="10"
        />
        <div style="margin-top: 12px; color: var(--el-text-color-secondary); font-size: 13px;">
          {{ sseStageLabel }}
        </div>
      </el-card>

      <!-- 失败信息 -->
      <el-alert
        v-if="isDone && (sseStatus === 'FAILED')"
        :title="sseErrorMsg ?? '任务处理失败'"
        type="error"
        show-icon
        style="margin-bottom: 20px"
      />

      <!-- 成功结果展示 -->
      <template v-if="isDone && sseStatus === 'SUCCEEDED'">
        <el-card shadow="never" style="margin-bottom: 20px">
          <template #header>
            <div class="result-header">
              <el-icon size="18"><Film /></el-icon>
              <span>广告成片</span>
            </div>
          </template>
          <video
            v-if="result?.final_video_url"
            :src="result.final_video_url"
            controls
            class="result-video"
          />
        </el-card>

        <!-- 广告脚本 -->
        <ScriptPanel :script="result?.script" style="margin-bottom: 20px" />

        <!-- 精选片段 -->
        <ClipList :scenes="result?.scenes ?? []" />
      </template>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useJobsStore } from '../stores/jobs'
import { useJobSSE } from '../composables/useJobSSE'
import JobStatusBadge from '../components/JobStatusBadge.vue'
import ProgressStepper from '../components/ProgressStepper.vue'
import ScriptPanel from '../components/ScriptPanel.vue'
import ClipList from '../components/ClipList.vue'

const route = useRoute()
const store = useJobsStore()
const jobId = route.params.id

const notFound = ref(false)
const result = ref(null)

// SSE 实时进度
const { status: sseStatus, progressPct: sseProgress, stageLabel: sseStageLabel, isDone, errorMsg: sseErrorMsg } = useJobSSE(jobId)

onMounted(async () => {
  try {
    await store.fetchJob(jobId)
  } catch {
    notFound.value = true
    return
  }

  // 若任务已完成，直接加载结果
  if (store.currentJob?.status === 'SUCCEEDED') {
    await loadResult()
  }
})

// SSE 完成后加载结果
watch(isDone, async (done) => {
  if (done && sseStatus.value === 'SUCCEEDED') {
    await loadResult()
  }
})

async function loadResult() {
  try {
    result.value = await store.fetchResult(jobId)
  } catch (e) {
    ElMessage.error('加载结果失败')
  }
}
</script>

<style scoped>
.job-detail-view {
  max-width: 1100px;
}

.job-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 20px;
}

.job-header h2 {
  margin: 0 0 8px 0;
  font-size: 20px;
  font-weight: 600;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.result-video {
  width: 100%;
  max-height: 480px;
  border-radius: 8px;
  background: #000;
}
</style>
