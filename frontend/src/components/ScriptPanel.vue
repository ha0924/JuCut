<!--
  Components - ScriptPanel
  展示 LLM 生成的 EditScript JSON，结构化呈现剪辑脚本

  Props:
    script: EditScript 对象
      {
        project_title: string,
        timeline: [{clip_index, source, start_time, end_time, text_overlay, reason}]
      }
-->
<template>
  <div class="script-panel" v-if="script">
    <h3>剪辑脚本：{{ script.project_title }}</h3>
    <p class="meta">共 {{ script.timeline?.length || 0 }} 个片段</p>

    <div class="timeline">
      <div
        v-for="clip in script.timeline"
        :key="clip.clip_index"
        class="clip-card"
      >
        <div class="clip-header">
          <span class="clip-index">#{{ clip.clip_index + 1 }}</span>
          <span class="clip-time">
            {{ formatMs(clip.start_time * 1000) }} → {{ formatMs(clip.end_time * 1000) }}
          </span>
        </div>
        <div class="clip-text">{{ clip.text_overlay }}</div>
        <div class="clip-reason">{{ clip.reason }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  script: { type: Object, default: null },
})

function formatMs(ms) {
  const totalSec = Math.floor(ms / 1000)
  const min = Math.floor(totalSec / 60).toString().padStart(2, '0')
  const sec = (totalSec % 60).toString().padStart(2, '0')
  return `${min}:${sec}`
}
</script>

<style scoped>
/* TODO: 实现样式 */
.script-panel { margin: 24px 0; }
.meta { color: #6b7280; font-size: 14px; margin-bottom: 16px; }
.timeline { display: flex; flex-direction: column; gap: 12px; }
.clip-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px; }
.clip-header { display: flex; justify-content: space-between; margin-bottom: 8px; }
.clip-index { font-weight: 600; color: #3b82f6; }
.clip-time { font-size: 12px; color: #6b7280; font-family: monospace; }
.clip-text { font-size: 15px; margin-bottom: 4px; }
.clip-reason { font-size: 12px; color: #9ca3af; font-style: italic; }
</style>
