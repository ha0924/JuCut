<!--
  Components - ProgressStepper
  阶段进度步骤条，可视化展示 8 个任务状态

  Props:
    status         : JobStatus 当前状态
    progressPct    : 0-100 全局进度
    stageLabel     : 当前阶段文案（来自 SSE progress 事件）
    failureReason  : 失败原因（status=FAILED 时显示）
-->
<template>
  <div class="progress-stepper">
    <!-- 全局进度条 -->
    <div class="progress-bar-wrapper">
      <div class="progress-bar" :style="{ width: progressPct + '%' }"></div>
    </div>
    <div class="progress-text">{{ progressPct }}% - {{ stageLabel || statusLabel }}</div>

    <!-- 步骤列表 -->
    <div class="steps">
      <div
        v-for="step in steps"
        :key="step.status"
        class="step"
        :class="stepClass(step.status)"
      >
        <div class="step-dot"></div>
        <div class="step-label">{{ step.label }}</div>
      </div>
    </div>

    <!-- 失败原因 -->
    <div v-if="status === 'FAILED' && failureReason" class="failure-reason">
      {{ failureReason }}
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, default: 'CREATED' },
  progressPct: { type: Number, default: 0 },
  stageLabel: { type: String, default: '' },
  failureReason: { type: String, default: '' },
})

const steps = [
  { status: 'CREATED',           label: '任务创建' },
  { status: 'AUDIO_EXTRACTING',  label: '音频提取' },
  { status: 'ASR_PROCESSING',    label: '语音识别' },
  { status: 'ANALYZING',         label: '剧情分析' },
  { status: 'SCRIPT_GENERATING', label: '脚本生成' },
  { status: 'RENDERING',         label: '视频渲染' },
  { status: 'SUCCEEDED',         label: '完成' },
]

const statusOrder = steps.map((s) => s.status)

const currentIndex = computed(() => {
  if (props.status === 'FAILED') return -1
  return statusOrder.indexOf(props.status)
})

const statusLabel = computed(() => {
  const found = steps.find((s) => s.status === props.status)
  return found?.label || props.status
})

function stepClass(stepStatus) {
  if (props.status === 'FAILED') return 'step-failed'
  const stepIdx = statusOrder.indexOf(stepStatus)
  if (stepIdx < currentIndex.value) return 'step-done'
  if (stepIdx === currentIndex.value) return 'step-active'
  return 'step-pending'
}
</script>

<style scoped>
/* TODO: 实现样式 */
.progress-stepper { margin: 24px 0; }
.progress-bar-wrapper { height: 8px; background: #e5e7eb; border-radius: 4px; overflow: hidden; }
.progress-bar { height: 100%; background: #3b82f6; transition: width 0.5s ease; }
.progress-text { margin-top: 8px; font-size: 14px; color: #6b7280; }
.steps { display: flex; gap: 8px; margin-top: 16px; }
.step { display: flex; flex-direction: column; align-items: center; flex: 1; }
.step-dot { width: 12px; height: 12px; border-radius: 50%; background: #e5e7eb; }
.step-label { font-size: 11px; margin-top: 4px; text-align: center; }
.step-done .step-dot { background: #10b981; }
.step-active .step-dot { background: #3b82f6; box-shadow: 0 0 0 3px rgba(59,130,246,0.3); }
.step-failed .step-dot { background: #ef4444; }
.failure-reason { margin-top: 12px; color: #ef4444; font-size: 14px; }
</style>
