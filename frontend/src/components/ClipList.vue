<template>
  <el-card shadow="never" class="clip-list">
    <template #header>
      <div class="panel-header">
        <div class="panel-title">
          <el-icon size="18"><Film /></el-icon>
          <span>精选片段（{{ scenes.length }} 个）</span>
        </div>
      </div>
    </template>

    <el-empty v-if="scenes.length === 0" description="暂无片段" />

    <div v-else class="clips-grid">
      <div
        v-for="scene in scenes"
        :key="scene.index"
        class="clip-card"
      >
        <!-- 视频预览 -->
        <div class="clip-video-wrapper">
          <video
            :src="scene.clip_url"
            controls
            preload="metadata"
            class="clip-video"
          />
        </div>

        <!-- 片段信息 -->
        <div class="clip-info">
          <div class="clip-time">
            {{ msToTime(scene.start_ms) }} → {{ msToTime(scene.end_ms) }}
          </div>
          <el-tag size="small" :type="emotionTagType(scene.emotion)" style="margin-bottom: 6px">
            {{ emotionLabel(scene.emotion) }}
          </el-tag>
          <p class="clip-description">{{ scene.description }}</p>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
defineProps({
  scenes: { type: Array, default: () => [] },
})

const EMOTION_MAP = {
  SUSPENSE:  { label: '悬疑', type: 'danger'  },
  ROMANCE:   { label: '浪漫', type: 'success' },
  CONFLICT:  { label: '冲突', type: 'warning' },
  COMEDY:    { label: '喜剧', type: 'primary' },
  DRAMATIC:  { label: '戏剧', type: 'info'    },
  EMOTIONAL: { label: '感人', type: 'success' },
  ACTION:    { label: '动作', type: 'danger'  },
  NEUTRAL:   { label: '中性', type: ''        },
  OTHER:     { label: '其他', type: ''        },
}

function emotionLabel(e) { return EMOTION_MAP[e]?.label ?? e }
function emotionTagType(e) { return EMOTION_MAP[e]?.type ?? '' }

function msToTime(ms) {
  const s = Math.floor(ms / 1000)
  const m = Math.floor(s / 60)
  const sec = s % 60
  return `${m}:${String(sec).padStart(2, '0')}`
}
</script>

<style scoped>
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.clips-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.clip-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  overflow: hidden;
  transition: box-shadow 0.2s;
}

.clip-card:hover {
  box-shadow: var(--el-box-shadow-light);
}

.clip-video-wrapper {
  background: #000;
  aspect-ratio: 9/16;
  max-height: 200px;
  overflow: hidden;
}

.clip-video {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.clip-info {
  padding: 12px;
}

.clip-time {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 6px;
  font-variant-numeric: tabular-nums;
}

.clip-description {
  font-size: 13px;
  color: var(--el-text-color-regular);
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
