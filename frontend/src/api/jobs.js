import client from './client'

/**
 * 上传视频，创建处理任务。
 * @param {File} file - 视频文件
 * @param {Object} params - { targetDuration, adTone }
 * @param {Function} onProgress - 上传进度回调 (0-100)
 */
export const uploadJob = (file, params = {}, onProgress) => {
  const form = new FormData()
  form.append('file', file)
  form.append('target_duration', params.targetDuration ?? 30)
  form.append('ad_tone', params.adTone ?? 'emotional')

  return client.post('/api/jobs', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
}

/**
 * 获取任务列表（分页）。
 */
export const fetchJobs = (limit = 20, offset = 0) =>
  client.get('/api/jobs', { params: { limit, offset } })

/**
 * 获取单个任务状态快照。
 */
export const fetchJob = (jobId) => client.get(`/api/jobs/${jobId}`)

/**
 * 获取任务处理结果（仅 SUCCEEDED 可用）。
 */
export const fetchResult = (jobId) => client.get(`/api/jobs/${jobId}/result`)
