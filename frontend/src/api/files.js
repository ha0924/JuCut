/**
 * 构建任务文件的访问 URL。
 * @param {string} jobId - 任务 ID
 * @param {string} filename - 文件名
 * @returns {string} 文件 URL
 */
export const fileUrl = (jobId, filename) => {
  const base = import.meta.env.VITE_API_BASE_URL || ''
  return `${base}/api/files/${jobId}/${filename}`
}
