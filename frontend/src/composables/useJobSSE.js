/**
 * Composable - useJobSSE
 * 封装 SSE 订阅逻辑，对接 jobs store 处理事件
 *
 * 使用模式（参考 docs/SSE任务执行情况响应.md § 3.2）：
 *   1. 进入任务详情页 → fetchJob 拉快照
 *   2. 非终态 → connect(jobId) 建立 SSE
 *   3. 收 progress → applyProgressEvent
 *   4. 收 log      → appendLog
 *   5. 收 done     → applyDoneEvent，disconnect()
 *   6. onUnmounted → disconnect()
 */
import { ref, onUnmounted } from 'vue'
import { useJobsStore } from '../stores/jobs'
import { getJobEventsUrl } from '../api/jobs'

export function useJobSSE() {
  const jobsStore = useJobsStore()

  /** @type {EventSource|null} */
  let eventSource = null
  const connected = ref(false)

  /**
   * 建立 SSE 连接
   * @param {string} jobId
   */
  function connect(jobId) {
    if (eventSource) disconnect()

    const url = getJobEventsUrl(jobId)
    eventSource = new EventSource(url)
    connected.value = true

    // ── progress 事件：阶段推进 ─────────────────────────────
    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data)
        jobsStore.applyProgressEvent(data)
      } catch (err) {
        console.error('[SSE] progress parse error', err)
      }
    })

    // ── log 事件：执行日志 ──────────────────────────────────
    eventSource.addEventListener('log', (e) => {
      try {
        const data = JSON.parse(e.data)
        jobsStore.appendLog(data)
      } catch (err) {
        console.error('[SSE] log parse error', err)
      }
    })

    // ── done 事件：终态通知 ─────────────────────────────────
    eventSource.addEventListener('done', (e) => {
      try {
        const data = JSON.parse(e.data)
        jobsStore.applyDoneEvent(data)
      } catch (err) {
        console.error('[SSE] done parse error', err)
      } finally {
        disconnect()
      }
    })

    // ── 连接错误 / 重连 ─────────────────────────────────────
    eventSource.onerror = async () => {
      console.warn('[SSE] connection error, attempting recovery...')
      disconnect()
      // 重连前先拉快照，防止漏消息（参考文档 § 3.1）
      if (jobId) {
        await jobsStore.fetchJob(jobId)
        const status = jobsStore.currentJob?.status
        const terminal = status === 'SUCCEEDED' || status === 'FAILED'
        if (!terminal) {
          // 短暂延迟后重连
          setTimeout(() => connect(jobId), 2000)
        }
      }
    }
  }

  /** 断开 SSE 连接 */
  function disconnect() {
    if (eventSource) {
      eventSource.close()
      eventSource = null
      connected.value = false
    }
  }

  // 组件卸载时自动清理
  onUnmounted(() => disconnect())

  return { connect, disconnect, connected }
}
