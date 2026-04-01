<!--
  Views - UploadView
  上传页面：选择视频文件，设置剪辑参数，提交任务
-->
<template>
  <div class="upload-view">
    <h1>上传短剧视频</h1>
    <p class="subtitle">上传原始短剧视频，系统将自动生成广告成片</p>

    <!-- 文件选择区域 -->
    <div class="upload-area" @click="triggerFileInput" @drop.prevent="onDrop" @dragover.prevent>
      <input ref="fileInputRef" type="file" accept="video/*" hidden @change="onFileChange" />
      <div v-if="!selectedFile">
        <p>点击选择或拖拽视频文件到此处</p>
        <p class="hint">支持 MP4 / MOV / AVI，建议不超过 2GB</p>
      </div>
      <div v-else>
        <p>已选择：{{ selectedFile.name }}</p>
        <p class="hint">大小：{{ fileSizeMB }} MB</p>
      </div>
    </div>

    <!-- 剪辑参数 -->
    <div class="params-section">
      <label>
        成片目标时长（秒）
        <input v-model.number="targetDuration" type="number" min="10" max="120" />
      </label>
      <label>
        广告风格
        <select v-model="adTone">
          <option value="">不限</option>
          <option value="emotional">情感向</option>
          <option value="humor">幽默向</option>
          <option value="suspense">悬疑向</option>
        </select>
      </label>
    </div>

    <!-- 上传进度 -->
    <div v-if="uiStore.uploading" class="progress-bar">
      <div :style="{ width: uiStore.uploadProgress + '%' }"></div>
      <span>上传中 {{ uiStore.uploadProgress }}%</span>
    </div>

    <!-- 提交按钮 -->
    <button
      :disabled="!selectedFile || uiStore.uploading"
      @click="submitJob"
    >
      {{ uiStore.uploading ? '上传中...' : '开始智能剪辑' }}
    </button>

    <!-- 错误提示 -->
    <p v-if="errorMsg" class="error">{{ errorMsg }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useUIStore } from '../stores/ui'
import { createJob } from '../api/jobs'

const router = useRouter()
const uiStore = useUIStore()

const fileInputRef = ref(null)
const selectedFile = ref(null)
const targetDuration = ref(30)
const adTone = ref('')
const errorMsg = ref('')

const fileSizeMB = computed(() => {
  return selectedFile.value ? (selectedFile.value.size / 1024 / 1024).toFixed(1) : 0
})

function triggerFileInput() {
  fileInputRef.value?.click()
}

function onFileChange(e) {
  selectedFile.value = e.target.files[0] || null
}

function onDrop(e) {
  const file = e.dataTransfer.files[0]
  if (file?.type.startsWith('video/')) {
    selectedFile.value = file
  }
}

async function submitJob() {
  if (!selectedFile.value) return
  errorMsg.value = ''
  uiStore.setUploading(true, 0)
  try {
    // TODO: 接入上传进度回调（axios onUploadProgress）
    const result = await createJob(selectedFile.value, {
      targetDurationSeconds: targetDuration.value,
      adTone: adTone.value || undefined,
    })
    router.push({ name: 'JobDetail', params: { jobId: result.job_id } })
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    uiStore.setUploading(false)
  }
}
</script>

<style scoped>
/* TODO: 实现样式 */
.upload-view { max-width: 600px; margin: 40px auto; padding: 24px; }
.upload-area { border: 2px dashed #ccc; border-radius: 8px; padding: 48px; text-align: center; cursor: pointer; }
.params-section { margin: 24px 0; display: flex; gap: 24px; flex-direction: column; }
.progress-bar { height: 8px; background: #eee; border-radius: 4px; overflow: hidden; margin: 12px 0; }
.progress-bar div { height: 100%; background: #3b82f6; transition: width 0.3s; }
button { width: 100%; padding: 12px; background: #3b82f6; color: #fff; border: none; border-radius: 6px; cursor: pointer; }
button:disabled { opacity: 0.5; cursor: not-allowed; }
.error { color: red; margin-top: 8px; }
.hint { font-size: 12px; color: #888; }
</style>
