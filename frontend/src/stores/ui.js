/**
 * Pinia Store - UI
 * 管理全局 UI 状态（loading、toast 通知、侧边栏等）
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUIStore = defineStore('ui', () => {
  // ── State ─────────────────────────────────────────────────
  /** 全局上传中状态（上传进度条） */
  const uploading = ref(false)
  const uploadProgress = ref(0)

  /** Toast 通知队列 */
  const toasts = ref([])

  // ── Actions ───────────────────────────────────────────────
  function showToast(message, type = 'info', duration = 3000) {
    const id = Date.now()
    toasts.value.push({ id, message, type })
    setTimeout(() => {
      toasts.value = toasts.value.filter((t) => t.id !== id)
    }, duration)
  }

  function setUploading(val, progress = 0) {
    uploading.value = val
    uploadProgress.value = progress
  }

  return {
    uploading,
    uploadProgress,
    toasts,
    showToast,
    setUploading,
  }
})
