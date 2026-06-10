<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { store } from '../store'
import { Plus, FileText, Calendar, User, FolderPlus, Loader2, Info } from '@lucide/vue'

interface Vernehmlassung {
  id: number
  title: string
  department: string
  start_date: string | null
  end_date: string | null
  status: string
  penholder_name: string
}

interface Penholder {
  id: number
  first_name: string
  last_name: string
  role: string
  email: string
}

const router = useRouter()
const list = ref<Vernehmlassung[]>([])
const penholders = ref<Penholder[]>([])
const isLoading = ref(true)
const isSubmitting = ref(false)

// Form states
const showCreateForm = ref(false)
const showUserManagement = ref(false)
const newTitle = ref('')
const newDepartment = ref('')
const newStartDate = ref('')
const newEndDate = ref('')
const selectedPenholderId = ref<number | ''>('')
const selectedGroups = ref<string[]>(['GL', 'FRAKTION', 'FA'])
const rtfInput = ref<HTMLInputElement | null>(null)

// New user states
const newUsrEmail = ref('')
const newUsrFirstName = ref('')
const newUsrLastName = ref('')
const newUsrRole = ref('FRAKTION')
const isCreatingUser = ref(false)

const handleRtfCreate = async (event: Event) => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) return
  
  isSubmitting.value = true
  const formData = new FormData()
  formData.append('file', file)
  
  try {
    const response = await fetch('/api/vernehmlassungen/create-from-rtf', {
      method: 'POST',
      body: formData
    })
    
    if (response.ok) {
      const created = await response.json()
      showCreateForm.value = false
      router.push(`/vernehmlassung/${created.id}`)
    } else {
      const data = await response.json()
      alert(data.message || 'Import fehlgeschlagen.')
    }
  } catch (e) {
    alert('Netzwerkfehler beim Importieren der RTF-Datei.')
  } finally {
    isSubmitting.value = false
    if (rtfInput.value) {
      rtfInput.value.value = ''
    }
  }
}

const fetchList = async () => {
  isLoading.value = true
  try {
    const response = await fetch('/api/vernehmlassungen')
    if (response.ok) {
      list.value = await response.json()
    }
  } catch (e) {
    console.error("Failed to fetch vernehmlassungen list:", e)
  } finally {
    isLoading.value = false
  }
}

const fetchPenholders = async () => {
  if (store.user?.role !== 'ADMIN') return
  try {
    const response = await fetch('/api/auth/penholders')
    if (response.ok) {
      penholders.value = await response.json()
    }
  } catch (e) {
    console.error("Failed to fetch penholders list:", e)
  }
}

const handleCreate = async () => {
  if (!newTitle.value) return
  isSubmitting.value = true
  
  try {
    const response = await fetch('/api/vernehmlassungen/create', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        title: newTitle.value,
        department: newDepartment.value,
        start_date: newStartDate.value || null,
        end_date: newEndDate.value || null,
        penholder_id: selectedPenholderId.value || null,
        groups: selectedGroups.value
      })
    })
    
    if (response.ok) {
      // Reset form
      newTitle.value = ''
      newDepartment.value = ''
      newStartDate.value = ''
      newEndDate.value = ''
      selectedPenholderId.value = ''
      selectedGroups.value = ['GL', 'FRAKTION', 'FA']
      showCreateForm.value = false
      
      // Refresh list
      await fetchList()
    } else {
      const data = await response.json()
      alert(data.message || 'Erstellung fehlgeschlagen.')
    }
  } catch (e) {
    alert('Netzwerkfehler beim Erstellen der Vernehmlassung.')
  } finally {
    isSubmitting.value = false
  }
}

const handleCreateUser = async () => {
  if (!newUsrEmail.value) return
  isCreatingUser.value = true
  try {
    const response = await fetch('/api/auth/users/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: newUsrEmail.value,
        first_name: newUsrFirstName.value,
        last_name: newUsrLastName.value,
        role: newUsrRole.value
      })
    })
    if (response.ok) {
      newUsrEmail.value = ''
      newUsrFirstName.value = ''
      newUsrLastName.value = ''
      newUsrRole.value = 'FRAKTION'
      alert('Benutzer erfolgreich angelegt.')
      await fetchPenholders()
    } else {
      const err = await response.json()
      alert(err.message || 'Fehler beim Anlegen des Benutzers.')
    }
  } catch (e) {
    alert('Netzwerkfehler beim Anlegen des Benutzers.')
  } finally {
    isCreatingUser.value = false
  }
}

const getStatusLabel = (status: string) => {
  switch(status) {
    case 'IN_PREPARATION': return 'In Vorbereitung'
    case 'ONGOING': return 'Laufend'
    case 'COMPLETED': return 'Abgeschlossen'
    default: return status
  }
}

const getStatusClass = (status: string) => {
  switch(status) {
    case 'IN_PREPARATION': return 'badge-prep'
    case 'ONGOING': return 'badge-ongoing'
    case 'COMPLETED': return 'badge-completed'
    default: return ''
  }
}

onMounted(() => {
  fetchList()
  fetchPenholders()
})
</script>

<template>
  <div class="dashboard-container container">
    <!-- Welcome Panel -->
    <section class="welcome-section flex justify-between align-center">
      <div>
        <h1>{{ showUserManagement ? 'Benutzerverwaltung' : 'Meine Vernehmlassungen' }}</h1>
        <p v-if="!showUserManagement">Übersicht über alle freigegebenen Vernehmlassungen und Anhörungen.</p>
        <p v-else>Verwalten Sie die permanenten Benutzer (Mitglieder der Fraktion, GL, Fachausschüsse, Penholder) und legen Sie neue an.</p>
      </div>
      
      <div v-if="store.user?.role === 'ADMIN'" class="flex gap-md">
        <button 
          @click="showUserManagement = !showUserManagement; showCreateForm = false;" 
          class="btn btn-secondary"
        >
          <span>{{ showUserManagement ? 'Zu Vernehmlassungen' : 'Benutzer verwalten' }}</span>
        </button>
        <button 
          v-if="!showUserManagement"
          @click="showCreateForm = !showCreateForm" 
          class="btn btn-primary"
        >
          <Plus class="btn-icon" />
          <span>Vernehmlassung erfassen</span>
        </button>
      </div>
    </section>

    <!-- Create Vernehmlassung Form Modal/Panel -->
    <transition name="slide">
      <section v-if="showCreateForm && store.user?.role === 'ADMIN'" class="create-section card">
        <div class="form-header flex align-center gap-md">
          <FolderPlus class="header-icon" />
          <h2>Neue Vernehmlassung erfassen</h2>
        </div>

        <div class="rtf-upload-container card flex flex-col gap-md" style="background: var(--bg-card); margin-bottom: 24px; border: 2px dashed var(--border); padding: 24px;">
          <h3 style="margin-top: 0;">Aus Fragebogen (.rtf) erstellen (Empfohlen)</h3>
          <p class="text-sm text-secondary" style="margin-bottom: 12px;">
            Laden Sie den Fragebogen vom Kanton im RTF-Format hoch. Das System liest alle Fragen und Metadaten (Titel, Fristen, Departement) automatisch aus. Danach können Sie die Zuweisungen vornehmen.
          </p>
          <div class="flex gap-md align-center">
            <input type="file" ref="rtfInput" accept=".rtf" @change="handleRtfCreate" style="display: none;" />
            <button type="button" @click="rtfInput?.click()" class="btn btn-secondary" :disabled="isSubmitting">
              <span>RTF-Datei hochladen...</span>
            </button>
            <span v-if="isSubmitting" class="text-sm text-muted">Verarbeite RTF-Datei...</span>
          </div>
        </div>

        <div class="text-center text-muted text-sm flex align-center justify-center gap-md" style="margin-bottom: 24px;">
          <hr style="flex-grow: 1; border: 0; border-top: 1px solid var(--border);" />
          <span>ODER MANUELL ERSTELLEN</span>
          <hr style="flex-grow: 1; border: 0; border-top: 1px solid var(--border);" />
        </div>
        
        <form @submit.prevent="handleCreate" class="create-form">
          <div class="form-grid">
            <div class="input-group span-2">
              <label for="title">Titel der Vernehmlassung*</label>
              <input type="text" id="title" v-model="newTitle" required placeholder="z.B. Teilrevision Steuergesetz..." />
            </div>

            <div class="input-group">
              <label for="department">Departement</label>
              <input type="text" id="department" v-model="newDepartment" placeholder="z.B. Departement Finanzen und Ressourcen" />
            </div>

            <div class="input-group">
              <label for="penholder">Penholder zuweisen</label>
              <select id="penholder" v-model="selectedPenholderId">
                <option value="">-- Kein Penholder zugewiesen --</option>
                <option v-for="p in penholders" :key="p.id" :value="p.id">
                  {{ p.first_name }} {{ p.last_name }} ({{ p.role }})
                </option>
              </select>
            </div>

            <div class="input-group">
              <label for="start_date">Start-Datum (Konsultation)</label>
              <input type="date" id="start_date" v-model="newStartDate" />
            </div>

            <div class="input-group">
              <label for="end_date">End-Datum (Konsultation)</label>
              <input type="date" id="end_date" v-model="newEndDate" />
            </div>

            <div class="input-group span-2">
              <label>Freigabe für Gruppen</label>
              <div class="checkbox-group card">
                <label class="checkbox-label">
                  <input type="checkbox" value="GL" v-model="selectedGroups" />
                  <span>Geschäftsleitung (GL)</span>
                </label>
                <label class="checkbox-label">
                  <input type="checkbox" value="FRAKTION" v-model="selectedGroups" />
                  <span>Fraktion</span>
                </label>
                <label class="checkbox-label">
                  <input type="checkbox" value="FA" v-model="selectedGroups" />
                  <span>Fachausschuss (FA)</span>
                </label>
                <label class="checkbox-label">
                  <input type="checkbox" value="BASE" v-model="selectedGroups" />
                  <span>Ausgeloste Basis</span>
                </label>
              </div>
            </div>
          </div>

          <div class="form-actions flex justify-between align-center">
            <button type="button" @click="showCreateForm = false" class="btn btn-secondary">
              Abbrechen
            </button>
            <button type="submit" class="btn btn-primary" :disabled="isSubmitting">
              <span v-if="isSubmitting">Erstelle...</span>
              <span v-else>Vernehmlassung erstellen</span>
            </button>
          </div>
        </form>
      </section>
    </transition>

    <!-- Main List View -->
    <div v-if="!showUserManagement" class="list-section">
      <div v-if="isLoading" class="loading-state text-center">
        <Loader2 class="spinner-icon" />
        <p>Lade Vernehmlassungen...</p>
      </div>

      <div v-else-if="list.length === 0" class="empty-state card text-center flex flex-col align-center gap-md">
        <Info class="empty-icon" />
        <h2>Keine Vernehmlassungen</h2>
        <p>Es sind aktuell keine Vernehmlassungen für Ihre Gruppe freigegeben.</p>
      </div>

      <div v-else class="vernehmlassungen-grid">
        <div 
          v-for="v in list" 
          :key="v.id" 
          class="vernehmlassung-card card card-hover flex flex-col justify-between"
        >
          <div>
            <div class="card-header flex justify-between align-center">
              <span class="dept-text">{{ v.department || 'Aargauer Kantonale Vernehmlassung' }}</span>
              <span class="badge" :class="getStatusClass(v.status)">
                {{ getStatusLabel(v.status) }}
              </span>
            </div>
            
            <h3 class="card-title">{{ v.title }}</h3>
            
            <div class="card-meta">
              <div class="meta-item flex align-center gap-md">
                <User class="meta-icon" />
                <span>Penholder: <strong>{{ v.penholder_name }}</strong></span>
              </div>
              
              <div class="meta-item flex align-center gap-md" v-if="v.start_date && v.end_date">
                <Calendar class="meta-icon" />
                <span>Frist: {{ v.start_date }} bis {{ v.end_date }}</span>
              </div>
            </div>
          </div>

          <div class="card-footer">
            <router-link :to="`/vernehmlassung/${v.id}`" class="btn btn-primary w-full">
              <FileText class="btn-icon" />
              <span>Details & Teilnahme</span>
            </router-link>
          </div>
        </div>
      </div>
    </div>

    <!-- User Management Section -->
    <div v-if="showUserManagement && store.user?.role === 'ADMIN'" class="user-management-section flex flex-col gap-lg text-left" style="margin-top: 16px;">
      <!-- Create User Card -->
      <section class="card">
        <h3 style="margin-bottom: 16px;">Neuen permanenten Benutzer anlegen</h3>
        <form @submit.prevent="handleCreateUser" class="create-form">
          <div class="form-grid">
            <div class="input-group">
              <label for="usr_email">E-Mail-Adresse*</label>
              <input type="email" id="usr_email" v-model="newUsrEmail" required placeholder="name@domain.ch" style="width: 100%;" />
            </div>

            <div class="input-group">
              <label for="usr_role">Rolle*</label>
              <select id="usr_role" v-model="newUsrRole" required style="width: 100%;">
                <option value="FRAKTION">Fraktionsmitglied</option>
                <option value="GL">Geschäftsleitung (GL)</option>
                <option value="FA">Fachausschuss-Mitglied (FA)</option>
                <option value="ADMIN">Administrator</option>
              </select>
            </div>

            <div class="input-group">
              <label for="usr_firstname">Vorname</label>
              <input type="text" id="usr_firstname" v-model="newUsrFirstName" placeholder="z.B. Hans" style="width: 100%;" />
            </div>

            <div class="input-group">
              <label for="usr_lastname">Nachname</label>
              <input type="text" id="usr_lastname" v-model="newUsrLastName" placeholder="z.B. Muster" style="width: 100%;" />
            </div>
          </div>

          <div class="form-actions flex justify-end" style="border-top: 1px solid var(--border); padding-top: 20px; margin-top: 20px; display: flex; justify-content: flex-end;">
            <button type="submit" class="btn btn-primary" :disabled="isCreatingUser">
              <span v-if="isCreatingUser">Erstelle...</span>
              <span v-else>Benutzer anlegen</span>
            </button>
          </div>
        </form>
      </section>

      <!-- Users List Card -->
      <section class="card">
        <h3>Registrierte permanente Benutzer</h3>
        <div class="table-container" style="overflow-x: auto; margin-top: 16px;">
          <table style="width: 100%; border-collapse: collapse; text-align: left;">
            <thead>
              <tr style="border-bottom: 2px solid var(--border);">
                <th style="padding: 12px 8px; font-weight: 600;">Name</th>
                <th style="padding: 12px 8px; font-weight: 600;">E-Mail</th>
                <th style="padding: 12px 8px; font-weight: 600;">Rolle</th>
                <th style="padding: 12px 8px; font-weight: 600;">Status</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in penholders" :key="p.id" style="border-bottom: 1px solid var(--border);">
                <td style="padding: 12px 8px; font-weight: 500;">{{ p.first_name }} {{ p.last_name || '--' }}</td>
                <td style="padding: 12px 8px; color: var(--text-secondary);">{{ p.email || '--' }}</td>
                <td style="padding: 12px 8px;">
                  <span class="role-badge" style="font-size: 0.75rem; padding: 2px 6px; background: var(--border); border-radius: 4px; color: var(--text-secondary); text-transform: uppercase; font-weight: 700;">{{ p.role }}</span>
                </td>
                <td style="padding: 12px 8px;">
                  <span class="badge badge-completed" style="font-size: 0.75rem; padding: 2px 8px;">Aktiv</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.dashboard-container {
  padding-top: 40px;
  padding-bottom: 60px;
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.welcome-section h1 {
  font-size: 2rem;
  margin-bottom: 8px;
}

.welcome-section p {
  font-size: 1rem;
}

.btn-icon {
  width: 18px;
  height: 18px;
}

/* Form Styles */
.create-section {
  display: flex;
  flex-direction: column;
  gap: 24px;
  border-radius: var(--radius-md);
  background: var(--bg-card-hover);
}

.form-header {
  color: var(--text-primary);
}

.header-icon {
  width: 24px;
  height: 24px;
  color: var(--primary);
}

.create-form {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.span-2 {
  grid-column: span 2;
}

.input-group {
  text-align: left;
}

.checkbox-group {
  display: flex;
  gap: 24px;
  flex-wrap: wrap;
  padding: 16px;
  box-shadow: none;
  background: var(--bg-input);
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  margin-bottom: 0;
  text-transform: none;
  font-size: 0.95rem;
  font-weight: 500;
  color: var(--text-primary);
}

.checkbox-label input {
  width: auto;
  cursor: pointer;
}

.form-actions {
  border-top: 1px solid var(--border);
  padding-top: 20px;
}

/* List Card Grid */
.vernehmlassungen-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 24px;
}

.vernehmlassung-card {
  height: 320px;
  padding: 28px;
}

.card-header {
  font-size: 0.85rem;
  margin-bottom: 12px;
}

.dept-text {
  color: var(--text-muted);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 200px;
}

.card-title {
  font-size: 1.25rem;
  line-height: 1.4;
  margin-bottom: 20px;
  font-family: var(--font-title);
  font-weight: 700;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
  height: 52px;
}

.card-meta {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 24px;
}

.meta-item {
  font-size: 0.9rem;
  color: var(--text-secondary);
}

.meta-icon {
  width: 16px;
  height: 16px;
  color: var(--text-muted);
}

.card-footer {
  margin-top: auto;
}

/* Spinner & Empty state */
.spinner-icon {
  width: 40px;
  height: 40px;
  color: var(--primary);
  animation: spin 1.5s infinite linear;
  margin: 20px auto;
}

.empty-state {
  padding: 60px 40px;
}

.empty-icon {
  width: 48px;
  height: 48px;
  color: var(--text-muted);
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Fade Transition */
.slide-enter-active, .slide-leave-active {
  transition: opacity 0.15s ease;
}
.slide-enter-from, .slide-leave-to {
  opacity: 0;
}
</style>
