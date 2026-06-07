// CSRF Token fetch interceptor for Django session auth
const originalFetch = window.fetch
window.fetch = async (input, init) => {
  const method = init?.method?.toUpperCase() || 'GET'
  if (['POST', 'PUT', 'DELETE', 'PATCH'].includes(method)) {
    // Read csrftoken cookie
    const name = 'csrftoken'
    const value = `; ${document.cookie}`
    const parts = value.split(`; ${name}=`)
    let csrfToken = ''
    if (parts.length === 2) {
      csrfToken = parts.pop()?.split(';').shift() || ''
    }

    if (csrfToken) {
      init = init || {}
      const headers = new Headers(init.headers || {})
      if (!headers.has('X-CSRFToken')) {
        headers.set('X-CSRFToken', csrfToken)
      }
      init.headers = headers
    }
  }
  return originalFetch(input, init)
}

import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(router)
app.mount('#app')
