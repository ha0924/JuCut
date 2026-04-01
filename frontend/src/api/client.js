/**
 * API 层 - 基础 HTTP 客户端
 * 封装 axios 实例，统一处理：baseURL、请求头、错误拦截
 */
import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// ── 请求拦截器 ──────────────────────────────────────────────
client.interceptors.request.use(
  (config) => {
    // TODO: 如果引入鉴权，在此处注入 Authorization header
    return config
  },
  (error) => Promise.reject(error)
)

// ── 响应拦截器 ──────────────────────────────────────────────
client.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    console.error('[API Error]', message, error)
    return Promise.reject(new Error(message))
  }
)

export default client
export { BASE_URL }
