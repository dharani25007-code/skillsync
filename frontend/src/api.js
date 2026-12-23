const defaultApiUrl = import.meta.env.PROD
  ? 'https://skillsync-x7m7.onrender.com'
  : 'http://127.0.0.1:8000'

export const API = (import.meta.env.VITE_API_URL || defaultApiUrl).replace(/\/+$/, '')
export const API_REQUEST_TIMEOUT_MS = 75_000
