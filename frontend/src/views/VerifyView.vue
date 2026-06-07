<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { store } from '../store'
import { Loader2, AlertCircle } from '@lucide/vue'

const route = useRoute()
const router = useRouter()
const isLoading = ref(true)
const errorMessage = ref('')

onMounted(async () => {
  const token = route.params.token
  if (!token) {
    isLoading.value = false
    errorMessage.value = 'Kein Verifizierungs-Token bereitgestellt.'
    return
  }

  try {
    const response = await fetch(`/api/auth/verify/${token}`)
    const data = await response.json()
    
    if (response.ok) {
      // Save authenticated state
      store.user = data
      store.isAuthenticated = true
      localStorage.setItem('isAuthenticated', 'true')
      
      // Redirect to dashboard
      router.push('/dashboard')
    } else {
      errorMessage.value = data.message || 'Die Verifizierung ist fehlgeschlagen.'
    }
  } catch (e) {
    errorMessage.value = 'Netzwerkfehler beim Anmelden. Bitte versuchen Sie es erneut.'
  } finally {
    isLoading.value = false
  }
})
</script>

<template>
  <div class="verify-container">
    <div class="card verify-card text-center flex flex-col align-center gap-lg">
      <div v-if="isLoading" class="loading-state flex flex-col align-center gap-md">
        <Loader2 class="spinner-icon" />
        <h2>Verbindung wird hergestellt...</h2>
        <p>Ihr Login-Token wird überprüft. Bitte warten Sie einen Augenblick.</p>
      </div>

      <div v-else class="error-state flex flex-col align-center gap-lg">
        <AlertCircle class="error-icon" />
        <div class="error-text">
          <h2>Anmeldung fehlgeschlagen</h2>
          <p>{{ errorMessage }}</p>
        </div>
        <router-link to="/login" class="btn btn-primary">
          Zurück zum Login
        </router-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
.verify-container {
  flex-grow: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.verify-card {
  width: 480px;
  max-width: 100%;
  padding: 40px;
  border-radius: var(--radius-lg);
}

.spinner-icon {
  width: 48px;
  height: 48px;
  color: var(--primary);
  animation: spin 1.5s infinite linear;
}

.error-icon {
  width: 56px;
  height: 56px;
  color: hsl(356, 75%, 50%);
}

.error-text h2 {
  font-size: 1.5rem;
  margin-bottom: 8px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
