import axios from 'axios'

// 根据环境自动切换 API 地址
const baseURL =
  import.meta.env.MODE === 'production'
    ? '/api' // 生产环境使用相对路径
    : 'http://localhost:8000' // 开发环境使用本地地址

const request = axios.create({
  baseURL: baseURL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器（可选，用于添加 token 等）
request.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    return Promise.reject(error)
  },
)

// 响应拦截器（可选，用于统一处理错误）
request.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  },
)

export default request
