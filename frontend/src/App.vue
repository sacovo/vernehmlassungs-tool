<script setup lang="ts">
import { onMounted } from 'vue'
import { store } from './store'
import { LogOut, CheckSquare, User as UserIcon } from '@lucide/vue'

onMounted(async () => {
  await store.checkAuth()
})
</script>

<template>
  <div class="app-layout">
    <!-- Premium Header Navbar (Only when authenticated) -->
    <header v-if="store.isAuthenticated" class="navbar">
      <div class="container navbar-container">
        <router-link to="/dashboard" class="logo-area">
          <CheckSquare class="logo-icon" />
          <span class="logo-text">Vernehmlassungs-Tool</span>
        </router-link>
        
        <div class="user-menu" v-if="store.user">
          <div class="user-badge card">
            <UserIcon class="badge-icon" />
            <span class="user-name">{{ store.user.first_name }} {{ store.user.last_name }}</span>
            <span class="role-badge">{{ store.user.role }}</span>
          </div>
          
          <button @click="store.logout()" class="btn btn-secondary btn-icon" title="Abmelden">
            <LogOut class="btn-icon-svg" />
            <span>Abmelden</span>
          </button>
        </div>
      </div>
    </header>

    <!-- Global App Loading State -->
    <main class="main-content">
      <div v-if="store.isLoading" class="loading-screen text-center">
        <div class="spinner"></div>
        <p>Sitzung wird überprüft...</p>
      </div>
      <router-view v-else></router-view>
    </main>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.navbar {
  background: var(--bg-card);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 100;
}

.navbar-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 70px;
}

.logo-area {
  display: flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: var(--text-primary);
}

.logo-icon {
  width: 28px;
  height: 28px;
  color: var(--primary);
}

.logo-text {
  font-family: var(--font-title);
  font-weight: 800;
  font-size: 1.25rem;
  letter-spacing: -0.02em;
}

.user-menu {
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  background: hsla(var(--hue-slate), 30%, 15%, 0.5);
  box-shadow: none;
}

.badge-icon {
  width: 16px;
  height: 16px;
  color: var(--text-secondary);
}

.user-name {
  font-size: 0.9rem;
  font-weight: 500;
}

.role-badge {
  font-size: 0.7rem;
  text-transform: uppercase;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--border);
  color: var(--text-secondary);
}

.btn-icon-svg {
  width: 16px;
  height: 16px;
}

.main-content {
  flex-grow: 1;
  display: flex;
  flex-direction: column;
}

.loading-screen {
  margin: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 40px;
}

.spinner {
  width: 48px;
  height: 48px;
  border: 4px solid var(--border);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 1s infinite linear;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
