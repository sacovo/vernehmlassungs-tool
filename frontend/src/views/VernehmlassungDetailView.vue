<script setup lang="ts">
import { onMounted, ref, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { store } from '../store'
import { marked } from 'marked'
import { 
  ArrowLeft, Calendar, User, FileText, Upload, Flame, 
  HelpCircle, Send, CheckCircle2, ChevronDown, ChevronUp, Loader2
} from '@lucide/vue'

interface Question {
  id: number
  header: string
  question_text: string
  context: string
  is_hot: boolean
  options: string[]
  order: number
  user_vote: string | null
  vote_stats: Record<string, number>
  vote_breakdown: Record<string, Record<string, number>>
  final_answer: string
  final_comment: string
}

interface DetailData {
  id: number
  title: string
  department: string
  start_date: string | null
  end_date: string | null
  status: string
  report_summary: string
  penholder_name: string | null
  penholder_id: number | null
  is_penholder: boolean
  final_response: string
  final_response_thanks: string
  groups: string[]
  questions: Question[]
}

interface Comment {
  id: number
  user_name: string
  user_role: string
  text: string
  created_at: string
}

interface AskedQuestion {
  id: number
  user_name: string
  text: string
  answer: string
  created_at: string
  answered_at: string | null
}

interface Penholder {
  id: number
  first_name: string
  last_name: string
  role: string
}

const route = useRoute()
const router = useRouter()
const id = ref(Number(route.params.id))

const data = ref<DetailData | null>(null)
const isLoading = ref(true)
const activeTab = ref<Record<number, 'vote' | 'comments' | 'qa'>>({})
const openQuestions = ref<Record<number, boolean>>({})

// Comments and Q&A states
const comments = ref<Record<number, Comment[]>>({})
const askedQuestions = ref<Record<number, AskedQuestion[]>>({})
const newCommentText = ref<Record<number, string>>({})
const newAskText = ref<Record<number, string>>({})
const answerText = ref<Record<number, string>>({})

// Admin/Penholder edit states
const isEditingReport = ref(false)
const editedReport = ref('')
const isReportExpanded = ref(false)
const editorRef = ref<HTMLDivElement | null>(null)

const startEditingReport = () => {
  if (data.value) {
    editedReport.value = data.value.report_summary || ''
  }
  isEditingReport.value = true
  isReportExpanded.value = true
  nextTick(() => {
    if (editorRef.value) {
      editorRef.value.innerHTML = editedReport.value
    }
  })
}

const onEditorInput = (e: Event) => {
  const target = e.target as HTMLDivElement
  editedReport.value = target.innerHTML
}

const execCmd = (command: string, value: string = '') => {
  document.execCommand(command, false, value)
  if (editorRef.value) {
    editedReport.value = editorRef.value.innerHTML
  }
}

const createLink = () => {
  const url = prompt('URL eingeben:')
  if (url) {
    let formattedUrl = url
    if (!/^https?:\/\//i.test(url)) {
      formattedUrl = 'http://' + url
    }
    execCmd('createLink', formattedUrl)
  }
}
const isFinalizing = ref(false)
const finalResponseThanksText = ref('')
const finalAnswers = ref<Record<number, string>>({})
const finalComments = ref<Record<number, string>>({})

// Meta editing states
const isEditingMeta = ref(false)
const editTitle = ref('')
const editDepartment = ref('')
const editStartDate = ref('')
const editEndDate = ref('')
const editPenholderId = ref<number | ''>('')
const editGroups = ref<string[]>([])
const penholders = ref<Penholder[]>([])
const isSavingMeta = ref(false)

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

// File uploads
const rtfFile = ref<File | null>(null)
const csvFile = ref<File | null>(null)
const isUploadingRtf = ref(false)
const isUploadingCsv = ref(false)

const fetchData = async () => {
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}`)
    if (response.ok) {
      data.value = await response.json()
      if (data.value) {
        editedReport.value = data.value.report_summary
        finalResponseThanksText.value = data.value.final_response_thanks
        
        // Populate edit meta fields
        editTitle.value = data.value.title
        editDepartment.value = data.value.department || ''
        editStartDate.value = data.value.start_date || ''
        editEndDate.value = data.value.end_date || ''
        editPenholderId.value = data.value.penholder_id || ''
        editGroups.value = data.value.groups || []
        
        // Initialize active tabs and accordions
        data.value.questions.forEach(q => {
          if (!activeTab.value[q.id]) {
            activeTab.value[q.id] = 'vote'
          }
          if (finalAnswers.value[q.id] === undefined) {
            finalAnswers.value[q.id] = q.final_answer || ''
          }
          if (finalComments.value[q.id] === undefined) {
            finalComments.value[q.id] = q.final_comment || ''
          }
          
          // Automatically open hot questions on page load
          if (q.is_hot && openQuestions.value[q.id] === undefined) {
            openQuestions.value[q.id] = true
            fetchComments(q.id)
            fetchAskedQuestions(q.id)
          }
        })
      }
    } else {
      router.push('/dashboard')
    }
  } catch (e) {
    console.error("Failed to fetch details:", e)
  } finally {
    isLoading.value = false
  }
}

const handleSaveMeta = async () => {
  if (!editTitle.value) return
  isSavingMeta.value = true
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        title: editTitle.value,
        department: editDepartment.value,
        start_date: editStartDate.value || null,
        end_date: editEndDate.value || null,
        penholder_id: editPenholderId.value || null,
        groups: editGroups.value
      })
    })
    if (response.ok) {
      isEditingMeta.value = false
      await fetchData()
    } else {
      const err = await response.json()
      alert(err.message || 'Speichern fehlgeschlagen.')
    }
  } catch (e) {
    alert('Netzwerkfehler beim Speichern der Metadaten.')
  } finally {
    isSavingMeta.value = false
  }
}

// Toggle accordion
const toggleAccordion = (qId: number) => {
  openQuestions.value[qId] = !openQuestions.value[qId]
  if (openQuestions.value[qId]) {
    fetchComments(qId)
    fetchAskedQuestions(qId)
  }
}

// Comments
const fetchComments = async (qId: number) => {
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/comments`)
    if (response.ok) {
      comments.value[qId] = await response.json()
    }
  } catch (e) {
    console.error("Failed to fetch comments:", e)
  }
}

const submitComment = async (qId: number) => {
  const text = newCommentText.value[qId]?.trim()
  if (!text) return
  
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/comment`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    })
    if (response.ok) {
      newCommentText.value[qId] = ''
      await fetchComments(qId)
    }
  } catch (e) {
    alert('Kommentar konnte nicht gesendet werden.')
  }
}

// Q&A
const fetchAskedQuestions = async (qId: number) => {
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/asked`)
    if (response.ok) {
      askedQuestions.value[qId] = await response.json()
    }
  } catch (e) {
    console.error("Failed to fetch asked questions:", e)
  }
}

const submitQuestion = async (qId: number) => {
  const text = newAskText.value[qId]?.trim()
  if (!text) return
  
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    })
    if (response.ok) {
      newAskText.value[qId] = ''
      await fetchAskedQuestions(qId)
      alert('Ihre Frage wurde übermittelt und wird vom Penholder beantwortet.')
    }
  } catch (e) {
    alert('Frage konnte nicht gesendet werden.')
  }
}

const submitAnswer = async (qId: number, askId: number) => {
  const ans = answerText.value[askId]?.trim()
  if (!ans) return
  
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/ask/${askId}/answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answer: ans })
    })
    if (response.ok) {
      answerText.value[askId] = ''
      await fetchAskedQuestions(qId)
    }
  } catch (e) {
    alert('Antwort konnte nicht gespeichert werden.')
  }
}

// Vote
const castVote = async (qId: number, option: string) => {
  if (data.value?.status !== 'ONGOING') return
  
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/vote`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ selection: option })
    })
    if (response.ok) {
      await fetchData() // refresh stats
    } else {
      const err = await response.json()
      alert(err.message)
    }
  } catch (e) {
    alert('Abstimmung fehlgeschlagen.')
  }
}

// Penholder / Admin Actions
const saveReport = async () => {
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}/report`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report_summary: editedReport.value })
    })
    if (response.ok) {
      isEditingReport.value = false
      await fetchData()
    }
  } catch (e) {
    alert('Bericht konnte nicht gespeichert werden.')
  }
}

const renderMarkdown = (text: string) => {
  try {
    return marked.parse(text) as string
  } catch (e) {
    console.error("Failed to parse markdown:", e)
    return text
  }
}

const toggleHotQuestion = async (qId: number) => {
  try {
    const response = await fetch(`/api/vernehmlassungen/questions/${qId}/toggle-hot`, {
      method: 'PUT'
    })
    if (response.ok) {
      await fetchData()
    }
  } catch (e) {
    alert('Markierung fehlgeschlagen.')
  }
}

const startConsultation = async () => {
  if (!confirm('Möchten Sie die Konsultation jetzt starten? Alle freigegebenen Gruppen und Basis-Mitglieder erhalten ab jetzt Zugriff.')) return
  
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}/start`, {
      method: 'POST'
    })
    if (response.ok) {
      await fetchData()
    } else {
      const err = await response.json()
      alert(err.message)
    }
  } catch (e) {
    alert('Konsultation konnte nicht gestartet werden.')
  }
}

const finalizeConsultation = async () => {
  if (!data.value) return
  for (const q of data.value.questions) {
    if (!finalAnswers.value[q.id]) {
      alert(`Bitte wählen Sie eine beschlossene Antwort für ${q.header}.`)
      return
    }
  }
  
  try {
    const payloadQuestions = data.value.questions.map(q => ({
      question_id: q.id,
      final_answer: finalAnswers.value[q.id],
      final_comment: finalComments.value[q.id] || ''
    }))
    
    const response = await fetch(`/api/vernehmlassungen/${id.value}/finalize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        questions: payloadQuestions,
        final_response_thanks: finalResponseThanksText.value
      })
    })
    if (response.ok) {
      isFinalizing.value = false
      await fetchData()
    } else {
      const err = await response.json()
      alert(err.message || 'Abschluss fehlgeschlagen.')
    }
  } catch (e) {
    alert('Abschluss fehlgeschlagen.')
  }
}

// File handling
const onRtfSelected = (e: Event) => {
  const target = e.target as HTMLInputElement
  if (target.files?.length) rtfFile.value = target.files[0]
}

const onCsvSelected = (e: Event) => {
  const target = e.target as HTMLInputElement
  if (target.files?.length) csvFile.value = target.files[0]
}

const uploadRtf = async () => {
  if (!rtfFile.value) return
  isUploadingRtf.value = true
  const formData = new FormData()
  formData.append('file', rtfFile.value)
  
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}/upload-rtf`, {
      method: 'POST',
      body: formData
    })
    const res = await response.json()
    alert(res.message)
    if (response.ok) {
      rtfFile.value = null
      await fetchData()
    }
  } catch (e) {
    alert('RTF-Upload fehlgeschlagen.')
  } finally {
    isUploadingRtf.value = false
  }
}

const uploadCsv = async () => {
  if (!csvFile.value) return
  isUploadingCsv.value = true
  const formData = new FormData()
  formData.append('file', csvFile.value)
  
  try {
    const response = await fetch(`/api/vernehmlassungen/${id.value}/upload-csv`, {
      method: 'POST',
      body: formData
    })
    const res = await response.json()
    alert(res.message)
    if (response.ok) {
      csvFile.value = null
    }
  } catch (e) {
    alert('CSV-Upload fehlgeschlagen.')
  } finally {
    isUploadingCsv.value = false
  }
}

const downloadCsvTemplate = () => {
  const csvContent = "data:text/csv;charset=utf-8,email,first_name,last_name\nhans.muster@example.ch,Hans,Muster\nanna.meier@example.ch,Anna,Meier\npeter.keller@example.ch,Peter,Keller\n";
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", "drawn_base_members_template.csv");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

// Stats helper
const getVotePercentage = (count: number, total: number) => {
  if (total === 0) return 0
  return Math.round((count / total) * 100)
}

const getTotalVotes = (stats: Record<string, number>) => {
  return Object.values(stats).reduce((a, b) => a + b, 0)
}

const hasBreakdownVotes = (rolesObj: Record<string, number>) => {
  if (!rolesObj) return false
  return Object.values(rolesObj).some(val => val > 0)
}

onMounted(() => {
  fetchData()
  fetchPenholders()
})
</script>

<template>
  <div class="detail-container container" v-if="data">
    <!-- Back Navigation and Header -->
    <nav class="back-nav">
      <router-link to="/dashboard" class="btn btn-secondary flex align-center gap-md btn-sm">
        <ArrowLeft class="back-icon" />
        <span>Zurück zur Übersicht</span>
      </router-link>
    </nav>

    <header class="detail-header flex justify-between align-center">
      <div class="header-main">
        <span class="dept-label">{{ data.department || 'Kanton Aargau' }}</span>
        <h1>{{ data.title }}</h1>
        
        <div class="header-meta flex gap-lg">
          <div class="meta-info flex align-center gap-md" v-if="data.start_date && data.end_date">
            <Calendar class="meta-icon" />
            <span>Frist: <strong>{{ data.start_date }}</strong> bis <strong>{{ data.end_date }}</strong></span>
          </div>
          <div class="meta-info flex align-center gap-md" v-if="data.penholder_name">
            <User class="meta-icon" />
            <span>Penholder: <strong>{{ data.penholder_name }}</strong></span>
          </div>
        </div>
      </div>

      <div class="header-status flex flex-col align-center gap-sm">
        <span class="badge" :class="data.status === 'ONGOING' ? 'badge-ongoing' : data.status === 'COMPLETED' ? 'badge-completed' : 'badge-prep'">
          {{ data.status === 'ONGOING' ? 'Laufend' : data.status === 'COMPLETED' ? 'Abgeschlossen' : 'In Vorbereitung' }}
        </span>
        <button 
          v-if="data.is_penholder"
          @click="isEditingMeta = true"
          class="btn btn-secondary btn-sm"
          style="margin-top: 8px;"
        >
          Metadaten bearbeiten
        </button>
      </div>
    </header>

    <!-- Content Grid -->
    <div class="content-grid">
      <!-- Left Column: Report & Admin actions -->
      <aside class="left-column flex flex-col gap-lg">
        <!-- Penholder report is now at the top of the main area -->

        <!-- Finalized results if Completed -->
        <section v-if="data.status === 'COMPLETED'" class="card final-card pulse-completed text-left">
          <h2 class="flex align-center gap-md" style="font-size: 1.25rem;">
            <CheckCircle2 class="section-icon success-icon" />
            <span>Vernehmlassung Abgeschlossen</span>
          </h2>
          <div class="final-content flex flex-col gap-md">
            <p style="font-size: 0.95rem; line-height: 1.5;">
              Die Konsultation wurde erfolgreich abgeschlossen. Die beschlossenen Antworten und Begründungen der Fraktion finden Sie direkt bei den jeweiligen Fragen.
            </p>
            <div v-if="data.final_response_thanks" class="thanks-box card" style="background: var(--bg-input); padding: 14px; box-shadow: none; border-color: var(--border);">
              <p><em>{{ data.final_response_thanks }}</em></p>
            </div>
          </div>
        </section>

        <!-- Penholder / Admin controls panel -->
        <section v-if="data.is_penholder" class="card admin-card flex flex-col gap-md">
          <h2>Administration</h2>
          
          <!-- Launch Consultation -->
          <div v-if="data.status === 'IN_PREPARATION'" class="admin-action">
            <button @click="startConsultation" class="btn btn-primary w-full">
              Konsultation starten (freigeben)
            </button>
          </div>

          <!-- Close and Finalize -->
          <div v-if="data.status === 'ONGOING' && !isFinalizing" class="admin-action">
            <button @click="isFinalizing = true" class="btn btn-primary w-full">
              Konsultation abschliessen
            </button>
          </div>

          <div v-if="isFinalizing" class="finalize-form flex flex-col gap-md card">
            <h3>Konsultationsbeschluss erfassen</h3>
            
            <div v-for="q in data.questions" :key="'finalize-' + q.id" class="finalize-question-item card" style="padding: 16px; background: var(--bg-input); box-shadow: none; border: 1px solid var(--border);">
              <h4 style="margin-bottom: 8px; color: var(--primary);">{{ q.header }}: {{ q.question_text }}</h4>
              
              <div class="input-group" style="margin-bottom: 12px;">
                <label :for="'final_ans_' + q.id" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary);">Beschlossene Antwort*</label>
                <select :id="'final_ans_' + q.id" v-model="finalAnswers[q.id]" required style="width: 100%;">
                  <option value="" disabled>-- Bitte Antwort wählen --</option>
                  <option v-for="opt in q.options" :key="opt" :value="opt">{{ opt }}</option>
                </select>
              </div>
              
              <div class="input-group">
                <label :for="'final_comm_' + q.id" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary);">Kommentar/Begründung</label>
                <textarea :id="'final_comm_' + q.id" v-model="finalComments[q.id]" rows="3" placeholder="Begründung der Fraktion..."></textarea>
              </div>
            </div>

            <div class="input-group">
              <label for="final_thanks">Danksagung an Beteiligte (Optional)</label>
              <textarea id="final_thanks" v-model="finalResponseThanksText" rows="3" placeholder="Vielen Dank für Ihre Teilnahme..."></textarea>
            </div>
            <div class="flex gap-md justify-between">
              <button @click="isFinalizing = false" class="btn btn-secondary btn-sm">Abbrechen</button>
              <button @click="finalizeConsultation" class="btn btn-primary btn-sm">Abschliessen & Veröffentlichen</button>
            </div>
          </div>

          <!-- Upload elements (In Preparation status) -->
          <div v-if="data.status === 'IN_PREPARATION'" class="upload-sections flex flex-col gap-md">
            <div v-if="data.questions.length === 0" class="upload-box card">
              <h4>Fragebogen importieren (RTF)</h4>
              <div class="flex gap-md align-center">
                <input type="file" accept=".rtf" @change="onRtfSelected" />
                <button 
                  @click="uploadRtf" 
                  class="btn btn-primary btn-sm btn-icon" 
                  :disabled="!rtfFile || isUploadingRtf"
                >
                  <Upload class="btn-icon" />
                  <span>{{ isUploadingRtf ? 'Lade...' : 'Upload' }}</span>
                </button>
              </div>
            </div>

            <div v-if="store.user?.role === 'ADMIN'" class="upload-box card">
              <div class="flex justify-between align-center" style="margin-bottom: 8px; flex-wrap: wrap; gap: 8px;">
                <h4 style="margin: 0;">Drawn Base Members importieren (CSV)</h4>
                <button @click="downloadCsvTemplate" class="btn btn-secondary btn-sm" style="font-size: 0.75rem; padding: 4px 8px; height: auto;">
                  Template herunterladen
                </button>
              </div>
              <div class="flex gap-md align-center">
                <input type="file" accept=".csv" @change="onCsvSelected" />
                <button 
                  @click="uploadCsv" 
                  class="btn btn-primary btn-sm btn-icon" 
                  :disabled="!csvFile || isUploadingCsv"
                >
                  <Upload class="btn-icon" />
                  <span>{{ isUploadingCsv ? 'Lade...' : 'Upload' }}</span>
                </button>
              </div>
            </div>
          </div>
        </section>
      </aside>

      <!-- Right Column: Interactive Question List Accordions -->
      <main class="right-column flex flex-col gap-md">
        <!-- Collapsible Penholder Report -->
        <section class="card report-card flex flex-col gap-md" style="margin-bottom: 24px; text-align: left;">
          <div class="flex justify-between align-center" style="cursor: pointer;" @click="isReportExpanded = !isReportExpanded">
            <h3 class="flex align-center gap-md" style="margin: 0; display: flex; align-items: center; font-size: 1.25rem;">
              <FileText class="section-icon" style="width: 20px; height: 20px; color: var(--primary); margin-right: 8px;" />
              <span>Bericht des Penholders</span>
            </h3>
            
            <div class="flex align-center gap-md" @click.stop>
              <button 
                v-if="data.is_penholder && !isEditingReport"
                @click="startEditingReport" 
                class="btn btn-secondary btn-sm"
                style="padding: 4px 10px; font-size: 0.8rem;"
              >
                Bearbeiten
              </button>
              <span class="toggle-icon" style="cursor: pointer;" @click="isReportExpanded = !isReportExpanded">
                <ChevronUp v-if="isReportExpanded" />
                <ChevronDown v-else />
              </span>
            </div>
          </div>

          <div v-if="isReportExpanded" class="report-expanded-content" style="border-top: 1px solid var(--border); padding-top: 16px;">
            <div v-if="!isEditingReport" class="report-content markdown-body">
              <div v-if="data.report_summary" v-html="renderMarkdown(data.report_summary)" class="rendered-markdown"></div>
              <p v-else class="summary-empty" style="font-style: italic; color: var(--text-muted);">Noch kein Bericht vom Penholder erfasst.</p>
            </div>
            
            <div v-else class="report-edit flex flex-col gap-md">
              <div class="wysiwyg-editor">
                <div class="wysiwyg-toolbar">
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="execCmd('bold')" title="Fett" style="font-weight: bold;">B</button>
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="execCmd('italic')" title="Kursiv" style="font-style: italic;">I</button>
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="execCmd('formatBlock', '<h3>')" title="Überschrift H3" style="font-weight: bold;">H3</button>
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="execCmd('formatBlock', '<p>')" title="Normaler Text">P</button>
                  <span class="wysiwyg-divider"></span>
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="createLink" title="Link einfügen" style="text-decoration: underline;">Link</button>
                  <button type="button" class="wysiwyg-btn" @mousedown.prevent="execCmd('unlink')" title="Link entfernen">Unlink</button>
                </div>
                <div
                  ref="editorRef"
                  class="wysiwyg-content"
                  contenteditable="true"
                  @input="onEditorInput"
                  placeholder="Schreiben Sie hier den Bericht..."
                ></div>
              </div>
              <div class="flex gap-md justify-between" style="margin-top: 12px; display: flex; justify-content: space-between;">
                <button @click="isEditingReport = false" class="btn btn-secondary btn-sm">Abbrechen</button>
                <button @click="saveReport" class="btn btn-primary btn-sm">Speichern</button>
              </div>
            </div>
          </div>
        </section>

        <h2>Fragen der Vernehmlassung</h2>
        
        <div v-if="data.questions.length === 0" class="empty-questions card text-center">
          <p>Es wurden noch keine Fragen erfasst. Bitte laden Sie einen Fragebogen (RTF) hoch.</p>
        </div>

        <div v-else class="questions-list flex flex-col gap-md">
          <div 
            v-for="q in data.questions" 
            :key="q.id" 
            class="question-accordion card"
            :class="{ 'pulse-hot': q.is_hot }"
          >
            <!-- Accordion Header -->
            <div class="accordion-trigger flex justify-between align-center" @click="toggleAccordion(q.id)">
              <div class="flex align-center gap-md flex-wrap">
                <span class="q-header">{{ q.header }}</span>
                <span v-if="q.is_hot" class="hot-badge badge flex align-center gap-sm">
                  <Flame class="hot-icon" />
                  <span>Heisse Frage</span>
                </span>
                <span v-if="data.status === 'COMPLETED' && q.final_answer" class="badge" style="background: hsla(142, 60%, 45%, 0.1); color: var(--color-agree-e); border: 1px solid hsla(142, 60%, 45%, 0.2); font-size: 0.8rem; font-weight: 600;">
                  Entscheid: {{ q.final_answer }}
                </span>
              </div>
              
              <div class="flex align-center gap-md" @click.stop>
                <button 
                  v-if="data.is_penholder" 
                  @click="toggleHotQuestion(q.id)" 
                  class="btn btn-secondary btn-sm hot-toggle-btn"
                  :title="q.is_hot ? 'Markierung als heisse Frage entfernen' : 'Als heisse Frage markieren'"
                >
                  <Flame class="btn-icon" :class="{ 'hot-active': q.is_hot }" />
                </button>
                <span class="toggle-icon">
                  <ChevronUp v-if="openQuestions[q.id]" />
                  <ChevronDown v-else />
                </span>
              </div>
            </div>

            <!-- Accordion Header Text (Brief view when collapsed) -->
            <div v-if="!openQuestions[q.id]" class="collapsed-preview" @click="toggleAccordion(q.id)">
              <p class="question-text">{{ q.question_text }}</p>
            </div>

            <!-- Accordion Content (Expanded) -->
            <transition name="expand">
              <div v-if="openQuestions[q.id]" class="accordion-content flex flex-col gap-lg">
                <!-- Question Context -->
                <div class="question-details">
                  <h3 class="expanded-question-text">{{ q.question_text }}</h3>
                  <p v-if="q.context" class="context-text">{{ q.context }}</p>
                </div>

                <!-- Official Result for this question (if Completed) -->
                <div v-if="data.status === 'COMPLETED' && q.final_answer" class="official-result-box card" style="background: hsla(142, 60%, 45%, 0.05); border-color: hsla(142, 60%, 45%, 0.2); padding: 16px; margin-top: 12px; border-left: 4px solid var(--color-agree-e); box-shadow: none;">
                  <div class="flex align-center gap-md" style="margin-bottom: 8px;">
                    <CheckCircle2 class="success-icon" style="width: 18px; height: 18px;" />
                    <h4 style="margin: 0; color: var(--color-agree-e); font-size: 0.95rem;">Beschlossene Antwort der Fraktion:</h4>
                  </div>
                  <p style="font-weight: 700; font-size: 1.1rem; margin-bottom: 8px; color: var(--text-primary);">{{ q.final_answer }}</p>
                  <div v-if="q.final_comment" class="official-comment" style="font-size: 0.9rem; color: var(--text-secondary); border-top: 1px solid var(--border); padding-top: 8px;">
                    <strong>Offizieller Kommentar:</strong>
                    <p style="margin-top: 4px; white-space: pre-line;">{{ q.final_comment }}</p>
                  </div>
                </div>

                <!-- Interaction Tabs -->
                <div class="tabs-wrapper">
                  <div class="tabs flex gap-md">
                    <button 
                      @click="activeTab[q.id] = 'vote'" 
                      class="tab-btn" 
                      :class="{ 'active': activeTab[q.id] === 'vote' }"
                    >
                      Stimme &amp; Ergebnisse
                    </button>
                    <button 
                      @click="activeTab[q.id] = 'comments'; fetchComments(q.id)" 
                      class="tab-btn" 
                      :class="{ 'active': activeTab[q.id] === 'comments' }"
                    >
                      Diskussion / Kommentare ({{ comments[q.id]?.length || 0 }})
                    </button>
                    <button 
                      @click="activeTab[q.id] = 'qa'; fetchAskedQuestions(q.id)" 
                      class="tab-btn" 
                      :class="{ 'active': activeTab[q.id] === 'qa' }"
                    >
                      Fragen an Penholder ({{ askedQuestions[q.id]?.length || 0 }})
                    </button>
                  </div>
                </div>

                <!-- TAB CONTENT 1: Voting and Live Statistics -->
                <div v-if="activeTab[q.id] === 'vote'" class="tab-pane vote-pane flex flex-col gap-lg">
                  <!-- Vote casting area -->
                  <div v-if="data.status === 'ONGOING' || (data.status === 'IN_PREPARATION' && data.is_penholder)" class="voting-box flex flex-col gap-md">
                    <h4>Ihre Stimme abgeben:</h4>
                    <div class="voting-options">
                      <button 
                        v-for="opt in q.options" 
                        :key="opt"
                        @click="castVote(q.id, opt)"
                        class="btn option-btn"
                        :class="q.user_vote === opt ? 'btn-primary' : 'btn-secondary'"
                      >
                        {{ opt }}
                      </button>
                    </div>
                  </div>

                  <!-- Live Stats distribution -->
                  <div class="stats-box flex flex-col gap-md">
                    <h4>Aktueller Stand (Live-Resultate):</h4>
                    
                    <div v-if="getTotalVotes(q.vote_stats) === 0" class="no-votes text-muted">
                      Es wurden noch keine Stimmen abgegeben.
                    </div>
                    
                    <div v-else class="stats-bars-list flex flex-col gap-md">
                      <div v-for="opt in q.options" :key="opt" class="stat-bar-item" style="margin-bottom: 12px;">
                        <div class="stat-info flex justify-between">
                          <span class="stat-label">{{ opt }}</span>
                          <span class="stat-value">
                            {{ q.vote_stats[opt] || 0 }} Stimmen ({{ getVotePercentage(q.vote_stats[opt] || 0, getTotalVotes(q.vote_stats)) }}%)
                          </span>
                        </div>
                        <div class="progress-track">
                          <div 
                            class="progress-fill" 
                            :style="{ width: getVotePercentage(q.vote_stats[opt] || 0, getTotalVotes(q.vote_stats)) + '%' }"
                          ></div>
                        </div>
                        <!-- Breakdown of roles -->
                        <div v-if="q.vote_breakdown && q.vote_breakdown[opt]" class="vote-breakdown-details">
                          <span class="breakdown-title">Stimmen von:</span>
                          <span class="breakdown-pill role-fraktion" v-if="q.vote_breakdown[opt]['FRAKTION'] > 0">
                            Fraktion: {{ q.vote_breakdown[opt]['FRAKTION'] }}
                          </span>
                          <span class="breakdown-pill role-fa" v-if="q.vote_breakdown[opt]['FA'] > 0">
                            Fachausschuss: {{ q.vote_breakdown[opt]['FA'] }}
                          </span>
                          <span class="breakdown-pill role-guest" v-if="q.vote_breakdown[opt]['GUEST'] > 0">
                            Basis: {{ q.vote_breakdown[opt]['GUEST'] }}
                          </span>
                          <span class="breakdown-pill role-gl" v-if="q.vote_breakdown[opt]['GL'] > 0">
                            GL: {{ q.vote_breakdown[opt]['GL'] }}
                          </span>
                          <span class="breakdown-pill role-admin" v-if="q.vote_breakdown[opt]['ADMIN'] > 0">
                            Admin: {{ q.vote_breakdown[opt]['ADMIN'] }}
                          </span>
                          <span class="text-muted" style="font-style: italic;" v-if="!hasBreakdownVotes(q.vote_breakdown[opt])">
                            keine
                          </span>
                        </div>
                      </div>
                      <div class="total-votes text-right text-muted">
                        Total Stimmen: {{ getTotalVotes(q.vote_stats) }}
                      </div>
                    </div>
                  </div>
                </div>

                <!-- TAB CONTENT 2: Comments (No threaded discussion allowed) -->
                <div v-if="activeTab[q.id] === 'comments'" class="tab-pane comments-pane flex flex-col gap-lg">
                  <!-- Comment errichten -->
                  <div v-if="data.status === 'ONGOING' || (data.status === 'IN_PREPARATION' && data.is_penholder)" class="comment-input-box card flex align-center gap-md">
                    <input 
                      type="text" 
                      v-model="newCommentText[q.id]" 
                      placeholder="Schreiben Sie einen sachlichen Kommentar..." 
                      @keyup.enter="submitComment(q.id)"
                    />
                    <button @click="submitComment(q.id)" class="btn btn-primary btn-icon">
                      <Send class="btn-icon" />
                    </button>
                  </div>

                  <!-- Comments list -->
                  <div class="comments-list flex flex-col gap-md">
                    <div v-if="!comments[q.id] || comments[q.id].length === 0" class="no-items text-center text-muted">
                      Noch keine Kommentare erfasst.
                    </div>
                    <div 
                      v-else 
                      v-for="c in comments[q.id]" 
                      :key="c.id" 
                      class="comment-item card"
                    >
                      <div class="comment-header flex justify-between">
                        <span class="comment-user">{{ c.user_name }} ({{ c.user_role }})</span>
                        <span class="comment-date">{{ c.created_at }}</span>
                      </div>
                      <p class="comment-text-content">{{ c.text }}</p>
                    </div>
                  </div>
                </div>

                <!-- TAB CONTENT 3: Q&A (Questions answered by Penholder) -->
                <div v-if="activeTab[q.id] === 'qa'" class="tab-pane qa-pane flex flex-col gap-lg">
                  <!-- Submit Question form -->
                  <div v-if="data.status === 'ONGOING'" class="qa-input-box card flex align-center gap-md">
                    <input 
                      type="text" 
                      v-model="newAskText[q.id]" 
                      placeholder="Frage an den Penholder stellen..." 
                      @keyup.enter="submitQuestion(q.id)"
                    />
                    <button @click="submitQuestion(q.id)" class="btn btn-primary btn-icon">
                      <HelpCircle class="btn-icon" />
                    </button>
                  </div>

                  <!-- Questions and Answers list -->
                  <div class="qa-list flex flex-col gap-lg">
                    <div v-if="!askedQuestions[q.id] || askedQuestions[q.id].length === 0" class="no-items text-center text-muted">
                      Noch keine Fragen gestellt.
                    </div>
                    
                    <div 
                      v-else 
                      v-for="a in askedQuestions[q.id]" 
                      :key="a.id" 
                      class="qa-item-box flex flex-col gap-md"
                    >
                      <!-- Question Bubble -->
                      <div class="qa-question card">
                        <div class="qa-header flex justify-between">
                          <span class="qa-user">Frage von: <strong>{{ a.user_name }}</strong></span>
                          <span class="qa-date">{{ a.created_at }}</span>
                        </div>
                        <p>{{ a.text }}</p>
                      </div>

                      <!-- Answer Bubble -->
                      <div v-if="a.answer" class="qa-answer card">
                        <div class="qa-header flex justify-between">
                          <span class="qa-user">Antwort von: <strong>Penholder</strong></span>
                          <span class="qa-date">{{ a.answered_at }}</span>
                        </div>
                        <p>{{ a.answer }}</p>
                      </div>

                      <!-- Penholder response form -->
                      <div v-else-if="data.is_penholder" class="qa-answer-form card flex flex-col gap-md">
                        <textarea 
                          v-model="answerText[a.id]" 
                          placeholder="Antwort verfassen..." 
                          rows="3"
                        ></textarea>
                        <div class="text-right">
                          <button @click="submitAnswer(q.id, a.id)" class="btn btn-primary btn-sm">
                            Antwort senden
                          </button>
                        </div>
                      </div>

                      <div v-else class="qa-unanswered text-muted">
                        <em>Noch nicht beantwortet.</em>
                      </div>
                    </div>
                  </div>
                </div>

              </div>
            </transition>
          </div>
        </div>
      </main>
    </div>

    <!-- Edit Meta Modal -->
    <div v-if="isEditingMeta" class="modal-overlay flex align-center justify-center">
      <div class="modal-card card flex flex-col gap-lg" style="width: 600px; max-width: 95%; padding: 32px;">
        <h2 style="margin-top: 0; display: flex; align-items: center; gap: 8px;">
          <span>Metadaten bearbeiten</span>
        </h2>

        <form @submit.prevent="handleSaveMeta" class="create-form flex flex-col gap-md">
          <div class="form-grid" style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; text-align: left;">
            <div class="input-group span-2" style="grid-column: span 2; display: flex; flex-direction: column; gap: 6px;">
              <label for="edit_title" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Titel der Vernehmlassung*</label>
              <input type="text" id="edit_title" v-model="editTitle" required style="width: 100%;" />
            </div>

            <div class="input-group span-2" style="grid-column: span 2; display: flex; flex-direction: column; gap: 6px;">
              <label for="edit_dept" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Departement</label>
              <input type="text" id="edit_dept" v-model="editDepartment" style="width: 100%;" />
            </div>

            <div class="input-group" style="display: flex; flex-direction: column; gap: 6px;" v-if="store.user?.role === 'ADMIN'">
              <label for="edit_penholder" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Penholder zuweisen</label>
              <select id="edit_penholder" v-model="editPenholderId" style="width: 100%;">
                <option value="">-- Kein Penholder zugewiesen --</option>
                <option v-for="p in penholders" :key="p.id" :value="p.id">
                  {{ p.first_name }} {{ p.last_name }} ({{ p.role }})
                </option>
              </select>
            </div>

            <div class="input-group" style="display: flex; flex-direction: column; gap: 6px;" v-else>
              <label style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Penholder</label>
              <input type="text" :value="data.penholder_name || 'Kein Penholder'" disabled style="width: 100%;" />
            </div>

            <div class="input-group" style="display: flex; flex-direction: column; gap: 6px;">
              <label for="edit_start" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Start-Datum</label>
              <input type="date" id="edit_start" v-model="editStartDate" style="width: 100%;" />
            </div>

            <div class="input-group" style="display: flex; flex-direction: column; gap: 6px;">
              <label for="edit_end" style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">End-Datum</label>
              <input type="date" id="edit_end" v-model="editEndDate" style="width: 100%;" />
            </div>

            <div class="input-group span-2" style="grid-column: span 2; display: flex; flex-direction: column; gap: 6px;" v-if="store.user?.role === 'ADMIN'">
              <label style="font-weight: 600; font-size: 0.85rem; color: var(--text-secondary); text-transform: uppercase;">Freigabe für Gruppen</label>
              <div class="checkbox-group card" style="display: flex; gap: 20px; flex-wrap: wrap; padding: 12px 16px; background: var(--bg-input); box-shadow: none; border: 1px solid var(--border); margin-bottom: 0;">
                <label class="checkbox-label" style="display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--text-primary); margin: 0; font-weight: 500;">
                  <input type="checkbox" value="GL" v-model="editGroups" />
                  <span>GL</span>
                </label>
                <label class="checkbox-label" style="display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--text-primary); margin: 0; font-weight: 500;">
                  <input type="checkbox" value="FRAKTION" v-model="editGroups" />
                  <span>Fraktion</span>
                </label>
                <label class="checkbox-label" style="display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--text-primary); margin: 0; font-weight: 500;">
                  <input type="checkbox" value="FA" v-model="editGroups" />
                  <span>FA</span>
                </label>
                <label class="checkbox-label" style="display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--text-primary); margin: 0; font-weight: 500;">
                  <input type="checkbox" value="BASE" v-model="editGroups" />
                  <span>Basis</span>
                </label>
              </div>
            </div>
          </div>

          <div class="form-actions flex justify-between align-center" style="border-top: 1px solid var(--border); padding-top: 20px; margin-top: 20px; display: flex; justify-content: space-between;">
            <button type="button" @click="isEditingMeta = false" class="btn btn-secondary">
              Abbrechen
            </button>
            <button type="submit" class="btn btn-primary" :disabled="isSavingMeta">
              <span v-if="isSavingMeta">Speichere...</span>
              <span v-else>Speichern</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>

  <div v-else-if="isLoading" class="loading-state text-center flex flex-col align-center justify-center grow-1">
    <Loader2 class="spinner-icon" />
    <h2>Lade Vernehmlassung...</h2>
  </div>
</template>

<style scoped>
.detail-container {
  padding-top: 30px;
  padding-bottom: 80px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.back-nav {
  text-align: left;
}

.back-icon {
  width: 16px;
  height: 16px;
}

.detail-header {
  border-bottom: 1px solid var(--border);
  padding-bottom: 24px;
}

.header-main {
  text-align: left;
}

.dept-label {
  font-size: 0.85rem;
  font-weight: 700;
  text-transform: uppercase;
  color: var(--text-muted);
  letter-spacing: 0.05em;
}

.detail-header h1 {
  font-size: 1.85rem;
  margin: 6px 0 12px;
}

.header-meta {
  color: var(--text-secondary);
  font-size: 0.95rem;
}

.meta-info {
  display: flex;
  align-items: center;
}

.meta-icon {
  width: 16px;
  height: 16px;
  color: var(--text-muted);
}

/* Content Grid */
.content-grid {
  display: grid;
  grid-template-columns: 380px minmax(0, 1fr);
  gap: 32px;
  align-items: start;
}

@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.left-column {
  position: sticky;
  top: 90px;
}

/* Cards */
.report-card, .final-card, .admin-card {
  text-align: left;
  border-radius: var(--radius-md);
}

.card-section-header h2 {
  font-size: 1.25rem;
}

.section-icon {
  width: 20px;
  height: 20px;
  color: var(--primary);
}

.report-content {
  margin-top: 16px;
}

.summary-text {
  font-size: 0.95rem;
  line-height: 1.6;
  white-space: pre-line;
}

.summary-empty {
  font-style: italic;
  color: var(--text-muted);
}

.report-edit textarea {
  font-size: 0.9rem;
}

/* final box completed */
.pulse-completed {
  border-color: var(--color-agree-e) !important;
}

.success-icon {
  color: var(--color-agree-e);
}

.response-box {
  background: hsla(142, 60%, 45%, 0.05);
  border-color: hsla(142, 60%, 45%, 0.2);
  padding: 16px;
  box-shadow: none;
}

.response-box h4 {
  font-size: 0.95rem;
  margin-bottom: 8px;
  color: var(--color-agree-e);
}

.thanks-box {
  font-size: 0.9rem;
  color: var(--text-secondary);
}

/* Upload areas */
.upload-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--bg-input);
  box-shadow: none;
}

.upload-box h4 {
  font-size: 0.9rem;
  color: var(--text-secondary);
}

.upload-box input[type="file"] {
  padding: 6px;
  font-size: 0.8rem;
}

/* Accordion list */
.right-column {
  text-align: left;
}

.accordion-trigger {
  cursor: pointer;
  padding: 20px 24px;
}

.question-accordion {
  padding: 0;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}

.q-header {
  font-family: var(--font-title);
  font-weight: 700;
  font-size: 1.1rem;
  color: var(--primary);
}

.hot-badge {
  background: hsla(var(--hue-swiss), 75%, 50%, 0.15);
  color: var(--primary);
  font-size: 0.7rem;
}

.hot-icon {
  width: 12px;
  height: 12px;
}

.hot-toggle-btn {
  padding: 6px 10px;
}

.hot-active {
  color: var(--primary);
  fill: var(--primary);
}

.toggle-icon {
  color: var(--text-muted);
}

.collapsed-preview {
  padding: 0 24px 20px;
  cursor: pointer;
}

.collapsed-preview .question-text {
  font-size: 0.95rem;
  font-weight: 500;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.accordion-content {
  padding: 0 24px 24px;
  border-top: 1px solid var(--border);
}

.expanded-question-text {
  font-size: 1.25rem;
  line-height: 1.5;
  margin: 20px 0 10px;
}

.context-text {
  font-size: 0.95rem;
  color: var(--text-secondary);
  background: hsla(var(--hue-slate), 30%, 15%, 0.3);
  padding: 14px 18px;
  border-radius: var(--radius-sm);
  border-left: 3px solid var(--border);
}

/* Tabs */
.tabs-wrapper {
  border-bottom: 1px solid var(--border);
}

.tab-btn {
  background: none;
  border: none;
  padding: 12px 6px;
  font-family: var(--font-title);
  font-weight: 600;
  font-size: 0.95rem;
  color: var(--text-muted);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  outline: none;
  transition: all 0.2s ease;
}

.tab-btn:hover {
  color: var(--text-secondary);
}

.tab-btn.active {
  color: var(--primary);
  border-bottom-color: var(--primary);
}

/* Vote Pane */
.voting-options {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 8px;
}

.option-btn {
  flex-grow: 1;
  text-transform: capitalize;
  font-size: 0.95rem;
  padding: 10px 18px;
}

/* Stats list */
.stat-bar-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.stat-label {
  font-size: 0.9rem;
  font-weight: 500;
  text-transform: capitalize;
}

.stat-value {
  font-size: 0.85rem;
  color: var(--text-muted);
}

.progress-track {
  height: 8px;
  background: var(--bg-input);
  border-radius: 999px;
  overflow: hidden;
  border: 1px solid var(--border);
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--primary), hsl(var(--hue-swiss), 80%, 60%));
  border-radius: 999px;
  transition: width 0.5s ease-out;
}

/* Comments pane */
.comment-input-box, .qa-input-box {
  padding: 8px;
  box-shadow: none;
}

.comment-input-box input, .qa-input-box input {
  border: none;
  background: transparent;
  flex-grow: 1;
}

.comment-input-box input:focus, .qa-input-box input:focus {
  box-shadow: none;
}

.comment-item {
  padding: 16px;
  background: var(--bg-input);
  box-shadow: none;
}

.comment-header {
  font-size: 0.8rem;
  color: var(--text-muted);
  margin-bottom: 6px;
}

.comment-user {
  font-weight: 600;
}

.comment-text-content {
  font-size: 0.95rem;
  color: var(--text-primary);
}

/* Q&A pane */
.qa-list {
  display: flex;
  flex-direction: column;
}

.qa-question {
  background: var(--bg-input);
  box-shadow: none;
  align-self: flex-start;
  max-width: 85%;
  border-bottom-left-radius: 2px;
}

.qa-answer {
  background: hsla(200, 75%, 50%, 0.05);
  border-color: hsla(200, 75%, 50%, 0.2);
  align-self: flex-end;
  max-width: 85%;
  border-bottom-right-radius: 2px;
  box-shadow: none;
}

.qa-header {
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-bottom: 6px;
}

.qa-unanswered {
  font-size: 0.85rem;
  align-self: flex-end;
}

.grow-1 {
  flex-grow: 1;
}

.spinner-icon {
  width: 48px;
  height: 48px;
  color: var(--primary);
  animation: spin 1.5s infinite linear;
  margin-bottom: 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background: rgba(10, 12, 16, 0.85);
  backdrop-filter: blur(8px);
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.modal-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4);
  max-height: 90vh;
  overflow-y: auto;
}

.rendered-markdown :deep(p) {
  margin-bottom: 12px;
  line-height: 1.6;
}
.rendered-markdown :deep(ul), .rendered-markdown :deep(ol) {
  margin-bottom: 12px;
  padding-left: 20px;
}
.rendered-markdown :deep(li) {
  margin-bottom: 4px;
  line-height: 1.5;
}
.rendered-markdown :deep(h1), .rendered-markdown :deep(h2), .rendered-markdown :deep(h3), .rendered-markdown :deep(h4) {
  margin-top: 16px;
  margin-bottom: 8px;
  font-weight: 700;
  color: var(--text-primary);
}

/* WYSIWYG Editor Styles */
.wysiwyg-editor {
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background-color: var(--bg-input);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: border-color 0.15s ease;
}

.wysiwyg-editor:focus-within {
  border-color: var(--border-focus);
  outline: none;
}

.wysiwyg-toolbar {
  background-color: var(--bg-app);
  border-bottom: 1px solid var(--border);
  padding: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
}

.wysiwyg-btn {
  background: transparent;
  border: 1px solid transparent;
  color: var(--text-primary);
  font-family: var(--font-sans);
  font-size: 0.85rem;
  padding: 6px 12px;
  border-radius: 4px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 32px;
  height: 32px;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.wysiwyg-btn:hover {
  background-color: var(--border);
}

.wysiwyg-btn:active {
  background-color: var(--border-focus);
}

.wysiwyg-divider {
  width: 1px;
  height: 20px;
  background-color: var(--border);
  margin: 0 4px;
  display: inline-block;
}

.wysiwyg-content {
  min-height: 250px;
  padding: 16px;
  font-size: 0.95rem;
  line-height: 1.6;
  outline: none;
  overflow-y: auto;
  color: var(--text-primary);
  text-align: left;
}

.wysiwyg-content:empty::before {
  content: attr(placeholder);
  color: var(--text-muted);
  font-style: italic;
  pointer-events: none;
}

.wysiwyg-content :deep(p) {
  margin-bottom: 12px;
}
.wysiwyg-content :deep(h3) {
  margin-top: 16px;
  margin-bottom: 8px;
  font-size: 1.15rem;
}
.wysiwyg-content :deep(a) {
  color: var(--primary);
  text-decoration: underline;
}

/* Vote Breakdown Styles */
.vote-breakdown-details {
  margin-top: 6px;
  font-size: 0.78rem;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.breakdown-title {
  font-weight: 600;
  color: var(--text-muted);
}

.breakdown-pill {
  padding: 2px 8px;
  border-radius: 12px;
  font-weight: 500;
  background-color: var(--bg-app);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}

.breakdown-pill.role-fraktion {
  border-color: hsla(220, 50%, 50%, 0.3);
  background: hsla(220, 50%, 50%, 0.05);
  color: hsl(220, 50%, 45%);
}

.breakdown-pill.role-fa {
  border-color: hsla(280, 50%, 50%, 0.3);
  background: hsla(280, 50%, 50%, 0.05);
  color: hsl(280, 50%, 45%);
}

.breakdown-pill.role-guest {
  border-color: hsla(140, 50%, 50%, 0.3);
  background: hsla(140, 50%, 50%, 0.05);
  color: hsl(140, 50%, 40%);
}

.breakdown-pill.role-gl {
  border-color: hsla(356, 50%, 50%, 0.3);
  background: hsla(356, 50%, 50%, 0.05);
  color: hsl(356, 50%, 45%);
}

.breakdown-pill.role-admin {
  border-color: hsla(0, 0%, 50%, 0.3);
  background: hsla(0, 0%, 50%, 0.05);
  color: hsl(0, 0%, 45%);
}
</style>
