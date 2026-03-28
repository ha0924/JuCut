import axios from 'axios'

/**
 * 全局唯一 Axios 实例。
 * 所有 API 调用必须通过此实例，不得自行创建 axios 实例。
 */
const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 120_000, // 视频上传可能较慢
})

// 响应拦截器：统一记录错误日志
client.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error(
      '[API Error]',
      err.config?.method?.toUpperCase(),
      err.config?.url,
      err.response?.status,
      err.message,
    )
    return Promise.reject(err)
  },
)

export default client
