import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

// We will dynamically import views for cleaner code split
const routes: Array<RouteRecordRaw> = [
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('./views/LoginView.vue'),
    meta: { requiresGuest: true }
  },
  {
    path: '/auth/verify/:token',
    name: 'Verify',
    component: () => import('./views/VerifyView.vue')
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('./views/DashboardView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/vernehmlassung/:id',
    name: 'VernehmlassungDetail',
    component: () => import('./views/VernehmlassungDetailView.vue'),
    meta: { requiresAuth: true }
  },
  // Catch-all route to redirect back to dashboard
  {
    path: '/:pathMatch(.*)*',
    redirect: '/dashboard'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// Navigation guards for auth checking
router.beforeEach(async (to, _from, next) => {
  // We can track auth status on the window or custom state.
  // We'll use a globally shared auth state check.
  const isAuthenticated = window.localStorage.getItem('isAuthenticated') === 'true'
  
  if (to.matched.some(record => record.meta.requiresAuth)) {
    if (!isAuthenticated) {
      next({ name: 'Login' })
    } else {
      next()
    }
  } else if (to.matched.some(record => record.meta.requiresGuest)) {
    if (isAuthenticated) {
      next({ name: 'Dashboard' })
    } else {
      next()
    }
  } else {
    next()
  }
})

export default router
