/**
 * Pinia Store - Jobs
 * 管理任务快照状态、列表、SSE 接收到的增量更新
 *
 * 数据流：
 *   快照 GET /api/jobs/{id} → state.currentJob
 *   SSE  progress 事件     → patch currentJob
 *   SSE  done 事件         → 标记终态，触发 result 拉取
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { listJobs, getJob, getJobResult } from '../api/jobs'

export const useJobsStore = defineStore('jobs', () => {
  // ── State ─────────────────────────────────────────────────
  /** @type {import('vue').Ref<Array>} */
  const jobList = ref([])
  const jobListTotal = ref(0)

  /** @type {import('vue').Ref<Object|null>} 当前查看的任务快照 */
  const currentJob = ref(null)

  /** @type {import('vue').Ref<Object|null>} 任务完成后的结果 */
  const currentResult = ref(null)

  /** @type {import('vue').Ref<string[]>} SSE 日志消息列表（最多 100 条）*/
  const logMessages = ref([])

  const loading = ref(false)
  const error = ref(null)

  // ── Getters ───────────────────────────────────────────────
  const isTerminal = computed(() => {
    const status = currentJob.value?.status
    return status === 'SUCCEEDED' || status === 'FAILED'
  })

  const progressPct = computed(() => currentJob.value?.progress_pct ?? 0)

  // ── Actions ───────────────────────────────────────────────

  /** 加载任务列表 */
  async function fetchJobList(page = 1, pageSize = 20) {
    loading.value = true
    error.value = null
    try {
      const res = await listJobs(page, pageSize)
      jobList.value = res.items ?? []
      jobListTotal.value = res.total ?? 0
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  /** 加载单个任务快照（进入详情页时调用）*/
  async function fetchJob(jobId) {
    loading.value = true
    error.value = null
    currentResult.value = null
    logMessages.value = []
    try {
      currentJob.value = await getJob(jobId)
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  /** 接收 SSE progress 事件，增量更新快照 */
  function applyProgressEvent(data) {
    if (!currentJob.value) return
    currentJob.value = {
      ...currentJob.value,
      status: data.status,
      progress_pct: data.progress_pct,
      stage_label: data.stage_label,
    }
  }

  /** 接收 SSE log 事件，追加日志 */
  function appendLog(data) {
    logMessages.value.push(data)
    if (logMessages.value.length > 100) {
      logMessages.value.shift()
    }
  }

  /** 接收 SSE done 事件，标记终态 */
  async function applyDoneEvent(data) {
    if (!currentJob.value) return
    currentJob.value = {
      ...currentJob.value,
      status: data.status,
      progress_pct: data.progress_pct,
      failure_reason: data.failure_reason ?? null,
    }
    // 成功后自动拉取结果
    if (data.status === 'SUCCEEDED') {
      await fetchResult(currentJob.value.job_id)
    }
  }

  /** 拉取任务完成结果 */
  async function fetchResult(jobId) {
    try {
      currentResult.value = await getJobResult(jobId)
    } catch (e) {
      error.value = e.message
    }
  }

  return {
    jobList,
    jobListTotal,
    currentJob,
    currentResult,
    logMessages,
    loading,
    error,
    isTerminal,
    progressPct,
    fetchJobList,
    fetchJob,
    applyProgressEvent,
    appendLog,
    applyDoneEvent,
    fetchResult,
  }
})
