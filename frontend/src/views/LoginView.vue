<script setup lang="ts">
import { ref } from 'vue'
import { Mail, CheckCircle, ArrowRight } from '@lucide/vue'

const email = ref('')
const isSubmitted = ref(false)
const isLoading = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const handleSubmit = async () => {
  if (!email.value) return
  
  isLoading.value = true
  errorMessage.value = ''
  successMessage.value = ''
  
  try {
    const response = await fetch('/api/auth/magic-link', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ email: email.value })
    })
    
    const data = await response.json()
    if (response.ok) {
      isSubmitted.value = true
      successMessage.value = data.message
    } else {
      errorMessage.value = data.message || 'Ein Fehler ist aufgetreten.'
    }
  } catch (e) {
    errorMessage.value = 'Netzwerkfehler. Bitte versuchen Sie es erneut.'
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="login-container">
    <div class="card login-card text-center">
      <div class="brand-header">
        <div class="brand-logo">
          <Mail class="logo-icon" />
        </div>
        <h1>Vernehmlassungen</h1>
        <p>Geben Sie Ihre E-Mail-Adresse ein, um einen Magic Link für den Login zu erhalten.</p>
      </div>

      <div v-if="!isSubmitted" class="form-area">
        <form @submit.prevent="handleSubmit" class="flex flex-col gap-md">
          <div class="input-group">
            <label for="email">E-Mail-Adresse</label>
            <input 
              type="email" 
              id="email" 
              v-model="email" 
              placeholder="name@fraktion.ch" 
              required
              :disabled="isLoading"
            />
          </div>
          
          <div v-if="errorMessage" class="error-banner">
            {{ errorMessage }}
          </div>
          
          <button type="submit" class="btn btn-primary w-full" :disabled="isLoading">
            <span v-if="isLoading">Sende Link...</span>
            <span v-else class="flex align-center gap-md">
              Link anfordern <ArrowRight class="btn-arrow" />
            </span>
          </button>
        </form>
      </div>

      <div v-else class="success-area flex flex-col align-center gap-lg">
        <CheckCircle class="success-icon" />
        <div class="success-text">
          <h3>E-Mail gesendet!</h3>
          <p>{{ successMessage }}</p>
        </div>
        <p class="email-info">
          Wir haben einen Link an <strong>{{ email }}</strong> gesendet. Bitte prüfen Sie auch Ihren Spam-Ordner.
        </p>
        <button @click="isSubmitted = false" class="btn btn-secondary btn-sm">
          Zurück
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-container {
  flex-grow: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.login-card {
  width: 440px;
  max-width: 100%;
  padding: 40px;
  display: flex;
  flex-direction: column;
  gap: 32px;
  border-radius: var(--radius-lg);
}

.brand-header {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}

.brand-logo {
  width: 64px;
  height: 64px;
  border-radius: var(--radius-md);
  background: var(--primary-glow);
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
}

.logo-icon {
  width: 32px;
  height: 32px;
  color: var(--primary);
}

.brand-header h1 {
  font-size: 1.75rem;
  letter-spacing: -0.03em;
}

.brand-header p {
  font-size: 0.95rem;
}

.input-group {
  text-align: left;
}

.error-banner {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.3);
  color: rgb(239, 68, 68);
  padding: 10px;
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
  text-align: left;
}

.btn-arrow {
  width: 18px;
  height: 18px;
}

.success-icon {
  width: 56px;
  height: 56px;
  color: var(--color-agree-e);
}

.success-text h3 {
  font-size: 1.25rem;
  margin-bottom: 6px;
}

.email-info {
  font-size: 0.9rem;
}

.btn-sm {
  padding: 8px 16px;
  font-size: 0.9rem;
}
</style>
