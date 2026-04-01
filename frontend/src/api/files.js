/**
 * API 层 - Files 相关接口
 * 对应后端：GET /api/files/{job_id}/{filename}
 */
import { BASE_URL } from './client'

/**
 * 拼接文件访问 URL
 * @param {string} jobId
 * @param {string} filename
 * @returns {string}
 */
export function getFileUrl(jobId, filename) {
  return `${BASE_URL}/api/files/${jobId}/${filename}`
}
