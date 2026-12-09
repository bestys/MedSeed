import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, clearSession, getStoredUser, getToken, setSession } from '../api/http'

const HEARTBEAT_MS = 45000

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getToken())
  const user = ref(getStoredUser())
  let heartbeatTimer = 0

  const isLoggedIn = computed(() => Boolean(token.value && user.value))
  const isAdmin = computed(() => user.value?.role === 'admin')
  const isReviewer = computed(() => ['reviewer', 'admin'].includes(user.value?.role))
  const canAuthor = computed(() => {
    if (user.value?.role === 'admin') return true
    return user.value?.role === 'reviewer' && !user.value?.locale_expertise
  })

  function save(accessToken, profile) {
    token.value = accessToken
    user.value = profile
    setSession(accessToken, profile)
  }

  async function login(username, password) {
    const data = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password })
    })
    save(data.access_token, data.user)
    startPresence()
    return data.user
  }

  async function register(payload) {
    const data = await api('/api/auth/register', {
      method: 'POST',
      body: payload instanceof FormData ? payload : JSON.stringify(payload)
    })
    if (data.pending_approval || !data.access_token) {
      return data
    }
    save(data.access_token, data.user)
    startPresence()
    return data
  }

  async function fetchMe() {
    if (!token.value) return null
    const profile = await api('/api/auth/me')
    user.value = profile
    setSession(token.value, profile)
    return profile
  }

  async function sendHeartbeat() {
    if (!token.value) return
    try {
      await api('/api/auth/heartbeat', { method: 'POST' })
    } catch {
      /* keep session locally; next API call will surface 401 */
    }
  }

  function startPresence() {
    stopPresence()
    if (!token.value) return
    sendHeartbeat()
    heartbeatTimer = window.setInterval(sendHeartbeat, HEARTBEAT_MS)
    window.addEventListener('beforeunload', sendHeartbeatKeepalive)
  }

  function sendHeartbeatKeepalive() {
    if (!token.value) return
    fetch('/api/auth/heartbeat', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token.value}` },
      keepalive: true
    }).catch(() => {})
  }

  function stopPresence() {
    if (heartbeatTimer) {
      window.clearInterval(heartbeatTimer)
      heartbeatTimer = 0
    }
    window.removeEventListener('beforeunload', sendHeartbeatKeepalive)
  }

  async function logout() {
    try {
      if (token.value) {
        await api('/api/auth/logout', { method: 'POST' })
      }
    } catch {
      /* still clear local session */
    }
    stopPresence()
    token.value = ''
    user.value = null
    clearSession()
  }

  return {
    token,
    user,
    isLoggedIn,
    isAdmin,
    isReviewer,
    canAuthor,
    login,
    register,
    fetchMe,
    logout,
    save,
    startPresence
  }
})
