import axios from 'axios'

const http = axios.create({ baseURL: '/api', timeout: 30000 })

export const DEMO_USER = { username: 'fan', password: 'fan123' }

let refreshing = null

/** 用演示账号换取 JWT（后端未启动时抛错，由调用方忽略） */
export async function loginDemo() {
  const { data: r } = await axios.post('/api/auth/login', DEMO_USER)
  const token = r && r.code === 0 && r.data && r.data.token
  if (token) {
    localStorage.setItem('token', token)
    if (r.data.username) {
      localStorage.setItem('user', JSON.stringify({
        username: r.data.username, role: r.data.role,
      }))
    }
    return token
  }
  throw new Error('登录未返回 token')
}

/** 已有 token 返回 true，否则尝试静默登录 */
export async function ensureToken() {
  if (localStorage.getItem('token')) return true
  try {
    await loginDemo()
    return true
  } catch (e) {
    return false
  }
}

http.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token')
  if (t) cfg.headers.Authorization = `Bearer ${t}`
  return cfg
})

http.interceptors.response.use(
  (r) => r,
  async (err) => {
    const status = err.response && err.response.status
    // token 失效：重新登录后重放一次原请求，
    // 避免用户看到「请确认后端已启动」这种误导性提示
    if (status === 401 || status === 403) {
      const cfg = err.config || {}
      if (!cfg.__retried) {
        cfg.__retried = true
        localStorage.removeItem('token')
        try {
          if (!refreshing) refreshing = loginDemo().finally(() => { refreshing = null })
          const token = await refreshing
          cfg.headers = cfg.headers || {}
          cfg.headers.Authorization = `Bearer ${token}`
          return http.request(cfg)
        } catch (e) {
          // 登录也失败：透传原错误，页面给出可读提示
        }
      }
    }
    return Promise.reject(err)
  }
)

export default http
