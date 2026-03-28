<template>
  <div class="upload-view">
    <el-card class="upload-card" shadow="never">
      <template #header>
        <div class="card-header">
          <el-icon size="20"><Upload /></el-icon>
          <span>上传短剧视频</span>
        </div>
      </template>

      <el-form :model="form" label-width="120px" class="upload-form">
        <!-- 视频上传区域 -->
        <el-form-item label="视频文件" required>
          <VideoUploader
            v-model:file="form.file"
            :upload-progress="uploadProgress"
            @change="handleFileChange"
          />
        </el-form-item>

        <!-- 目标时长 -->
        <el-form-item label="目标时长（秒）">
          <el-slider
            v-model="form.targetDuration"
            :min="5"
            :max="300"
            :step="5"
            show-input
            style="max-width: 400px"
          />
          <div class="form-hint">广告成片的目标时长，推荐 15-60 秒</div>
        </el-form-item>

        <!-- 广告风格 -->
        <el-form-item label="广告风格">
          <el-radio-group v-model="form.adTone">
            <el-radio-button value="emotional">感情向</el-radio-button>
            <el-radio-button value="humor">幽默风</el-radio-button>
            <el-radio-button value="epic">史诗感</el-radio-button>
          </el-radio-group>
        </el-form-item>

        <!-- 提交按钮 -->
        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="isUploading"
            :disabled="!form.file"
            @click="handleSubmit"
          >
            <el-icon><VideoPlay /></el-icon>
            开始剪辑
          </el-button>
          <span v-if="isUploading" class="upload-hint">
            正在上传... {{ uploadProgress }}%
          </span>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 功能说明 -->
    <el-card class="info-card" shadow="never">
      <template #header>工作原理</template>
      <el-steps direction="vertical" :active="4">
        <el-step title="① 音频提取" description="FFmpeg 自动提取视频音频" />
        <el-step title="② 语音识别" description="Whisper API 生成带时间戳字幕" />
        <el-step title="③ AI 分析 + 脚本生成" description="LLM 分析剧情，生成最优剪辑方案" />
        <el-step title="④ 自动剪辑渲染" description="MoviePy 自动完成剪辑合成，输出成片" />
      </el-steps>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useJobsStore } from '../stores/jobs'
import VideoUploader from '../components/VideoUploader.vue'

const router = useRouter()
const store = useJobsStore()

const form = reactive({
  file: null,
  targetDuration: 30,
  adTone: 'emotional',
})

const isUploading = ref(false)
const uploadProgress = ref(0)

function handleFileChange(file) {
  form.file = file
}

async function handleSubmit() {
  if (!form.file) {
    ElMessage.warning('请先选择视频文件')
    return
  }

  isUploading.value = true
  uploadProgress.value = 0

  try {
    const job = await store.uploadVideo(
      form.file,
      { targetDuration: form.targetDuration, adTone: form.adTone },
      (pct) => { uploadProgress.value = pct },
    )

    ElMessage.success('任务创建成功，正在处理...')
    router.push(`/jobs/${job.id}`)
  } catch (e) {
    const msg = e.response?.data?.detail ?? '上传失败，请重试'
    ElMessage.error(msg)
  } finally {
    isUploading.value = false
    uploadProgress.value = 0
  }
}
</script>

<style scoped>
.upload-view {
  display: grid;
  grid-template-columns: 1fr 340px;
  gap: 24px;
  align-items: start;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.upload-form {
  padding: 8px 0;
}

.form-hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-top: 4px;
}

.upload-hint {
  margin-left: 12px;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}

.info-card {
  position: sticky;
  top: 24px;
}

@media (max-width: 768px) {
  .upload-view {
    grid-template-columns: 1fr;
  }
}
</style>
