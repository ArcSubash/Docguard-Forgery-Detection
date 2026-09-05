import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api'

const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
})

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('docguard_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Handle 401 responses
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isAuthRoute = error.config?.url?.includes('/auth/login') || error.config?.url?.includes('/auth/register')
    if (error.response?.status === 401 && !isAuthRoute) {
      localStorage.removeItem('docguard_token')
      localStorage.removeItem('docguard_user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// ── Auth ──────────────────────────────────────────────────
export const authAPI = {
  register: async (name, email, password, confirmPassword) => {
    const { data } = await api.post('/auth/register', { name, email, password, confirmPassword })
    return data
  },
  login: async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password })
    return data
  },
  getMe: async () => {
    const { data } = await api.get('/auth/me')
    return data
  },
}

// ── Documents ─────────────────────────────────────────────
export const documentsAPI = {
  upload: async (file, onProgress) => {
    const formData = new FormData()
    formData.append('document', file)
    const { data } = await api.post('/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress,
    })
    return data
  },
  list: async (page = 1, limit = 10) => {
    const { data } = await api.get(`/documents?page=${page}&limit=${limit}`)
    return data
  },
  get: async (id) => {
    const { data } = await api.get(`/documents/${id}`)
    return data
  },
  delete: async (id) => {
    const { data } = await api.delete(`/documents/${id}`)
    return data
  },
}

// ── Analysis ──────────────────────────────────────────────
export const analysisAPI = {
  start: async (documentId) => {
    const { data } = await api.post(`/analysis/${documentId}/start`)
    return data
  },
  get: async (documentId) => {
    const { data } = await api.get(`/analysis/${documentId}`)
    return data
  },
}

// ── Reports ───────────────────────────────────────────────
export const reportsAPI = {
  get: async (documentId) => {
    const { data } = await api.get(`/reports/${documentId}`)
    return data
  },
}

// ── Providers ─────────────────────────────────────────────
export const providersAPI = {
  list: async () => {
    const { data } = await api.get('/providers')
    return data
  },
  create: async (provider) => {
    const { data } = await api.post('/providers', provider)
    return data
  },
  update: async (id, updates) => {
    const { data } = await api.put(`/providers/${id}`, updates)
    return data
  },
  delete: async (id) => {
    const { data } = await api.delete(`/providers/${id}`)
    return data
  },
}

// ── Admin ─────────────────────────────────────────────────
export const adminAPI = {
  getStats: async () => {
    const { data } = await api.get('/admin/stats')
    return data
  },
  getUsers: async () => {
    const { data } = await api.get('/admin/users')
    return data
  },
  updateUserRole: async (id, role) => {
    const { data } = await api.put(`/admin/users/${id}/role`, { role })
    return data
  },
}

export default api
