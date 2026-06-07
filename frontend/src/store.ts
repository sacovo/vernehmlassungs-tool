import { reactive } from 'vue'

export interface User {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  role: string
  is_approved: boolean
}

export const store = reactive({
  user: null as User | null,
  isAuthenticated: false,
  isLoading: true,
  
  async checkAuth() {
    this.isLoading = true
    try {
      const response = await fetch('/api/auth/me')
      if (response.ok) {
        this.user = await response.json()
        this.isAuthenticated = true
        localStorage.setItem('isAuthenticated', 'true')
      } else {
        this.clearAuth()
      }
    } catch (e) {
      console.error("Auth check failed:", e)
      this.clearAuth()
    } finally {
      this.isLoading = false
    }
  },
  
  clearAuth() {
    this.user = null
    this.isAuthenticated = false
    localStorage.removeItem('isAuthenticated')
  },
  
  async logout() {
    try {
      await fetch('/api/auth/logout', { method: 'POST' })
    } catch (e) {
      console.error("Logout failed:", e)
    } finally {
      this.clearAuth()
      window.location.href = '/login'
    }
  }
})
