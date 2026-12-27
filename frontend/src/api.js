// Every call to the FastAPI backend goes through here.
//
//   page ──► api.get('/movies') ──► fetch('/api/movies') ──► FastAPI
//                                     + Authorization header when logged in
//
// VITE_API_URL is set when the frontend is hosted apart from the API (e.g. Render).
// Otherwise '/api' is used, and Vite (dev) or nginx (Docker) forwards it to FastAPI.
const BASE_URL = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const TOKEN_KEY = 'movie_token'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

// FastAPI errors look like {"detail": "..."} or, for bad input, {"detail": [{"msg": "..."}]}
function errorMessage(body, status) {
  const detail = body?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  return `Something went wrong (${status})`
}

async function request(path, { method = 'GET', params, json, form } = {}) {
  const url = new URL(BASE_URL + path, window.location.origin)
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== '') url.searchParams.set(key, value)
  })

  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let body
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = new URLSearchParams(form)
  }

  let response
  try {
    response = await fetch(url, { method, headers, body })
  } catch {
    throw new ApiError(0, 'Could not reach the API. Is it running?')
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, errorMessage(data, response.status))
  return data
}

export const api = {
  // movies
  searchTitles: (search) => request('/movies', { params: { search, limit: 12 } }),
  similar: (movieId, k = 10) => request(`/movies/${movieId}/recommendations`, { params: { k } }),
  describe: (q, k = 10) => request('/search', { params: { q, k } }),

  // accounts
  signUp: (username, password) => request('/users', { method: 'POST', json: { username, password } }),
  logIn: (username, password) => request('/auth/login', { method: 'POST', form: { username, password } }),
  me: () => request('/users/me'),

  // ratings and personal picks
  ratings: (userId) => request(`/users/${userId}/ratings`),
  rate: (userId, movieId, stars) => request(`/users/${userId}/ratings/${movieId}`, { method: 'PUT', json: { stars } }),
  forYou: (userId, k = 10) => request(`/users/${userId}/for-you`, { params: { k } }),
  explained: (userId, k = 5) => request(`/users/${userId}/for-you/explained`, { params: { k } }),

  // chat
  chat: (messages) => request('/chat', { method: 'POST', json: { messages, k: 5 } }),
}
