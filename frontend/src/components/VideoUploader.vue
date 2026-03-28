<template>
  <div class="video-uploader">
    <!-- 上传区域 -->
    <el-upload
      ref="uploadRef"
      drag
      :auto-upload="false"
      :show-file-list="false"
      accept="video/mp4,video/quicktime,video/x-msvideo,.mp4,.mov,.avi"
      :on-change="handleChange"
    >
      <template v-if="!selectedFile">
        <el-icon class="upload-icon" size="48"><Upload /></el-icon>
        <div class="upload-text">
          <span>拖拽视频文件到此处，或</span>
          <em>点击选择文件</em>
        </div>
        <div class="upload-hint">支持 MP4 / MOV / AVI 格式</div>
      </template>

      <!-- 已选择文件 -->
      <template v-else>
        <div class="file-selected">
          <el-icon size="32" color="var(--el-color-primary)"><VideoCamera /></el-icon>
          <div class="file-info">
            <div class="file-name">{{ selectedFile.name }}</div>
            <div class="file-size">{{ formatSize(selectedFile.size) }}</div>
          </div>
          <el-button
            type="danger"
            circle
            size="small"
            @click.stop="clearFile"
          >
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
      </template>
    </el-upload>

    <!-- 上传进度条 -->
    <el-progress
      v-if="uploadProgress > 0 && uploadProgress < 100"
      :percentage="uploadProgress"
      :stroke-width="8"
      style="margin-top: 12px"
    />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  file: { type: [File, Object], default: null },
  uploadProgress: { type: Number, default: 0 },
})

const emit = defineEmits(['update:file', 'change'])

const uploadRef = ref(null)
const selectedFile = ref(props.file)

function handleChange(file) {
  selectedFile.value = file.raw ?? file
  emit('update:file', selectedFile.value)
  emit('change', selectedFile.value)
}

function clearFile() {
  selectedFile.value = null
  emit('update:file', null)
  emit('change', null)
  uploadRef.value?.clearFiles()
}

function formatSize(bytes) {
  if (!bytes) return ''
  const gb = bytes / 1024 / 1024 / 1024
  if (gb >= 1) return `${gb.toFixed(2)} GB`
  const mb = bytes / 1024 / 1024
  return `${mb.toFixed(1)} MB`
}
</script>

<style scoped>
.upload-icon {
  color: var(--el-text-color-placeholder);
  margin-bottom: 8px;
}

.upload-text {
  font-size: 14px;
  color: var(--el-text-color-regular);
}

.upload-text em {
  font-style: normal;
  color: var(--el-color-primary);
  cursor: pointer;
}

.upload-hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-top: 4px;
}

.file-selected {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
}

.file-info {
  flex: 1;
  text-align: left;
}

.file-name {
  font-size: 14px;
  font-weight: 500;
  word-break: break-all;
}

.file-size {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
}
</style>
