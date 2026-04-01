/**
 * API 层 - Jobs 相关接口
 * 对应后端：POST/GET /api/jobs/*
 */
import client from './client'

/**
 * 创建任务（上传视频）
 * @param {File} videoFile - 视频文件
 * @param {Object} options - { targetDurationSeconds, adTone }
 * @returns {Promise<{job_id: string, status: string, created_at: string}>}
 */
export async function createJob(videoFile, options = {}) {
  const formData = new FormData()
  formData.append('video', videoFile)
  if (options.targetDurationSeconds) {
    formData.append('target_duration_seconds', options.targetDurationSeconds)
  }
  if (options.adTone) {
    formData.append('ad_tone', options.adTone)
  }

  return client.post('/api/jobs', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/**
 * 获取任务列表
 * @param {number} page
 * @param {number} pageSize
 * @returns {Promise<{items: Array, total: number, page: number, page_size: number}>}
 */
export async function listJobs(page = 1, pageSize = 20) {
  return client.get('/api/jobs', { params: { page, page_size: pageSize } })
}

/**
 * 获取任务状态快照（优先 Redis Hash，miss 时回落 DB）
 * @param {string} jobId
 * @returns {Promise<JobSnapshot>}
 */
export async function getJob(jobId) {
  return client.get(`/api/jobs/${jobId}`)
}

/**
 * 获取任务成功结果（成片URL + 脚本 + 字幕）
 * @param {string} jobId
 * @returns {Promise<JobResult>}
 */
export async function getJobResult(jobId) {
  return client.get(`/api/jobs/${jobId}/result`)
}

/**
 * 返回 SSE 订阅 URL（由 useJobSSE 直接使用）
 * @param {string} jobId
 * @returns {string}
 */
export function getJobEventsUrl(jobId) {
  const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
  return `${base}/api/jobs/${jobId}/events`
}
