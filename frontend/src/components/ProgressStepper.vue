<template>
  <div class="progress-stepper">
    <el-steps :active="activeStep" finish-status="success" align-center>
      <el-step
        v-for="step in steps"
        :key="step.key"
        :title="step.title"
        :description="step.key === currentStatus ? stageLabel : step.description"
        :status="stepStatus(step.key)"
      />
    </el-steps>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, default: 'CREATED' },
  stageLabel: { type: String, default: '' },
})

const steps = [
  { key: 'AUDIO_EXTRACTING',  title: '音频提取',  description: 'FFmpeg 提取音频' },
  { key: 'ASR_PROCESSING',    title: '语音识别',  description: 'Whisper 生成字幕' },
  { key: 'ANALYZING',         title: 'AI 分析',   description: '场景情感识别' },
  { key: 'SCRIPT_GENERATING', title: '脚本生成',  description: '广告脚本生成' },
  { key: 'RENDERING',         title: '剪辑渲染',  description: 'MoviePy 渲染成片' },
]

const STATUS_INDEX = {
  CREATED: -1,
  AUDIO_EXTRACTING: 0,
  ASR_PROCESSING: 1,
  ANALYZING: 2,
  SCRIPT_GENERATING: 3,
  RENDERING: 4,
  SUCCEEDED: 5,
  FAILED: -2,
}

const currentStatus = computed(() => props.status)

const activeStep = computed(() => {
  const idx = STATUS_INDEX[props.status] ?? 0
  return idx >= 0 ? idx : 0
})

function stepStatus(stepKey) {
  const stepIdx = steps.findIndex((s) => s.key === stepKey)
  const currentIdx = STATUS_INDEX[props.status] ?? 0

  if (props.status === 'FAILED') return 'error'
  if (props.status === 'SUCCEEDED') return 'success'
  if (stepIdx < currentIdx) return 'success'
  if (stepIdx === currentIdx) return 'process'
  return 'wait'
}
</script>

<style scoped>
.progress-stepper {
  padding: 8px 0;
}
</style>
