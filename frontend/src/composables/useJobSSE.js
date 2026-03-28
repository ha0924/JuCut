import { ref, onMounted, onUnmounted } from 'vue'

/**
 * SSE 连接管理 Composable。
 *
 * 使用方式：
 *   const { status, progressPct, stageLabel, isDone, errorMsg } = useJobSSE(jobId)
 *
 * 注意事项：
 * - 组件 unmount 时自动关闭 SSE 连接
 * - 收到 done 事件后不再重连
 * - 若需要 Bearer Token 鉴权，需改用 fetch + ReadableStream
 *
 * @param {string} jobId - 任务 ID
 */
export function useJobSSE(jobId) {
  const status = ref(null)
  const progressPct = ref(0)
  const stageLabel = ref('等待中...')
  const isDone = ref(false)
  const errorMsg = ref(null)

  let es = null

  function connect() {
    if (!jobId) return

    const url = `/api/jobs/${jobId}/events`
    es = new EventSource(url)

    // 进度事件
    es.addEventListener('progress', (e) => {
      try {
        const d = JSON.parse(e.data)
        status.value = d.status
        progressPct.value = d.progress_pct ?? 0
        stageLabel.value = d.stage_label ?? '处理中...'
      } catch (err) {
        console.error('[SSE] progress parse error', err)
      }
    })

    // 终态事件
    es.addEventListener('done', (e) => {
      try {
        const d = JSON.parse(e.data)
        status.value = d.status
        if (d.failure_reason) errorMsg.value = d.failure_reason
        isDone.value = true
      } catch (err) {
        console.error('[SSE] done parse error', err)
      } finally {
        es?.close()
      }
    })

    // 错误事件
    es.addEventListener('error', (e) => {
      try {
        const d = JSON.parse(e.data)
        errorMsg.value = d.message ?? '连接出错'
      } catch {
        errorMsg.value = '连接出错'
      }
      es?.close()
    })

    // 连接错误（网络断开等）
    es.onerror = () => {
      // 已终态则主动关闭，阻止浏览器自动重连
      if (isDone.value) es?.close()
    }
  }

  function disconnect() {
    es?.close()
    es = null
  }

  onMounted(connect)
  onUnmounted(disconnect)

  return {
    status,
    progressPct,
    stageLabel,
    isDone,
    errorMsg,
    disconnect,
  }
}
