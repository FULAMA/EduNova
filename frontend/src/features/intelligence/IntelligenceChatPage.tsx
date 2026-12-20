import { formatAssistantMessage } from './formatAssistantMessage'
import { useSchoolBranding } from '../setup/school-branding'
import { useCallback, useContext, useEffect, useRef, useState, type FormEvent } from 'react'
import { CurrentUserContext } from '../auth/components/current-user.context'
import { canAccess, canManageStudents } from '../auth/permissions'
import { ModuleBuilder } from '../custom-modules/ModuleBuilder'
import type { CustomModule } from '../custom-modules/customModuleApi'
import { StudentCreationAssistant } from './StudentCreationAssistant'
import { ModuleActionAssistant } from './ModuleActionAssistant'
import { matchGuidedAction, type GuidedAction } from './guidedActions'

import { apiRequest } from '../../shared/api/client'

import './IntelligenceChatPage.css'

type ConversationMessage = {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  classification: string
  created_at: string
}

type Conversation = {
  id: string
  title: string
  status: string
  created_at: string
  updated_at: string
  messages?: ConversationMessage[]
}

type ConversationList = { items: Conversation[] }
type ActorMemory = { id: string; memory_key: string; content: string; expires_at: string }
type ActorMemoryList = { items: ActorMemory[] }

type SpeechRecognitionResultLike = { transcript: string }
type SpeechRecognitionEventLike = { results: ArrayLike<ArrayLike<SpeechRecognitionResultLike>> }
type SpeechRecognitionLike = {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}
type SpeechRecognitionConstructor = new () => SpeechRecognitionLike

const BASE = '/api/v1/intelligence/conversations'

function formatDate(value: string): string {
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : 'Une erreur est survenue.'
}

export default function IntelligenceChatPage() {
  const { branding } = useSchoolBranding()
  const user = useContext(CurrentUserContext)
  const [studentWizard, setStudentWizard] = useState(false)
  const [moduleRequest, setModuleRequest] = useState<string | null>(null)
  const [createdModule, setCreatedModule] = useState<CustomModule | null>(null)
  const canCreateModule = canAccess(user?.role, 'custom-modules')
  const [actionWizard, setActionWizard] = useState(false)
  const [initialAction, setInitialAction] = useState<GuidedAction | undefined>()
  const canCreateStudent = canManageStudents(user?.role)
  const [items, setItems] = useState<Conversation[]>([])
  const [active, setActive] = useState<Conversation | null>(null)
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [creatingConversation, setCreatingConversation] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [replyUnavailable, setReplyUnavailable] = useState(false)
  const [externalAIConsent, setExternalAIConsent] = useState<boolean | null>(null)
  const [externalAISettingsStatus, setExternalAISettingsStatus] = useState<'loading' | 'ready' | 'unavailable'>('loading')
  const [canManageConsent, setCanManageConsent] = useState(false)
  const [memories, setMemories] = useState<ActorMemory[]>([])
  const [memoryKey, setMemoryKey] = useState('preferences.learning')
  const [memoryContent, setMemoryContent] = useState('')
  const [memorySaving, setMemorySaving] = useState(false)
  const [consentSaving, setConsentSaving] = useState(false)
  const [voiceStatus, setVoiceStatus] = useState<'idle' | 'listening' | 'unsupported'>('idle')
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const feedRef = useRef<HTMLDivElement>(null)
  const creatingConversationRef = useRef(false)
  const mountedRef = useRef(false)

  const loadConversations = useCallback(async () => {
    const result = await apiRequest<ConversationList>(BASE, { authenticated: true })
    setItems(result.items)
    return result.items
  }, [])

  const openConversation = useCallback(async (id: string) => {
    const result = await apiRequest<Conversation>(`${BASE}/${id}`, { authenticated: true })
    setActive(result)
    setError('')
  }, [])

  const loadExternalAISettings = useCallback(async () => {
    setExternalAISettingsStatus('loading')
    try {
      const settings = await apiRequest<{ external_ai_consent: boolean; can_manage: boolean }>(
        '/api/v1/intelligence/settings/external-ai-consent', { authenticated: true },
      )
      if (!mountedRef.current) return
      setExternalAIConsent(settings.external_ai_consent === true)
      setCanManageConsent(settings.can_manage === true)
      setExternalAISettingsStatus('ready')
    } catch {
      if (mountedRef.current) setExternalAISettingsStatus('unavailable')
    }
  }, [])

  useEffect(() => {
    let mounted = true
    void apiRequest<ConversationList>(BASE, { authenticated: true })
      .then((result) => {
        if (mounted) setItems(result.items)
      })
      .catch((reason: unknown) => {
        if (mounted) setError(errorText(reason))
      })
      .finally(() => {
        if (mounted) setLoading(false)
      })
    void apiRequest<ActorMemoryList>('/api/v1/intelligence/memories', { authenticated: true })
      .then((result) => { if (mounted) setMemories(Array.isArray(result.items) ? result.items : []) })
      .catch(() => undefined)
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    mountedRef.current = true
    void loadExternalAISettings()
    return () => { mountedRef.current = false }
  }, [loadExternalAISettings])

  useEffect(() => {
    feedRef.current?.scrollTo?.({ top: feedRef.current.scrollHeight, behavior: 'smooth' })
  }, [active?.messages?.length, sending])

  async function createConversation(conversationTitle = 'Nouvelle conversation') {
    if (creatingConversationRef.current) return
    creatingConversationRef.current = true
    setCreatingConversation(true)
    setError('')
    try {
      const created = await apiRequest<Conversation>(BASE, {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({ title: conversationTitle.slice(0, 120) }),
      })
      setItems((current) => [created, ...current])
      setActive({ ...created, messages: [] })
      setNotice('')
      return created
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      creatingConversationRef.current = false
      setCreatingConversation(false)
    }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || sending) return
    if (canCreateModule && /(?:cr[ée]er|cr[ée]e(?:-moi)?|ajout(?:er|e)(?:-moi)?|construire|g[ée]n[ée]r(?:er|e)|je veux|je voudrais|j['’]aimerais|il me faut|nouveau|nouvelle)\s+(?:un(?:e)?\s+|le\s+|la\s+)?(?:nouveau\s+)?module\b/i.test(content)) {
      setDraft(''); setStudentWizard(false); setActionWizard(false); setCreatedModule(null); setModuleRequest(content)
      return
    }
    const action = matchGuidedAction(content, user?.role)
    if (action) {
      setDraft('')
      setStudentWizard(false)
      setInitialAction(action)
      setActionWizard(true)
      return
    }
    if (canCreateStudent && /(?:cr[ée]er|ajouter|enregistrer)\s+(?:un|une|nouveau|nouvelle|le|la)\s+(?:dossier\s+)?(?:[ée]l[èe]ve|fiche\s+[ée]l[èe]ve)/i.test(content)) {
      setDraft('')
      setActionWizard(false)
      setStudentWizard(true)
      return
    }
    setSending(true)
    setReplyUnavailable(false)
    setError('')
    try {
      const conversation = active ?? await createConversation(content.slice(0, 60))
      if (!conversation) return
      const result = await apiRequest<{
        message: ConversationMessage
        processing_status: string
        assistant_response: ConversationMessage | null
        notice?: string
        tool_execution?: {
          name: string
          source: string
          generated_at?: string | null
          intent?: string
          status?: string
          steps?: Array<{ tool: string; status: string; reason?: string | null }>
        } | null
      }>(`${BASE}/${conversation.id}/messages`, {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({ content, idempotency_key: crypto.randomUUID() }),
      })
      setDraft('')
      setReplyUnavailable(!result.assistant_response)
      const agentSteps = result.tool_execution?.steps ?? []
      const unavailableSteps = agentSteps.filter((step) => step.status !== 'SUCCESS').length
      const agentSummary = agentSteps.length
        ? unavailableSteps ? 'Certaines données sont indisponibles.' : 'Données consultées.'
        : ''
      setNotice([
        result.notice,
        agentSummary,
        result.tool_execution
          ? `Sources : ${result.tool_execution.source}${result.tool_execution.generated_at ? ` · ${formatDate(result.tool_execution.generated_at)}` : ''}`
          : '',
      ].filter(Boolean).join(' — '))
      const newMessages = [result.message, result.assistant_response].filter((message): message is ConversationMessage => Boolean(message))
      setActive((current) => ({
        ...(current?.id === conversation.id ? current : conversation),
        messages: [...(current?.id === conversation.id ? current.messages ?? [] : []), ...newMessages],
      }))
      void loadConversations().catch(() => setNotice((current) => [current, 'Historique à actualiser.'].filter(Boolean).join(' — ')))
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSending(false)
    }
  }

  async function toggleExternalAIConsent() {
    if (!canManageConsent || consentSaving || externalAIConsent === null) return
    setConsentSaving(true)
    setError('')
    try {
      const next = !externalAIConsent
      await apiRequest('/api/v1/intelligence/settings/external-ai-consent', {
        method: 'PUT', authenticated: true, body: JSON.stringify({ enabled: next }),
      })
      setExternalAIConsent(next)
      setNotice(next
        ? 'Traitement externe autorisé par l’administrateur de cet établissement. Les données restreintes restent interdites.'
        : 'Traitement externe désactivé. Les outils internes autorisés restent disponibles ; aucune donnée confidentielle ne sera transmise aux fournisseurs IA.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setConsentSaving(false)
    }
  }

  async function saveMemory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!memoryKey.trim() || !memoryContent.trim() || memorySaving) return
    setMemorySaving(true)
    setError('')
    try {
      await apiRequest<ActorMemory>('/api/v1/intelligence/memories', {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({ memory_key: memoryKey, content: memoryContent }),
      })
      const result = await apiRequest<ActorMemoryList>('/api/v1/intelligence/memories', { authenticated: true })
      setMemories(Array.isArray(result.items) ? result.items : [])
      setMemoryContent('')
      setNotice('Mémoire personnelle enregistrée. Elle reste privée et expire après 90 jours.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setMemorySaving(false)
    }
  }

  async function deleteMemory(memoryId: string) {
    try {
      await apiRequest(`/api/v1/intelligence/memories/${memoryId}`, {
        method: 'DELETE', authenticated: true,
      })
      setMemories((current) => current.filter((memory) => memory.id !== memoryId))
      setNotice('Mémoire personnelle supprimée.')
    } catch (reason) {
      setError(errorText(reason))
    }
  }

  function speakMessage(content: string) {
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
      setNotice('La synthèse vocale n’est pas disponible dans ce navigateur.')
      return
    }
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(content)
    utterance.lang = 'fr-FR'
    window.speechSynthesis.speak(utterance)
  }

  function toggleVoiceInput() {
    if (recognitionRef.current) {
      recognitionRef.current.stop()
      recognitionRef.current = null
      setVoiceStatus('idle')
      return
    }
    const browserWindow = window as Window & {
      SpeechRecognition?: SpeechRecognitionConstructor
      webkitSpeechRecognition?: SpeechRecognitionConstructor
    }
    const Recognition = browserWindow.SpeechRecognition ?? browserWindow.webkitSpeechRecognition
    if (!Recognition) {
      setVoiceStatus('unsupported')
      return
    }
    const recognition = new Recognition()
    recognition.lang = 'fr-FR'
    recognition.continuous = false
    recognition.interimResults = false
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript
      if (transcript) setDraft((current) => [current.trim(), transcript.trim()].filter(Boolean).join(' '))
    }
    recognition.onerror = () => {
      setError('La reconnaissance vocale a échoué. Vérifiez les permissions du microphone.')
      setVoiceStatus('idle')
      recognitionRef.current = null
    }
    recognition.onend = () => {
      setVoiceStatus('idle')
      recognitionRef.current = null
    }
    recognitionRef.current = recognition
    setVoiceStatus('listening')
    setError('')
    try {
      recognition.start()
    } catch {
      recognitionRef.current = null
      setVoiceStatus('idle')
      setError('Impossible de démarrer le microphone.')
    }
  }

  async function deleteConversation() {
    if (!active) return
    const id = active.id
    setError('')
    try {
      await apiRequest<void>(`${BASE}/${id}`, { method: 'DELETE', authenticated: true })
      setActive(null)
      await loadConversations()
    } catch (reason) {
      setError(errorText(reason))
    }
  }

  useEffect(() => () => recognitionRef.current?.stop(), [])

  return (
    <main className="intelligence-chat">
      <header className="intelligence-chat__header">
        <div>
          <p className="intelligence-chat__eyebrow">EDUNOVA INTELLIGENCE</p>
          <h1>Assistant de l’établissement</h1>
          <p>Un espace de conversation privé, rattaché à votre établissement et à votre compte.</p>
        </div>
      </header>

      <div className="intelligence-chat__notice" role="status">
        <strong>Assistant {branding.platform_name}.</strong> Les actions guidées et la création de modules sont proposées avant enregistrement.
        {externalAISettingsStatus === 'loading'
          ? ' Vérification du réglage de traitement IA…'
          : externalAISettingsStatus === 'unavailable'
            ? <> Le réglage de traitement IA est indisponible ; aucune autorisation externe n’est présumée. <button type="button" onClick={() => void loadExternalAISettings()}>Réessayer</button></>
            : externalAIConsent
              ? ' Le traitement IA externe est autorisé par l’établissement.'
              : ' Le traitement IA externe est désactivé ; les outils internes autorisés restent disponibles.'}
      </div>
      {canManageConsent ? (
        <div className="intelligence-chat__consent" aria-label="Consentement IA de l’établissement">
          <span>Traitement externe des données confidentielles : <strong>{externalAIConsent === null ? 'Indisponible' : externalAIConsent ? 'Autorisé' : 'Désactivé'}</strong></span>
          <button type="button" onClick={() => void toggleExternalAIConsent()} disabled={consentSaving || externalAIConsent === null}>
            {externalAIConsent === null ? 'État inconnu' : consentSaving ? 'Enregistrement…' : externalAIConsent ? 'Désactiver' : 'Autoriser'}
          </button>
        </div>
      ) : null}
      <details className="intelligence-chat__memory">
        <summary>Mémoires personnelles · {memories.length}/30</summary>
        <p>Enregistrez uniquement les préférences et le contexte que vous souhaitez conserver. Ces mémoires sont privées, classifiées confidentielles et expirent après 90 jours. Elles ne sont pas automatiquement transmises à un modèle externe.</p>
        <form onSubmit={saveMemory}>
          <input
            aria-label="Clé de mémoire"
            value={memoryKey}
            maxLength={80}
            onChange={(event) => setMemoryKey(event.target.value)}
            placeholder="preferences.learning"
          />
          <textarea
            aria-label="Contenu de la mémoire"
            value={memoryContent}
            maxLength={1000}
            rows={2}
            onChange={(event) => setMemoryContent(event.target.value)}
            placeholder="Ex. : Je préfère les explications progressives."
          />
          <button type="submit" disabled={!memoryKey.trim() || !memoryContent.trim() || memorySaving}>
            {memorySaving ? 'Enregistrement…' : 'Enregistrer la mémoire'}
          </button>
        </form>
        {memories.length ? (
          <ul>
            {memories.map((memory) => (
              <li key={memory.id}>
                <span><strong>{memory.memory_key}</strong> — {memory.content}</span>
                <button type="button" onClick={() => void deleteMemory(memory.id)}>Supprimer</button>
              </li>
            ))}
          </ul>
        ) : <small>Aucune mémoire enregistrée.</small>}
      </details>
      {notice ? <p className="intelligence-chat__notice" role="status">{notice}</p> : null}

      {error ? <p className="intelligence-chat__error" role="alert">{error}</p> : null}

      {!studentWizard && !actionWizard && moduleRequest === null && user && <div className="student-assistant__actions">
        {canCreateStudent && <button type="button" onClick={() => setStudentWizard(true)}>Créer un élève avec l’assistant</button>}
        <button type="button" onClick={() => { setInitialAction(undefined); setActionWizard(true) }}>Actions guidées</button>
        {canCreateModule && <button type="button" onClick={() => { setCreatedModule(null); setModuleRequest('') }}>Créer un module</button>}
      </div>}
      {moduleRequest !== null && <ModuleBuilder initialRequest={moduleRequest} onClose={() => setModuleRequest(null)}
        onCreated={(m) => { setCreatedModule(m); setModuleRequest(null) }} />}
      {createdModule && <p className="intelligence-chat__notice" role="status">Module créé · <a href={'/app/custom-modules/' + createdModule.id}>{createdModule.name}</a></p>}
      {actionWizard && <ModuleActionAssistant role={user?.role} initialAction={initialAction} onClose={() => setActionWizard(false)} />}
      {canCreateStudent && studentWizard && <StudentCreationAssistant onClose={() => setStudentWizard(false)} />}
      <section className="intelligence-chat__workspace">
        <aside className="intelligence-chat__history" aria-label="Historique des conversations">
          <div className="intelligence-chat__history-head">
            <h2>Conversations</h2>
            <span>{items.length}</span>
          </div>
          <div className="intelligence-chat__new">
            <button type="button" onClick={() => void createConversation()} disabled={creatingConversation || sending}>
              {creatingConversation ? 'Création…' : 'Nouvelle conversation'}
            </button>
          </div>
          {loading ? <p className="intelligence-chat__muted">Chargement…</p> : null}
          {!loading && items.length === 0 ? (
            <p className="intelligence-chat__muted">Aucune conversation pour le moment.</p>
          ) : null}
          <nav className="intelligence-chat__conversation-list">
            {items.map((item) => (
              <button
                type="button"
                key={item.id}
                className={active?.id === item.id ? 'is-active' : ''}
                onClick={() => { void openConversation(item.id).catch((reason: unknown) => setError(errorText(reason))) }}
              >
                <strong>{item.title}</strong>
                <small>{formatDate(item.updated_at)}</small>
              </button>
            ))}
          </nav>
        </aside>

        <section className="intelligence-chat__panel" aria-label="Conversation active">
          {active ? (
            <>
              <div className="intelligence-chat__panel-head">
                <div>
                  <h2>{active.title}</h2>
                  <p>Historique privé · Données classifiées confidentielles</p>
                </div>
                <button type="button" className="intelligence-chat__delete" onClick={() => void deleteConversation()}>
                  Supprimer
                </button>
              </div>
              <div className="intelligence-chat__feed" ref={feedRef} aria-live="polite">
                {active.messages?.length ? active.messages.map((message) => (
                  <article className={`intelligence-chat__message intelligence-chat__message--${message.role}`} key={message.id}>
                    <span>{message.role === 'user' ? 'Vous' : message.role === 'assistant' ? branding.platform_name : 'Système'}</span>
                    <p>{message.role === 'assistant' ? formatAssistantMessage(message.content) : message.content}</p>
                    {message.role === 'assistant' ? (
                      <button type="button" className="intelligence-chat__speak" onClick={() => speakMessage(message.content)}>
                        Lire à voix haute
                      </button>
                    ) : null}
                    <small>{formatDate(message.created_at)}</small>
                  </article>
                )) : (
                  <div className="intelligence-chat__empty">
                    <div className="intelligence-chat__orb">E</div>
                    <h3>Votre espace de réflexion est prêt.</h3>
                    <p>Décrivez une question de gestion, un besoin administratif ou une difficulté à analyser.</p>
                  </div>
                )}
              </div>
              {replyUnavailable && <p className="intelligence-chat__notice" role="status">Aucune réponse générée. {notice || 'Réessayez avec une question sur les effectifs, les présences ou les finances.'}</p>}
              <form className="intelligence-chat__composer" onSubmit={sendMessage}>
                <textarea
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder="Écrivez votre message…"
                  maxLength={20000}
                  rows={3}
                  aria-label="Votre message"
                  disabled={creatingConversation}
                />
                <div>
                  <small>20 000 caractères maximum · Stockage confidentiel</small>
                  <div className="intelligence-chat__composer-actions">
                    <button
                      type="button"
                      className="intelligence-chat__voice"
                      onClick={toggleVoiceInput}
                      aria-pressed={voiceStatus === 'listening'}
                    >
                      {voiceStatus === 'listening' ? 'Arrêter le micro' : 'Dicter'}
                    </button>
                    <button type="submit" disabled={!draft.trim() || sending || creatingConversation}>
                      {sending ? 'Enregistrement…' : 'Envoyer'}
                    </button>
                  </div>
                </div>
                {voiceStatus === 'unsupported' ? (
                  <small role="status">La dictée vocale n’est pas prise en charge par ce navigateur.</small>
                ) : null}
                {voiceStatus === 'listening' ? (
                  <small role="status">Micro actif. Votre transcription reste dans le champ jusqu’à votre envoi.</small>
                ) : null}
              </form>
            </>
          ) : (
            <div className="intelligence-chat__empty intelligence-chat__empty--start">
              <div className="intelligence-chat__orb">E</div>
              <h2>Votre assistant {branding.platform_name}</h2>
              <p>Posez votre première question pour démarrer une conversation.</p>
              <div className="intelligence-chat__suggestions">
                {['Quel est le bilan des effectifs ?', 'Quel est le taux de présence ?', 'Quel est le bilan financier ?'].map((question) => (
                  <button key={question} type="button" onClick={() => setDraft(question)}>{question}</button>
                ))}
              </div>
              <form className="intelligence-chat__composer intelligence-chat__start-form" onSubmit={sendMessage}>
                <textarea aria-label="Votre message" placeholder="Écrivez votre message…" value={draft} maxLength={20000} rows={3} disabled={creatingConversation} onChange={(event) => setDraft(event.target.value)} />
                <button type="submit" disabled={!draft.trim() || sending || creatingConversation}>{sending ? 'Envoi…' : 'Envoyer'}</button>
              </form>
            </div>
          )}
        </section>
      </section>
    </main>
  )
}
