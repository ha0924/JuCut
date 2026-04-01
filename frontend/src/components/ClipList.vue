<!--
  Components - ClipList
  展示剪辑片段列表，支持时间跳转预览（TODO）

  Props:
    clips: EditScript.timeline 数组
-->
<template>
  <div class="clip-list" v-if="clips.length">
    <h3>片段列表（共 {{ clips.length }} 个）</h3>
    <table>
      <thead>
        <tr>
          <th>#</th>
          <th>起始</th>
          <th>结束</th>
          <th>时长</th>
          <th>字幕</th>
          <th>剪辑理由</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="clip in clips" :key="clip.clip_index">
          <td>{{ clip.clip_index + 1 }}</td>
          <td>{{ formatSec(clip.start_time) }}</td>
          <td>{{ formatSec(clip.end_time) }}</td>
          <td>{{ ((clip.end_time - clip.start_time)).toFixed(1) }}s</td>
          <td>{{ clip.text_overlay }}</td>
          <td class="reason">{{ clip.reason }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
defineProps({
  clips: { type: Array, default: () => [] },
})

function formatSec(sec) {
  if (sec == null) return ''
  const m = Math.floor(sec / 60).toString().padStart(2, '0')
  const s = (sec % 60).toFixed(1).padStart(4, '0')
  return `${m}:${s}`
}
</script>

<style scoped>
/* TODO: 实现样式 */
.clip-list { margin: 24px 0; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 8px 12px; text-align: left; border-bottom: 1px solid #e5e7eb; }
th { background: #f9fafb; font-weight: 600; }
.reason { color: #9ca3af; font-style: italic; max-width: 200px; }
</style>
