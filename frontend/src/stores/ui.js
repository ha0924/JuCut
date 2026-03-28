import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUiStore = defineStore('ui', () => {
  // 全局 loading（覆盖层）
  const globalLoading = ref(false)
  const globalLoadingText = ref('加载中...')

  // 通知消息队列
  const notifications = ref([])

  function setLoading(loading, text = '加载中...') {
    globalLoading.value = loading
    globalLoadingText.value = text
  }

  function addNotification(message, type = 'info', duration = 3000) {
    const id = Date.now()
    notifications.value.push({ id, message, type, duration })
    if (duration > 0) {
      setTimeout(() => removeNotification(id), duration)
    }
  }

  function removeNotification(id) {
    const idx = notifications.value.findIndex((n) => n.id === id)
    if (idx >= 0) notifications.value.splice(idx, 1)
  }

  function showSuccess(msg) {
    addNotification(msg, 'success')
  }

  function showError(msg) {
    addNotification(msg, 'error', 5000)
  }

  return {
    globalLoading,
    globalLoadingText,
    notifications,
    setLoading,
    addNotification,
    removeNotification,
    showSuccess,
    showError,
  }
})
