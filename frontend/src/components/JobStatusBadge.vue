<template>
  <el-tag :type="tagType" :effect="effect" size="default">
    <template v-if="isProcessing">
      <el-icon class="is-loading"><Loading /></el-icon>
    </template>
    {{ label }}
    <span v-if="isProcessing && progress > 0"> ({{ progress }}%)</span>
  </el-tag>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, default: 'CREATED' },
  progress: { type: Number, default: 0 },
})

const STATUS_CONFIG = {
  CREATED:           { label: '等待中',   type: '',        effect: 'plain' },
  AUDIO_EXTRACTING:  { label: '提取音频', type: 'primary', effect: 'light' },
  ASR_PROCESSING:    { label: '语音识别', type: 'primary', effect: 'light' },
  ANALYZING:         { label: 'AI 分析',  type: 'warning', effect: 'light' },
  SCRIPT_GENERATING: { label: '生成脚本', type: 'warning', effect: 'light' },
  RENDERING:         { label: '渲染中',   type: 'info',    effect: 'light' },
  SUCCEEDED:         { label: '完成',     type: 'success', effect: 'dark'  },
  FAILED:            { label: '失败',     type: 'danger',  effect: 'dark'  },
}

const PROCESSING_STATUSES = [
  'AUDIO_EXTRACTING', 'ASR_PROCESSING', 'ANALYZING', 'SCRIPT_GENERATING', 'RENDERING',
]

const config = computed(() => STATUS_CONFIG[props.status] ?? STATUS_CONFIG.CREATED)
const tagType = computed(() => config.value.type)
const effect = computed(() => config.value.effect)
const label = computed(() => config.value.label)
const isProcessing = computed(() => PROCESSING_STATUSES.includes(props.status))
</script>
