import { CameraControl } from './CameraControl'
import { type ChangeEvent, useEffect, useEffectEvent, useRef, useState } from 'react'
import { memo } from 'react'

import {
  AlertCircle,
  Bot,
  Boxes,
  Brain,
  CheckCircle2,
  Code2,
  Database,
  History,
  KeyRound,
  Languages,
  Mic,
  Paperclip,
  Radio,
  RefreshCw,
  Save,
  Search,
  Send,
  Settings,
  Sparkles,
  TerminalSquare,
  Trash2,
  Volume2,
  Wrench,
  Info,
  Heart,
  Folder,
  FolderOpen,
  Download,
  FileText,
  File,
} from 'lucide-react'
import bodyImage from './assets/bmo/bmo-body-cropped.png'
import appIcon from './assets/bmo/bmo-icon.png'
import faceListening from './assets/faces/listening.png'
import faceThinking from './assets/faces/thinking.png'
import faceSpeaking01 from './assets/faces/speaking-01.png'
import faceSpeaking02 from './assets/faces/speaking-02.png'
import faceSpeaking03 from './assets/faces/speaking-03.png'
import faceError from './assets/faces/error.png'
import './App.css'
import Automations from './Automations'
import Features from './Features'
import type { FeatureResult } from './Features'
import { closeChatSockets, socketChat } from './chatTransport'

type BmoState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'error'
type Panel =
  | 'Chat'
  | 'Memoria'
  | 'Historico'
  | 'Modelos'
  | 'Provedores'
  | 'Voz'
  | 'Ferramentas'
  | 'Workspace'
  | 'Skills'
  | 'Canais'
  | 'Sistema'
  | 'Configuracoes'
type Theme = 'dark' | 'soft' | 'cartoon' | 'led' | 'bmo-face' | 'treehouse' | 'night-forest'
type Language = 'pt-BR' | 'en'

type AttachmentItem = { name: string; type: string; url?: string; text?: string; size?: number }
type Message = { role: 'user' | 'bmo'; text: string; streamId?: string; attachment?: AttachmentItem; attachments?: AttachmentItem[] }
type MemoryItem = { id: string; text: string; createdAt?: number; source?: string; sections?: { facts: string[]; preferences: string[]; projects: string[]; other: string[] } }
type ProviderState = { hasKey?: boolean; maskedKey?: string; apiBase?: string; oauth?: boolean; local?: boolean; endpointHint?: string; models?: string[] }
type ProviderTestState = { ok: boolean; message: string } | null
type VoiceModel = { file: string; label: string; language: string; path: string; user?: boolean; ready?: boolean; problem?: string }
type WhisperModelChoice = 'tiny' | 'base' | 'small'
type WhisperModelOption = { id: WhisperModelChoice; label: string; file: string; path: string; exists: boolean }
type WhisperSettings = {
  gpu_enabled?: boolean
  gpu_index?: number
  model?: WhisperModelChoice
  fallback_to_cpu?: boolean
  modelPath?: string
  modelExists?: boolean
  exe?: string
  exeExists?: boolean
  models?: WhisperModelOption[]
  gpuCapable?: boolean
  gpuBackends?: Array<{ file: string; label: string }>
  runtimeMessage?: string
  lastMode?: string
  lastError?: string
}
type WhisperTestState = { ok: boolean; message: string; mode?: string; whisper?: WhisperSettings } | null
type HistorySession = {
  id: string
  title: string
  preview?: string
  createdAt?: number
  updatedAt?: number
  messages?: Message[]
}
type SettingsState = {
  app?: {
    theme?: Theme
    language?: Language
    startWithWindows?: boolean
    wakeWordEnabled?: boolean
    hotkey?: string
    chatFontScale?: number
    voice?: {
      model?: string
      enabled?: boolean
      language?: Language
    }
    userName?: string
    onboardingComplete?: boolean
  }
  nanobot?: {
    provider?: string
    model?: string
    temperature?: number
    maxTokens?: number
    contextWindowTokens?: number
    reasoningEffort?: string
  }
  providers?: Record<string, ProviderState>
  whisper?: WhisperSettings
  paths?: Record<string, string>
}
type SystemState = {
  busy?: boolean
  backend?: boolean
  nanobot?: boolean
  piper?: boolean
  whisper?: boolean
  whisperConfig?: WhisperSettings
  cpuPercent?: number | null
  memoryPercent?: number | null
  wakeword?: { enabled?: boolean; available?: boolean; dependency?: boolean; running?: boolean; eventId?: number; message?: string; model?: string }
  python?: string
  paths?: Record<string, string>
  diagnostic?: {
    provider?: { ok: boolean; name: string; model: string }
    memory?: { ok: boolean; path: string }
    tools?: { ok: boolean; count: number; names?: string[] }
    skills?: { ok: boolean; count: number }
    workspace?: { ok: boolean; path: string }
    channels?: { channels?: Array<{ id: string; label: string; enabled: boolean; configured: boolean }>; items?: Array<{ id: string; label: string; enabled: boolean; configured: boolean }> }
  }
}
type ToolItem = { id: string; label: string; description: string; enabled: boolean; status: string; native?: boolean; category?: string }
type ChannelItem = { id: string; label: string; fields: string[]; hints?: string[]; enabled: boolean; configured: boolean; status: string }
type LogsState = { logFile?: string; lines: string[] }
type SkillItem = { id: string; title: string; description: string; path: string; name?: string; status?: string }
type ReminderItem = { id: string; text: string; dueAt: number; createdAt?: number; done?: boolean; backendFired?: boolean }
type BmoNotification = { title: string; text: string; kind?: 'success' | 'error' | 'info' } | null

declare global {
  interface Window {
    bmoDesktop?: {
      getBmoToken?: () => Promise<string>
      saveFile: (options: { defaultPath: string; content: string; filters?: Array<{ name: string; extensions: string[] }> }) => Promise<{ ok: boolean; path?: string; error?: string }>
    }
  }
}
type SubagentItem = {
  id: string
  title: string
  task: string
  status: string
  progress: number
  outputFile?: string
  outputPath?: string
  result?: string | { summary?: string; message?: string; error?: string; outputPath?: string }
  error?: string
  notified?: boolean
  createdAt?: number
  updatedAt?: number
}
type TaskItem = { id: string; title: string; status: string; createdAt?: number; completedAt?: number }

const faceAtlasModules = import.meta.glob('./assets/bmo_faces/**/*.{png,jpg,jpeg,webp}', {
  eager: true,
  import: 'default',
}) as Record<string, string>

type FaceFrame = { file: string; src: string }

const faceAtlas = Object.entries(faceAtlasModules).reduce<Record<string, FaceFrame[]>>((acc, [path, src]) => {
  const match = path.match(/^\.\/assets\/bmo_faces\/([^/]+)\/(.+)$/i)
  if (!match) return acc
  const [, state, file] = match
  if (!acc[state]) {
    acc[state] = []
  }
  acc[state].push({ file, src })
  return acc
}, {})

for (const state of Object.keys(faceAtlas)) {
  faceAtlas[state].sort((left, right) => left.file.localeCompare(right.file, 'en', { numeric: true, sensitivity: 'base' }))
}

function resolveFaceFrames(state: BmoState, fallback: string[]) {
  const frames = faceAtlas[state]?.map((frame) => frame.src) ?? []
  return frames.length > 0 ? frames : fallback
}

const faceFramesByState: Record<BmoState, string[]> = {
  idle: resolveFaceFrames('idle', [faceListening]),
  listening: resolveFaceFrames('listening', [faceListening]),
  thinking: resolveFaceFrames('thinking', [faceThinking]),
  speaking: resolveFaceFrames('speaking', [faceSpeaking01, faceSpeaking02, faceSpeaking03, faceSpeaking02]),
  error: resolveFaceFrames('error', [faceError]),
}

const faceFrameDelayByState: Record<BmoState, number> = {
  idle: 500,
  listening: 500,
  thinking: 500,
  speaking: 280,
  error: 500,
}

const statusByState: Record<BmoState, string> = {
  idle: 'Aguardando Hey BMO',
  listening: 'Escutando...',
  thinking: 'Pensando...',
  speaking: 'Falando...',
  error: 'BMO encontrou um problema',
}

const navItems = [
  { label: 'Chat' as const, icon: Bot },
  { label: 'Memoria' as const, icon: Brain },
  { label: 'Historico' as const, icon: History },
  { label: 'Modelos' as const, icon: Boxes },
  { label: 'Provedores' as const, icon: KeyRound },
  { label: 'Voz' as const, icon: Volume2 },
  { label: 'Ferramentas' as const, icon: Wrench },
  { label: 'Workspace' as const, icon: FolderOpen },
  { label: 'Skills' as const, icon: Sparkles },
  { label: 'Canais' as const, icon: Radio },
  { label: 'Sistema' as const, icon: TerminalSquare },
  { label: 'Configuracoes' as const, icon: Settings },
]

const quickActions = [
  { label: 'Pesquisar', icon: Search, prompt: 'Pesquise sobre ' },
  { label: 'Criar tarefa', icon: CheckCircle2, prompt: 'Crie uma tarefa para ' },
  { label: 'Analisar', icon: Sparkles, prompt: 'Analise isto: ' },
  { label: 'Codigo', icon: Code2, prompt: 'Ajude com este codigo: ' },
]

const uiText = {
  'pt-BR': {
    subtitle: 'seu assistente de IA',
    user: 'Voce',
    inputPlaceholder: 'Digite sua mensagem para o BMO...',
    attachFile: 'Anexar arquivo',
    remove: 'Remover',
    updating: 'Atualizando...',
    languageToggle: 'Trocar idioma',
    bmoClock: 'Relogio BMO',
    memoryLabel: 'Memoria',
    networkLabel: 'Rede',
    voiceActive: 'VOZ ATIVA',
    silentMode: 'MODO SILENCIOSO',
    thinking: 'BMO esta pensando...',
    newChat: 'Nova conversa',
    searchChat: 'Buscar conversa...',
    saveModel: 'Salvar modelo',
    refresh: 'Atualizar',
    refreshVoices: 'Atualizar vozes',
    openVoicesFolder: 'Abrir pasta de vozes',
    testVoice: 'Testar voz',
    addMemory: 'Adicionar memoria...',
    statusByState: {
      idle: 'Aguardando Hey BMO',
      listening: 'Escutando...',
      thinking: 'Pensando...',
      speaking: 'Falando...',
      error: 'BMO encontrou um problema',
    },
    nav: {
      Chat: 'Chat',
      Memoria: 'Memoria',
      Historico: 'Historico',
      Modelos: 'Modelos',
      Provedores: 'Provedores',
      Voz: 'Voz',
      Ferramentas: 'Ferramentas',
      Workspace: 'Workspace',
      Skills: 'Skills',
      Canais: 'Canais',
      Sistema: 'Sistema',
      Configuracoes: 'Configuracoes',
    } satisfies Record<Panel, string>,
    quickActions,
  },
  en: {
    subtitle: 'your AI assistant',
    user: 'You',
    inputPlaceholder: 'Type your message to BMO...',
    attachFile: 'Attach file',
    remove: 'Remove',
    updating: 'Updating...',
    languageToggle: 'Switch language',
    bmoClock: 'BMO Clock',
    memoryLabel: 'Memory',
    networkLabel: 'Network',
    voiceActive: 'VOICE ACTIVE',
    silentMode: 'SILENT MODE',
    thinking: 'BMO is thinking...',
    newChat: 'New chat',
    searchChat: 'Search chats...',
    saveModel: 'Save model',
    refresh: 'Refresh',
    refreshVoices: 'Refresh voices',
    openVoicesFolder: 'Open voices folder',
    testVoice: 'Test voice',
    addMemory: 'Add memory...',
    statusByState: {
      idle: 'Waiting for Hey BMO',
      listening: 'Listening...',
      thinking: 'Thinking...',
      speaking: 'Speaking...',
      error: 'BMO found a problem',
    },
    nav: {
      Chat: 'Chat',
      Memoria: 'Memory',
      Historico: 'History',
      Modelos: 'Models',
      Provedores: 'Providers',
      Voz: 'Voice',
      Ferramentas: 'Tools',
      Workspace: 'Workspace',
      Skills: 'Skills',
      Canais: 'Channels',
      Sistema: 'System',
      Configuracoes: 'Settings',
    } satisfies Record<Panel, string>,
    quickActions: [
      { label: 'Search', icon: Search, prompt: 'Search for ' },
      { label: 'Create task', icon: CheckCircle2, prompt: 'Create a task to ' },
      { label: 'Analyze', icon: Sparkles, prompt: 'Analyze this: ' },
      { label: 'Code', icon: Code2, prompt: 'Help with this code: ' },
    ],
  },
} satisfies Record<Language, {
  subtitle: string
  user: string
  inputPlaceholder: string
  attachFile: string
  remove: string
  updating: string
  languageToggle: string
  bmoClock: string
  memoryLabel: string
  networkLabel: string
  voiceActive: string
  silentMode: string
  thinking: string
  newChat: string
  searchChat: string
  saveModel: string
  refresh: string
  refreshVoices: string
  openVoicesFolder: string
  testVoice: string
  addMemory: string
  statusByState: Record<BmoState, string>
  nav: Record<Panel, string>
  quickActions: typeof quickActions
}>

const modelOptions = [
  'nvidia/nemotron-3-ultra-550b-a55b:free',
  'openai/gpt-oss-120b:free',
  'openai/gpt-4.1-mini',
  'anthropic/claude-sonnet-4.5',
  'google/gemini-2.5-flash',
  'meta-llama/llama-3.3-70b-instruct',
]

const channelOptions = [
  'Telegram',
  'Discord',
  'Slack',
  'WhatsApp',
  'Email',
  'Matrix',
  'Signal',
  'WebSocket',
  'DingTalk',
  'Feishu',
  'QQ',
  'Microsoft Teams',
  'WeCom',
  'Weixin',
  'Mochat',
]
// toolOptions removido — dados agora vem do /api/tools/detail

// Schema completo de configuracao dos canais (sempre usado para exibir campos reais)
const channelSchemas: Record<string, { fields: string[]; hints: string[] }> = {
  telegram: { fields: ['Bot Token', 'Allow From (user IDs)', 'Group Policy (open/mention)'], hints: ['Token do BotFather', 'Deixe vazio para todos', 'open = responde todos, mention = so @'] },
  discord: { fields: ['Bot Token', 'Channel IDs (opcional)', 'Group Policy (open/mention)'], hints: ['Token do Discord Developer Portal', 'IDs separados por virgula', 'open = responde todos, mention = so @'] },
  whatsapp: { fields: ['Bridge URL', 'Bridge Token'], hints: ['ws://localhost:3001', 'Token do bridge Node.js'] },
  email: { fields: ['SMTP Server', 'SMTP Port', 'Email Address', 'Password'], hints: ['smtp.gmail.com', '587', 'seu@email.com', 'Senha do app'] },
  msteams: { fields: ['App ID', 'App Password', 'Tenant ID'], hints: ['ID do app no Azure', 'Client secret', 'ID do tenant'] },
  matrix: { fields: ['Homeserver URL', 'Access Token', 'Room ID'], hints: ['https://matrix.org', 'Token de acesso', '!room:server.org'] },
  signal: { fields: ['Phone Number', 'Signal URL'], hints: ['+5511999999999', 'http://localhost:8080'] },
  slack: { fields: ['Bot Token', 'Signing Secret', 'Channel ID'], hints: ['xoxb-...', 'Signing secret do app Slack', 'C... ID do canal'] },
  dingtalk: { fields: ['App Key', 'App Secret', 'Agent ID'], hints: ['App Key do DingTalk', 'App Secret', 'Agent ID do bot'] },
  feishu: { fields: ['App ID', 'App Secret', 'Webhook URL'], hints: ['App ID do Feishu', 'App Secret', 'URL do webhook'] },
  wecom: { fields: ['Corp ID', 'Agent ID', 'Secret'], hints: ['ID da empresa', 'ID do agente', 'Secret do agente'] },
}
const activeFetchControllers = new Set<AbortController>()
let fetchCancellationGeneration = 0

function responseError(data: Record<string, unknown>, status: number) {
  return [data.error, data.detail, data.traceId ? `traceId: ${data.traceId}` : ''].filter(Boolean).join('\n') || `Backend respondeu ${status}`
}

function abortActiveFetches() {
  closeChatSockets()
  // Impede que consultas canceladas voltem a tentar apos o fechamento da tela.
  fetchCancellationGeneration++
  for (const controller of activeFetchControllers) {
    controller.abort()
  }
  activeFetchControllers.clear()
}

// Cache do token BMO — atualizado assincronamente pelo Electron
let _bmoTokenCache = ''
let _bmoTokenPromise: Promise<string> | null = null

async function _ensureBmoToken(): Promise<string> {
  if (_bmoTokenCache) return _bmoTokenCache
  if (_bmoTokenPromise) return _bmoTokenPromise
  const pending = _resolveBmoToken()
  _bmoTokenPromise = pending
  try {
    return await pending
  } finally {
    // Nao apagar uma tentativa nova iniciada depois desta.
    if (_bmoTokenPromise === pending) _bmoTokenPromise = null
  }
}

async function _resolveBmoToken(): Promise<string> {
  const maxRetries = 50  // ~5 segundos
  for (let i = 0; i < maxRetries; i++) {
    try {
      const token = await window.bmoDesktop?.getBmoToken?.() ?? ''
      if (token) {
        _bmoTokenCache = token
        return token
      }
    } catch {
      // ignore — backend pode ainda nao ter iniciado
    }
    await new Promise(r => setTimeout(r, 100))
  }
  return ''  // Backend indisponivel: a chamada seguinte podera tentar novamente.
}

async function getBmoHeaders(): Promise<Record<string,string>> {
  const token = await _ensureBmoToken()
  if (token) return { 'X-BMO-Token': token }
  return {}
}

async function _fetchWithRetry(path: string, options: RequestInit, retries: number = 3): Promise<Response> {
  let lastError: unknown = null
  const cancellationGeneration = fetchCancellationGeneration
  const isReadOnly = !options.method || ['GET', 'HEAD', 'OPTIONS'].includes(options.method.toUpperCase())
  for (let attempt = 0; attempt < retries; attempt++) {
    if (cancellationGeneration !== fetchCancellationGeneration || options.signal?.aborted) {
      throw new DOMException('Requisicao cancelada', 'AbortError')
    }
    const controller = new AbortController()
    activeFetchControllers.add(controller)
    const timer = window.setTimeout(() => controller.abort(), 120000)
    try {
      const tokenHeaders = await getBmoHeaders()
      if (cancellationGeneration !== fetchCancellationGeneration || options.signal?.aborted || controller.signal.aborted) {
        throw new DOMException('Requisicao cancelada', 'AbortError')
      }
      // O backend exige token. Nunca enviar uma tentativa sem autenticacao.
      if (!tokenHeaders['X-BMO-Token']) {
        throw new Error('BMO ainda esta iniciando. Aguarde e tente novamente.')
      }
      const headers = new Headers(options.headers)
      headers.set('X-BMO-Token', tokenHeaders['X-BMO-Token'])
      const response = await fetch(`http://127.0.0.1:8787${path}`, { ...options, headers, signal: controller.signal })
      if (response.status === 401) {
        _bmoTokenCache = ''
        _bmoTokenPromise = null
        // Repetir somente consultas. Uma acao de escrita nunca deve ser
        // enviada duas vezes automaticamente, mesmo apos um HTTP 401.
        if (isReadOnly && attempt < retries - 1) {
          await new Promise(r => setTimeout(r, 500))
          continue
        }
      }
      return response
    } catch (error) {
      lastError = error
      // Nao repetir automaticamente POST: o servidor pode ter executado a acao
      // mesmo quando a resposta nao chegou ao aplicativo.
      if (!isReadOnly || attempt === retries - 1 || controller.signal.aborted || options.signal?.aborted || cancellationGeneration !== fetchCancellationGeneration) throw error
      await new Promise(r => setTimeout(r, 500))
    } finally {
      activeFetchControllers.delete(controller)
      window.clearTimeout(timer)
    }
  }
  throw lastError ?? new Error('Nao foi possivel conectar ao BMO.')
}

async function getJson<T>(path: string): Promise<T> {
  const response = await _fetchWithRetry(path, {})
  const data = await response.json().catch(() => ({} as Record<string, unknown>))
  if (!response.ok) throw new Error(responseError(data, response.status))
  return data as T
}

async function postJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await _fetchWithRetry(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await response.json().catch(() => ({} as Record<string, unknown>))
  if (!response.ok) throw new Error(responseError(data, response.status))
  return data as T
}

const StatusPill = memo(function StatusPill({ ok, label }: { ok?: boolean; label: string }) {
  return <span className={ok ? 'status-pill ok' : 'status-pill'}>{label}</span>
})

const NOTIFIED_SUBAGENTS_STORAGE_KEY = 'bmo-notified-subagents'

function loadNotifiedSubagents() {
  try {
    const raw = localStorage.getItem(NOTIFIED_SUBAGENTS_STORAGE_KEY)
    const ids = raw ? JSON.parse(raw) : []
    return new Set<string>(Array.isArray(ids) ? ids.filter((id) => typeof id === 'string') : [])
  } catch {
    return new Set<string>()
  }
}

function persistNotifiedSubagents(ids: Set<string>) {
  try {
    localStorage.setItem(NOTIFIED_SUBAGENTS_STORAGE_KEY, JSON.stringify([...ids].slice(-200)))
  } catch {
    // Local persistence is only a guard against duplicate notifications.
  }
}

function friendlyErrorMessage(raw: string) {
  const text = raw.toLowerCase()
  if (text.includes('no api key') || text.includes('provider none') || text.includes('chave') || text.includes('401') || text.includes('user not found')) {
    return 'Ops! Minha chavinha de acesso nao esta pronta. Cole uma chave do OpenRouter em Provedores e eu volto a conversar rapidinho.'
  }
  if (text.includes('503') || text.includes('no healthy upstream')) {
    return 'O modelo deu uma cochilada agora. Eu posso tentar de novo em alguns segundos ou voce pode escolher outro modelo.'
  }
  if (text.includes('internet') || text.includes('network') || text.includes('fetch') || text.includes('abort')) {
    return 'A internet parece ter piscado. Eu fiquei aqui segurando o controle, mas nao consegui falar com o modelo.'
  }
  if (text.includes('timeout')) {
    return 'O modelo demorou demais para responder. Vou tentar pensar mais rapido da proxima vez.'
  }
  return `Ops, eu tropecei nessa resposta. ${raw.split('\n')[0]}`
}

const EmptyPanel = memo(function EmptyPanel({ title, text }: { title: string; text: string }) {
  return (
    <div className="panel-grid">
      <section className="config-card wide">
        <h2>{title}</h2>
        <p>{text}</p>
        <span className="dev-tag">Em desenvolvimento</span>
      </section>
    </div>
  )
})

const featureRequest = (payload: Record<string, unknown>) => postJson<FeatureResult>('/api/features', payload)

function useDecoration(name: string) {
  const key = `bmo-decoration-${name}`
  const [enabled, setEnabled] = useState(() => localStorage.getItem(key) !== 'false')
  useEffect(() => {
    localStorage.setItem(key, String(enabled))
  }, [key, enabled])
  return [enabled, setEnabled] as const
}

function App() {
  const [glow, setGlow] = useDecoration('glow')
  const [particles, setParticles] = useDecoration('particles')
  const [floating, setFloating] = useDecoration('floating')
  const [ecg, setEcg] = useDecoration('ecg')
  const [collapsed, setCollapsed] = useState(false)
  const [activePanel, setActivePanel] = useState<Panel>('Chat')
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem('bmo-theme') as Theme) || 'led')
  const [voiceEnabled, setVoiceEnabled] = useState(true)
  const [voiceModel, setVoiceModel] = useState('pt_BR-faber-medium.onnx')
  const [voiceModels, setVoiceModels] = useState<VoiceModel[]>([])
  const [language, setLanguage] = useState<Language>(() => (localStorage.getItem('bmo-language') as Language) || 'pt-BR')
  const [startWithWindows, setStartWithWindows] = useState(false)
  const [hotkey, setHotkey] = useState('Ctrl+Alt+B')
  const [chatFontScale, setChatFontScale] = useState(1)
  const [bmoState, setBmoState] = useState<BmoState>('idle')
  const [status, setStatus] = useState(statusByState.idle)
  const [settings, setSettings] = useState<SettingsState>({})
  const [system, setSystem] = useState<SystemState>({})
  const [whisperGpuEnabled, setWhisperGpuEnabled] = useState(true)
  const [whisperModelChoice, setWhisperModelChoice] = useState<WhisperModelChoice>('base')
  const [testingWhisper, setTestingWhisper] = useState(false)
  const [whisperTest, setWhisperTest] = useState<WhisperTestState>(null)
  const [savingProvider, setSavingProvider] = useState(false)
  const [apiKey, setApiKey] = useState('')
  const [provider, setProvider] = useState('openrouter')
  const [apiBase, setApiBase] = useState('')
  const [model, setModel] = useState('nvidia/nemotron-3-ultra-550b-a55b:free')
  const [customModel, setCustomModel] = useState('')
  const [temperature, setTemperature] = useState(0.7)
  const [maxTokens, setMaxTokens] = useState(4096)
  const [contextWindowTokens, setContextWindowTokens] = useState(8192)
  const [reasoningEffort, setReasoningEffort] = useState('medium')
  const [memoryText, setMemoryText] = useState('')
  const [memories, setMemories] = useState<MemoryItem[]>([])
  const [history, setHistory] = useState<HistorySession[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(() => {
    const existing = localStorage.getItem('bmo-active-session-id')
    if (existing) return existing
    const created = window.crypto.randomUUID()
    localStorage.setItem('bmo-active-session-id', created)
    return created
  })
  const [historySearch, setHistorySearch] = useState('')
  const [historyExportOpen, setHistoryExportOpen] = useState(false)
  const [testingProvider, setTestingProvider] = useState(false)
  const [providerTest, setProviderTest] = useState<ProviderTestState>(null)
  const [catalogs, setCatalogs] = useState<Record<string, string[]>>({})
  useEffect(() => {
    let active = true
    if (activePanel === 'Modelos') {
      void postJson<{models:string[]}>('/api/provider/models', {provider}).then(result => {
        if (active) setCatalogs(previous => ({...previous, [provider]: result.models}))
      }).catch(() => { if (active) setStatus('Catálogo indisponível. Você pode informar o modelo manualmente.') })
    }
    return () => { active = false }
  }, [activePanel, provider])
  const [refreshing, setRefreshing] = useState(false)
  const [lastError, setLastError] = useState('')
  const [settingsLoadError, setSettingsLoadError] = useState('')
  const [logs, setLogs] = useState<LogsState>({ lines: [] })
  const [booting, setBooting] = useState(true)
  const [showOnboarding, setShowOnboarding] = useState(false)
  const [onboardingStep, setOnboardingStep] = useState(0)
  const [userName, setUserName] = useState('')
  const [tools, setTools] = useState<ToolItem[]>([])
  const [skills, setSkills] = useState<SkillItem[]>([])
  const [skillName, setSkillName] = useState('')
  const [skillDescription, setSkillDescription] = useState('')
  const [channels, setChannels] = useState<ChannelItem[]>([])
  const [channelHints, setChannelHints] = useState<Record<string, string[]>>({})
  const [channelSecrets, setChannelSecrets] = useState<Record<string, Record<string, string>>>({})
  const [dueReminder, setDueReminder] = useState<ReminderItem | null>(null)
  const [activeNotification, setActiveNotification] = useState<BmoNotification>(null)
  const [subagents, setSubagents] = useState<SubagentItem[]>([])
  type WorkspaceItem = { name: string; path: string; is_dir: boolean; size: number; modified: number; category: string }
  const [workspaceItems, setWorkspaceItems] = useState<WorkspaceItem[]>([])
  const [workspacePath, setWorkspacePath] = useState('')
  const [tasks, setTasks] = useState<TaskItem[]>([])
  const [pendingAttachments, setPendingAttachments] = useState<AttachmentItem[]>([])
  const notifiedSubagentsRef = useRef<Set<string>>(loadNotifiedSubagents())
  const messagesEndRef = useRef<HTMLDivElement | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const memoryImportRef = useRef<HTMLInputElement | null>(null)
  const inputRef = useRef<HTMLTextAreaElement | null>(null)
  const chatSendingRef = useRef(false)
  const userStoppedRef = useRef(false)
  const microphoneLock = useRef(false)
  const continuous = useRef(false)
  const wakeEvent = useRef<number | undefined>(undefined)
  const [continuousOn, setContinuousOn] = useState(false)
  useEffect(() => () => { continuous.current = false }, [])
  const startWakeConversation = useEffectEvent(() => {
    if (!microphoneLock.current && !chatSendingRef.current) void handleVoiceChat()
  })
  const wakeId = system.wakeword?.eventId
  const wakeEnabled = system.wakeword?.enabled
  useEffect(() => {
    if (wakeId === undefined) return
    const previous = wakeEvent.current
    wakeEvent.current = wakeId
    if (wakeEnabled && previous !== undefined && wakeId > previous) startWakeConversation()
  }, [wakeId, wakeEnabled])
  const [microphoneBusy, setMicrophoneBusy] = useState(false)
  const [microphoneResult, setMicrophoneResult] = useState('')
  const startupSoundPlayedRef = useRef(false)
  const mountedRef = useRef(false)
  const subagentsHydratedRef = useRef(false)
  const [messages, setMessages] = useState<Message[]>([
    { role: 'bmo', text: 'Ola! Eu sou o BMO. Como posso te ajudar hoje?' },
  ])
  const [faceFrameIndex, setFaceFrameIndex] = useState(0)
  /* Estados para sincronizacao boca-audio */
  const [bocaAudioDurationMs, setBocaAudioDurationMs] = useState(0)
  const [bocaAudioStarted, setBocaAudioStarted] = useState(0)
  const ui = uiText[language]
  const statusLabels = ui.statusByState
  const panelTitle = (panel: Panel) => ui.nav[panel] || panel

  function rememberActiveSession(id: string | null) {
    setActiveSessionId(id)
    if (id) {
      localStorage.setItem('bmo-active-session-id', id)
    } else {
      localStorage.removeItem('bmo-active-session-id')
    }
  }

  const faceFrames = faceFramesByState[bmoState] ?? faceFramesByState.idle
  const faceImage = faceFrames[faceFrameIndex % faceFrames.length] ?? faceFramesByState.idle[0]

  useEffect(() => {
    mountedRef.current = true
    void refreshAll()
    return () => {
      mountedRef.current = false
      abortActiveFetches()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    localStorage.setItem('bmo-theme', theme)
    document.documentElement.dataset.theme = theme
  }, [theme])

  useEffect(() => {
    document.documentElement.style.setProperty('--chat-font-scale', String(chatFontScale))
  }, [chatFontScale])

  useEffect(() => {
    const systemTimer = window.setInterval(() => {
      void refreshSystem()
    }, 5000)
    const reminderTimer = window.setInterval(() => {
      void checkDueReminders()
    }, 15000)
    const subagentTimer = window.setInterval(() => {
      void refreshSubagents()
    }, 30000)
    return () => {
      window.clearInterval(systemTimer)
      window.clearInterval(reminderTimer)
      window.clearInterval(subagentTimer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setFaceFrameIndex(0))
    return () => window.cancelAnimationFrame(frame)
  }, [bmoState])

  useEffect(() => {
    if (faceFrames.length <= 1) {
      return
    }
    if (bmoState === 'speaking' && bocaAudioDurationMs > 0) {
      // Sincronizado com duracao real do audio
      // Cada ciclo de frames = faceFrames.length * frameDelay
      const framesPerCycle = faceFrames.length
      // Queremos que a animacao complete ~2 ciclos durante o audio
      const cycles = 2
      const totalFrames = framesPerCycle * cycles
      const frameDelay = Math.max(40, Math.floor(bocaAudioDurationMs / totalFrames))
      const startedAt = bocaAudioStarted || Date.now()
      const timer = window.setInterval(() => {
        setFaceFrameIndex((frame) => {
          const elapsed = Date.now() - startedAt
          if (elapsed >= bocaAudioDurationMs) {
            return 0 // volta ao frame inicial
          }
          return (frame + 1) % framesPerCycle
        })
      }, frameDelay)
      return () => window.clearInterval(timer)
    }
    const delay = faceFrameDelayByState[bmoState] ?? 500
    const timer = window.setInterval(() => {
      setFaceFrameIndex((frame) => {
        return (frame + 1) % faceFrames.length
      })
    }, delay)
    return () => window.clearInterval(timer)
  }, [bmoState, faceFrames.length, bocaAudioDurationMs, bocaAudioStarted])

  function markExistingFinishedSubagentsSeen(items: SubagentItem[]) {
    let changed = false
    for (const agent of items) {
      const finished = agent.status === 'concluido' || agent.status === 'erro'
      if (!finished || !agent.id) continue
      if (!notifiedSubagentsRef.current.has(agent.id)) {
        notifiedSubagentsRef.current.add(agent.id)
        changed = true
      }
      if (!agent.notified) {
        void postJson('/api/subagents', { action: 'mark_notified', id: agent.id })
      }
    }
    if (changed) persistNotifiedSubagents(notifiedSubagentsRef.current)
  }

  async function refreshAll() {
    setRefreshing(true)
    try {
      const routeErrors: string[] = []
      async function loadRoute<T>(route: string, fallback: T): Promise<T> {
        try {
          return await getJson<T>(route)
        } catch (error) {
          const detail = error instanceof Error ? error.message : 'erro desconhecido'
          routeErrors.push(`${route}: ${detail}`)
          return fallback
        }
      }
      const [settingsData, systemData, memoryData, historyData, logsData, toolsData, toolsDetailData, channelsData, voicesData, skillsData, subagentsData, tasksData, workspaceData] = await Promise.all([
        loadRoute<SettingsState>('/api/settings', settings),
        loadRoute<SystemState>('/api/system', system),
        loadRoute<{ items: MemoryItem[] }>('/api/memory', { items: memories }),
        loadRoute<{ sessions: HistorySession[] }>('/api/history', { sessions: history }),
        loadRoute<LogsState>('/api/logs', logs),
        loadRoute<{ tools: ToolItem[] }>('/api/tools', { tools }),
        loadRoute<{ tools: ToolItem[]; count: number }>('/api/tools/detail', { tools: [], count: 0 }),
        loadRoute<{ channels: ChannelItem[] }>('/api/channels', { channels }),
        loadRoute<{ voices: VoiceModel[]; selected?: string }>('/api/voices', { voices: voiceModels }),
        loadRoute<{ skills: SkillItem[] }>('/api/skills', { skills }),
        loadRoute<{ items: SubagentItem[]; busy?: boolean }>('/api/subagents', { items: subagents }),
        loadRoute<{ items: TaskItem[] }>('/api/tasks', { items: tasks }),
        loadRoute<{ items: WorkspaceItem[]; path: string }>('/api/workspace', { items: workspaceItems, path: workspacePath }),
      ])
      if (!mountedRef.current) return
      const settingsRouteError = routeErrors.find((error) => error.startsWith('/api/settings:'))
      setSettingsLoadError(settingsRouteError ? 'Não foi possível carregar os provedores do Nanobot. Tente novamente.' : '')
      setSettings(settingsData)
      if (!systemData.busy) setSystem(systemData)
      setMemories(memoryData.items || [])
      const loadedHistory = historyData.sessions || []
      setHistory(loadedHistory)
      // Usar dados detalhados (com categoria) se disponiveis
      if (toolsDetailData?.tools?.length) {
        setTools(toolsDetailData.tools)
      }
      const storedSessionId = localStorage.getItem('bmo-active-session-id')
      const restoredSession =
        (storedSessionId && loadedHistory.find((session) => session.id === storedSessionId)) ||
        (activeSessionId && loadedHistory.find((session) => session.id === activeSessionId)) ||
        null
      const canRestoreMessages =
        messages.length === 1 &&
        messages[0]?.role === 'bmo' &&
        (messages[0]?.text.includes('Ola!') || messages[0]?.text.includes('Olá!') || messages[0]?.text.includes('Nova conversa'))
      if (restoredSession && canRestoreMessages) {
        rememberActiveSession(restoredSession.id)
        setMessages(restoredSession.messages?.length ? restoredSession.messages : [{ role: 'bmo', text: 'Conversa reaberta.' }])
      }
      setLogs(logsData)
      if (!toolsDetailData?.tools?.length) {
        setTools(toolsData.tools || [])
      }
      setChannels(channelsData.channels || [])
      // Extrair hints dos canais (back-end fornece hints ou vazio)
      const hintsMap: Record<string, string[]> = {}
      for (const ch of channelsData.channels || []) {
        if (ch.hints) hintsMap[ch.id] = ch.hints
      }
      setChannelHints(hintsMap)
      setVoiceModels(voicesData.voices || [])
      setSkills(skillsData.skills || [])
      if (workspaceData?.items) {
        setWorkspaceItems(workspaceData.items)
        setWorkspacePath(workspaceData.path || '')
      }
      if (!subagentsData.busy) {
        const initialSubagents = subagentsData.items || []
        setSubagents(initialSubagents)
        markExistingFinishedSubagentsSeen(initialSubagents)
        subagentsHydratedRef.current = true
      }
      setTasks(tasksData.items || [])
      setLastError(routeErrors.length ? `Alguns paineis nao puderam ser atualizados. ${routeErrors.join(' | ')}` : '')
      if (!settingsRouteError) {
        if (settingsData.nanobot?.provider) setProvider(settingsData.nanobot.provider)
        if (settingsData.nanobot?.model) {
          setModel(settingsData.nanobot.model)
          setCustomModel(settingsData.nanobot.model)
        }
        if (typeof settingsData.nanobot?.temperature === 'number') setTemperature(settingsData.nanobot.temperature)
        if (typeof settingsData.nanobot?.maxTokens === 'number') setMaxTokens(settingsData.nanobot.maxTokens)
        if (typeof settingsData.nanobot?.contextWindowTokens === 'number') setContextWindowTokens(settingsData.nanobot.contextWindowTokens)
        if (settingsData.nanobot?.reasoningEffort) setReasoningEffort(settingsData.nanobot.reasoningEffort)
        if (settingsData.app?.voice?.model) setVoiceModel(settingsData.app.voice.model)
        if (typeof settingsData.app?.voice?.enabled === 'boolean') setVoiceEnabled(settingsData.app.voice.enabled)
        if (settingsData.app?.language) setLanguage(settingsData.app.language)
        if (typeof settingsData.app?.startWithWindows === 'boolean') setStartWithWindows(settingsData.app.startWithWindows)
        if (settingsData.app?.hotkey) setHotkey(settingsData.app.hotkey)
      }
      if (typeof settingsData.app?.chatFontScale === 'number') setChatFontScale(settingsData.app.chatFontScale)
      if (settingsData.app?.theme && ['cartoon', 'dark', 'soft', 'led', 'bmo-face', 'treehouse', 'night-forest'].includes(settingsData.app.theme)) setTheme(settingsData.app.theme)
      if (settingsData.app?.userName) setUserName(settingsData.app.userName)
      if (typeof settingsData.whisper?.gpu_enabled === 'boolean') setWhisperGpuEnabled(settingsData.whisper.gpu_enabled)
      if (settingsData.whisper?.model && ['tiny', 'base', 'small'].includes(settingsData.whisper.model)) setWhisperModelChoice(settingsData.whisper.model)
      if (!settingsRouteError && !settingsData.app?.onboardingComplete) setShowOnboarding(true)
      const selectedProvider = settingsData.nanobot?.provider || provider
      setApiBase(settingsData.providers?.[selectedProvider]?.apiBase || '')
    } catch (error) {
      if (!mountedRef.current) return
      const message = error instanceof Error ? error.message : 'Falha ao carregar configuracoes'
      setLastError(message)
      setStatus(message)
    } finally {
      if (mountedRef.current) {
        setRefreshing(false)
        setBooting(false)
        if (!startupSoundPlayedRef.current) {
          startupSoundPlayedRef.current = true
          window.setTimeout(() => void playUiSound('startup'), 350)
        }
      }
    }
  }

  function setStateWithStatus(state: BmoState, customStatus?: string) {
    setBmoState(state)
    setStatus(customStatus || statusLabels[state])
  }

  function appendInput(text: string) {
    const field = inputRef.current
    if (!field) return
    const start = field.selectionStart ?? field.value.length
    const end = field.selectionEnd ?? field.value.length
    field.value = `${field.value.slice(0, start)}${text}${field.value.slice(end)}`
    const next = start + text.length
    field.focus()
    field.setSelectionRange(next, next)
  }

  function clearInput() {
    if (inputRef.current) inputRef.current.value = ''
  }

  function defaultVoiceForLanguage(nextLanguage: Language) {
    const voices = voiceModels.length ? voiceModels : [{ file: 'pt_BR-faber-medium.onnx', label: '', language: 'pt-BR', path: '' }]
    const wanted = nextLanguage === 'en'
      ? voices.find((voice) => voice.file.toLowerCase().startsWith('en_') || voice.language.toLowerCase().startsWith('en'))
      : voices.find((voice) => voice.language === 'pt-BR' || voice.file.toLowerCase().startsWith('pt'))
    return wanted?.file || (nextLanguage === 'en' ? 'en_GB-semaine-medium.onnx' : 'pt_BR-faber-medium.onnx')
  }

  async function saveAppPreferences(next: Partial<NonNullable<SettingsState['app']>>) {
    const data = await postJson<SettingsState>('/api/settings', { app: next })
    setSettings(data)
    return data
  }

  async function saveWhisperSettings(next: Partial<WhisperSettings>) {
    const payload: WhisperSettings = {
      gpu_enabled: whisperGpuEnabled,
      gpu_index: settings.whisper?.gpu_index ?? 0,
      model: whisperModelChoice,
      fallback_to_cpu: settings.whisper?.fallback_to_cpu ?? true,
      ...next,
    }
    const data = await postJson<SettingsState>('/api/settings', { whisper: payload })
    setSettings(data)
    if (typeof data.whisper?.gpu_enabled === 'boolean') setWhisperGpuEnabled(data.whisper.gpu_enabled)
    if (data.whisper?.model) setWhisperModelChoice(data.whisper.model)
    setStatus('Configuracao do Whisper salva')
    return data
  }

  async function testWhisperRuntime() {
    setTestingWhisper(true)
    setWhisperTest(null)
    try {
      const data = await postJson<NonNullable<WhisperTestState>>('/api/whisper/test', {})
      setWhisperTest(data)
      if (data.whisper) {
        setSettings((current) => ({ ...current, whisper: data.whisper }))
        setSystem((current) => ({ ...current, whisper: data.ok, whisperConfig: data.whisper }))
      }
      setStatus(data.message)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Falha ao testar Whisper.'
      setWhisperTest({ ok: false, message })
      setStatus(message.split('\n')[0])
    } finally {
      setTestingWhisper(false)
    }
  }

  async function playUiSound(type: 'startup' | 'thinking' | 'ack') {
    try {
      await postJson('/api/sound', { type, language })
    } catch {
      // Sound feedback is optional; the app should stay quiet instead of failing.
    }
  }

  async function speak(reply: string): Promise<number> {
    // Retorna duracao estimada em ms, 0 se falhou/desabilitado
    if (!voiceEnabled) return 0
    setStateWithStatus('speaking')
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 240000)
    activeFetchControllers.add(controller)
    let durationMs = 0
    try {
      await new Promise((resolve) => window.requestAnimationFrame(resolve))
      // Divide texto longo em chunks para evitar timeout e sobrecarga do TTS
      const MAX_CHUNK_LENGTH = 800
      if (reply.length <= MAX_CHUNK_LENGTH) {
        const result = await postJson<{ ok: boolean; durationMs?: number }>('/api/speak', { text: reply, voice: voiceModel })
        if (result.durationMs) {
          durationMs = result.durationMs
          _syncBoca(durationMs)
          await new Promise(resolve => window.setTimeout(resolve, durationMs))
        }
      } else {
        const chunks: string[] = []
        for (let i = 0; i < reply.length; i += MAX_CHUNK_LENGTH) {
          const chunk = reply.slice(i, i + MAX_CHUNK_LENGTH)
          const breakAt = Math.max(chunk.lastIndexOf('\n'), chunk.lastIndexOf('. '), chunk.lastIndexOf('! '), chunk.lastIndexOf('? '))
          if (breakAt > 0 && i + breakAt < reply.length) {
            chunks.push(reply.slice(i, i + breakAt + 1))
            i += breakAt - MAX_CHUNK_LENGTH
          } else {
            chunks.push(chunk)
          }
        }
        for (const chunk of chunks) {
          if (controller.signal.aborted) break
          const result = await postJson<{ ok: boolean; durationMs?: number }>('/api/speak', { text: chunk, voice: voiceModel })
          if (result.durationMs) {
            durationMs += result.durationMs
            _syncBoca(result.durationMs)
            await new Promise(resolve => window.setTimeout(resolve, result.durationMs))
          }
        }
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : 'A voz falhou agora.'
      setLastError(message)
    } finally {
      activeFetchControllers.delete(controller)
      window.clearTimeout(timer)
      _syncBoca(0) // Garante que animacao para mesmo se o promise terminar
      setStateWithStatus('idle')
    }
    return durationMs
  }

  function _syncBoca(durationMs: number) {
    setBocaAudioDurationMs(durationMs)
    setBocaAudioStarted(durationMs > 0 ? Date.now() : 0)
  }

  async function handleCommand(command: string): Promise<boolean> {
    const normalized = command.trim().toLowerCase()

    if (normalized === 'testar voz' || normalized === 'teste de voz') {
      const reply = 'Teste de voz do BMO funcionando.'
      setMessages((current) => [...current, { role: 'bmo', text: reply }])
      await speak(reply)
      return true
    }

    if (normalized === 'testar lembrete em 10 segundos' || normalized === 'teste lembrete em 10 segundos') {
      const text = 'teste de lembrete do BMO'
      await postJson('/api/reminders', { action: 'create', text, dueAt: Math.floor(Date.now() / 1000) + 10 })
      setMessages((current) => [...current, { role: 'bmo', text: 'Combinado. Vou testar um lembrete em 10 segundos.' }])
      setStateWithStatus('idle', 'Lembrete de teste criado')
      return true
    }

    if (!normalized.startsWith('/')) return false
    if (normalized.startsWith('/goal ') || normalized === '/stop' || normalized.startsWith('/dream')) return false

    if (normalized === '/status') {
      const data = await getJson<SystemState>('/api/system')
      if (data.busy) {
        const reply = 'BMO esta terminando uma conversa agora. Ja volto com o status.'
        setMessages((current) => [...current, { role: 'bmo', text: reply }])
        return true
      }
      setSystem(data)
      const reply = `Status: BMO ${data.backend ? 'online' : 'offline'}, voz ${data.piper ? 'online' : 'offline'}, microfone ${data.whisper ? 'online' : 'offline'}.`
      setMessages((current) => [...current, { role: 'bmo', text: reply }])
      setStateWithStatus('idle', reply)
      return true
    }

    if (normalized === '/restart') {
      setStateWithStatus('thinking', 'Reiniciando BMO...')
      await postJson('/api/service/restart', {})
      await refreshAll()
      setMessages((current) => [...current, { role: 'bmo', text: 'Pronto, reiniciei meus servicos internos.' }])
      setStateWithStatus('idle')
      return true
    }

    if (normalized === '/history') {
      const data = await getJson<{ sessions: HistorySession[] }>('/api/history')
      setHistory(data.sessions || [])
      const top = (data.sessions || []).slice(0, 5)
      const reply = top.length
        ? `Ultimas conversas:\n${top.map((session) => `- ${session.title}`).join('\n')}`
        : 'Ainda nao tenho conversas antigas salvas.'
      setMessages((current) => [...current, { role: 'bmo', text: reply }])
      setStateWithStatus('idle')
      return true
    }

    if (normalized.startsWith('/lembrar ') || normalized.startsWith('/remind ')) {
      const raw = command.replace(/^\/(lembrar|remind)\s+/i, '').trim()
      const match = raw.match(/^(\d+)\s*(min|minutos|m|h|horas)?\s+(.+)$/i)
      if (!match) {
        setMessages((current) => [...current, { role: 'bmo', text: 'Me diga assim: /lembrar 10min beber agua' }])
        return true
      }
      const amount = Number(match[1])
      const unit = (match[2] || 'min').toLowerCase()
      const text = match[3].trim()
      const seconds = unit.startsWith('h') ? amount * 3600 : amount * 60
      await postJson('/api/reminders', { action: 'create', text, dueAt: Math.floor(Date.now() / 1000) + seconds })
      setMessages((current) => [...current, { role: 'bmo', text: `Combinado. Eu vou te lembrar: ${text}` }])
      setStateWithStatus('idle', 'Lembrete criado')
      return true
    }

    setMessages((current) => [...current, { role: 'bmo', text: 'Comando desconhecido. Tente /status, /restart, /history ou /lembrar 10min beber agua.' }])
    setStateWithStatus('idle')
    return true
  }

  async function handleSend(customText?: string) {
    if (chatSendingRef.current) return
    const text = (customText ?? inputRef.current?.value ?? '').trim()
    if (!text && !pendingAttachments.length) return
    chatSendingRef.current = true
    userStoppedRef.current = false
    clearInput()
    const outgoingText = text || `Arquivos anexados: ${pendingAttachments.map((item) => item.name).join(', ')}`
    const outgoingAttachments = pendingAttachments
    setPendingAttachments([])
    setMessages((current) => [...current, { role: 'user', text: outgoingText, attachments: outgoingAttachments }])
    try {
      if (await handleCommand(outgoingText)) { chatSendingRef.current = false; return }
    } catch (error) {
      chatSendingRef.current = false
      setLastError(error instanceof Error ? error.message : 'Nao foi possivel executar o comando.')
      return
    }
    setStateWithStatus('thinking')
    void playUiSound('thinking')
    try {
      const payload = {
        message: outgoingText,
        sessionId: activeSessionId,
        language,
        voice: voiceModel,
        attachments: outgoingAttachments.map((attachment) => ({
          name: attachment.name,
          type: attachment.type,
          size: attachment.size,
          url: attachment.url,
          text: attachment.text,
        })),
      }
      const transport = await getJson<{ websocket: string | null }>('/api/transport')
      const token = transport.websocket ? await _ensureBmoToken() : ''
      if (userStoppedRef.current) throw new Error('Conversa interrompida.')
      let receivedDelta = false
      const streamId = window.crypto.randomUUID()
      let partial = ''
      type Reply = { reply: string; sessionId?: string; subagent?: SubagentItem; task?: TaskItem }
      const data = transport.websocket
        ? await socketChat<Reply>(transport.websocket, token, payload, text => {
          partial += text
          if (!receivedDelta) {
            receivedDelta = true
            setMessages(current => [...current, { role: 'bmo', text: partial, streamId }])
          } else {
            setMessages(current => current.map(item => item.streamId === streamId ? { ...item, text: partial } : item))
          }
        })
        : await postJson<Reply>('/api/chat', payload)
      if (data.sessionId) rememberActiveSession(data.sessionId)
      const reply = data.reply || 'Eu fiquei sem resposta por um instante. Pode tentar de novo?'
      if (receivedDelta) setMessages(current => current.map(item => item.streamId === streamId ? { ...item, text: reply } : item))
      else setMessages(current => [...current, { role: 'bmo', text: reply }])
      if (data.subagent) {
        setSubagents((current) => [data.subagent as SubagentItem, ...current])
        setStateWithStatus('idle', 'Subagente trabalhando')
      }
      if (data.task) {
        setTasks((current) => [data.task as TaskItem, ...current])
        setStateWithStatus('idle', 'Tarefa criada')
      }
      void refreshHistory()
      // Speak em paralelo — nao bloqueia o estado idle
      await speak(reply)
      setStateWithStatus('idle')
    } catch (error) {
      if (userStoppedRef.current) { setStateWithStatus('idle', 'Conversa interrompida'); return }
      const raw = error instanceof Error ? error.message : 'Backend indisponivel'
      const message = friendlyErrorMessage(raw)
      setLastError(message)
      setMessages((current) => [
        ...current,
        { role: 'bmo', text: message },
      ])
      setStateWithStatus('error', message.split('\n')[0])
    } finally {
      chatSendingRef.current = false
    }
  }

  async function handleVoiceChat(testOnly = false) {
    if (microphoneLock.current) return
    microphoneLock.current = true
    if (!testOnly) { continuous.current = true; setContinuousOn(true) }
    setMicrophoneBusy(true)
    setMicrophoneResult('')
    setStateWithStatus('listening', language === 'en' ? 'BMO is listening in English...' : 'BMO esta ouvindo em pt-BR...')
    void playUiSound('thinking')
    try {
      if (testOnly) {
        const data = await postJson<{ ok: boolean; transcript: string; error?: string }>('/api/listen', { seconds: 5 })
        if (!data.ok) throw new Error(data.error || 'Falha no teste do microfone.')
        setMicrophoneResult(data.transcript || 'Nenhuma fala detectada.')
        setStateWithStatus('idle')
        return
      }
      do {
      setStateWithStatus('listening')
      const data = await postJson<{ ok?: boolean; error?: string; transcript: string; reply: string; sessionId?: string }>('/api/voice-chat', {
        seconds: 12,
        speak: false,
        sessionId: activeSessionId,
        language,
        voice: voiceModel,
      })
      if (!continuous.current) break
      if (data.ok === false && data.error === 'Nenhuma fala detectada.') continue
      if (data.ok === false) throw new Error(data.error || 'Falha na conversa por voz.')
      if (data.sessionId) rememberActiveSession(data.sessionId)
      setMessages((current) => [
        ...current,
        { role: 'user', text: data.transcript },
        { role: 'bmo', text: data.reply },
      ])
      void refreshHistory()
      await speak(data.reply)
      } while (continuous.current)
      setStateWithStatus('idle')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Nao consegui ouvir agora.'
      setLastError(message)
      if (testOnly) setMicrophoneResult(message)
      else setMessages((current) => [
        ...current,
        { role: 'bmo', text: message },
      ])
      setStateWithStatus('error', message.split('\n')[0])
    } finally {
      microphoneLock.current = false
      continuous.current = false
      setContinuousOn(false)
      setMicrophoneBusy(false)
    }
  }

  async function saveModel() {
    try {
      const selectedModel = customModel.trim() || model
      const data = await postJson<SettingsState>('/api/settings', {
        nanobot: {
          provider,
          model: selectedModel,
          temperature,
          maxTokens,
          contextWindowTokens,
          reasoningEffort,
        },
      })
      await postJson('/api/service/restart', {})
      setSettings(data)
      setModel(selectedModel)
      setCustomModel(selectedModel)
      setStatus('Modelo salvo')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Nao consegui salvar o modelo.'
      setLastError(message)
      setStatus(message.split('\n')[0])
    }
  }

  async function saveProviderSettings(options: { silent?: boolean } = {}) {
    setSavingProvider(true)
    try {
      const cleanApiKey = apiKey.trim()
      const providerPayload: { apiKey?: string; apiBase?: string } = { apiBase: apiBase.trim() }
      if (cleanApiKey) providerPayload.apiKey = cleanApiKey
      const data = await postJson<SettingsState>('/api/settings', {
        nanobot: { provider, model: customModel.trim() || model },
        providers: { [provider]: providerPayload },
      })
      setSettings(data)
      if (cleanApiKey) setApiKey('')
      if (!options.silent) {
        setProviderTest({ ok: true, message: 'Provedor salvo e sincronizado com o BMO.' })
        setStatus('Provedor salvo')
      }
      return data
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Nao consegui salvar o provedor.'
      setLastError(message)
      setProviderTest({ ok: false, message })
      setStateWithStatus('error', message)
      if (options.silent) throw error
    } finally {
      setSavingProvider(false)
    }
  }
  async function changeTheme(next: Theme) {
    setTheme(next)
    try {
      const data = await postJson<SettingsState>('/api/settings', { app: { theme: next } })
      setSettings(data)
      setStatus('Tema salvo')
    } catch {
      setStatus('Tema aplicado localmente')
    }
  }

  async function changeLanguage(next: Language) {
    const nextVoice = defaultVoiceForLanguage(next)
    setLanguage(next)
    setVoiceModel(nextVoice)
    localStorage.setItem('bmo-language', next)
    try {
      await saveAppPreferences({ language: next, voice: { model: nextVoice, language: next, enabled: voiceEnabled } })
      setStatus(next === 'en' ? 'Language saved' : 'Idioma salvo')
    } catch (error) {
      setLastError(error instanceof Error ? error.message : 'Nao consegui salvar o idioma.')
    }
  }

  async function changeVoiceModel(next: string) {
    setVoiceModel(next)
    try {
      await saveAppPreferences({ voice: { model: next, language, enabled: voiceEnabled } })
    } catch {
      setStatus('Voz selecionada localmente')
    }
  }

  async function changeVoiceEnabled(enabled: boolean) {
    setVoiceEnabled(enabled)
    try {
      await saveAppPreferences({ voice: { model: voiceModel, language, enabled } })
    } catch {
      setStatus(enabled ? 'Voz ativada localmente' : 'Modo silencioso local')
    }
  }

  async function changeFontScale(value: number) {
    const normalized = Math.max(0.85, Math.min(value, 1.35))
    setChatFontScale(normalized)
    try {
      await saveAppPreferences({ chatFontScale: normalized })
    } catch {
      setStatus('Tamanho do texto aplicado localmente')
    }
  }

  async function testProvider() {
    setTestingProvider(true)
    setProviderTest(null)
    setStateWithStatus('thinking', `Testando conexao ${provider}...`)
    try {
      const cleanApiKey = apiKey.trim()
      const data = await postJson<{ ok: boolean; message: string }>('/api/provider/test', {
        provider,
        model: customModel.trim() || model,
        apiKey: cleanApiKey,
        apiBase: apiBase.trim(),
      })
      if (data.ok && cleanApiKey) {
        await saveProviderSettings({ silent: true })
        setProviderTest({ ok: true, message: `${data.message} Chave salva.` })
        setStatus('Conexao OK e chave salva')
      } else {
        setProviderTest(data)
        setStatus(data.message)
        await refreshAll()
      }
      setStateWithStatus(data.ok ? 'idle' : 'error')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Falha ao testar conexao'
      setLastError(message)
      setProviderTest({ ok: false, message })
      setStateWithStatus('error', message)
    } finally {
      setTestingProvider(false)
    }
  }
  async function addMemory() {
    const data = await postJson<{ items: MemoryItem[] }>('/api/memory', { action: 'add', text: memoryText })
    setMemories(data.items)
    setMemoryText('')
  }

  async function deleteMemory(id: string) {
    const data = await postJson<{ items: MemoryItem[] }>('/api/memory', { action: 'delete', id })
    setMemories(data.items)
  }

  async function clearMemory() {
    const data = await postJson<{ items: MemoryItem[] }>('/api/memory', { action: 'clear' })
    setMemories(data.items)
    setStatus('Memoria limpa')
  }

  async function exportMemory() {
    const data = await postJson<{ items: MemoryItem[]; path?: string }>('/api/memory', { action: 'export' })
    setMemories(data.items || [])
    setStatus(data.path ? `Backup salvo em ${data.path}` : 'Backup de memoria exportado')
  }

  async function importMemory(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    try {
      const payload = JSON.parse(await file.text())
      const data = await postJson<{ items: MemoryItem[] }>('/api/memory', { action: 'import', ...payload })
      setMemories(data.items || [])
      setStatus('Memoria importada')
    } catch {
      setStatus('Nao consegui importar esse backup.')
    } finally {
      event.target.value = ''
    }
  }

  async function openFolder(target: 'memory' | 'voices' | 'config' | 'appData' | 'workspace') {
    await postJson('/api/open-folder', { target })
  }

  async function handleAttachFile(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files || [])
    if (!files.length) return
    try {
      const newAttachments: AttachmentItem[] = []
      const textParts: string[] = []
      const readAsDataUrl = (file: File) =>
        new Promise<string>((resolve, reject) => {
          const reader = new FileReader()
          reader.onload = () => resolve(String(reader.result || ''))
          reader.onerror = () => reject(reader.error)
          reader.readAsDataURL(file)
        })
      for (const file of files) {
        const isTextLike =
          file.type.startsWith('text/') ||
          /\.(txt|md|json|csv|log|py|js|ts|tsx|html|css|xml|yaml|yml|pdf|docx)$/i.test(file.name)
        if (file.type.startsWith('image/')) {
          const imageUrl = await readAsDataUrl(file)
          newAttachments.push({ name: file.name, type: file.type || 'imagem', url: imageUrl, size: file.size })
        } else if (isTextLike && !/\.(pdf|docx)$/i.test(file.name)) {
          const text = await file.text()
          textParts.push(`Arquivo anexado: ${file.name}\n\n${text.slice(0, 12000)}`)
          newAttachments.push({ name: file.name, type: file.type || 'documento', text: text.slice(0, 12000), size: file.size })
        } else {
          const attachment: AttachmentItem = { name: file.name, type: file.type || 'arquivo', size: file.size }
          if (file.size <= 4 * 1024 * 1024) {
            attachment.url = await readAsDataUrl(file)
          }
          newAttachments.push(attachment)
        }
      }
      setPendingAttachments((current) => [...current, ...newAttachments])
      const summary = `Anexei ${files.length} arquivo(s): ${files.map((file) => file.name).join(', ')}.`
      const textBlock = textParts.join('\n\n')
      appendInput(`${inputRef.current?.value ? '\n\n' : ''}${summary}${textBlock ? `\n\n${textBlock}` : ''}`)
      setStatus(`${files.length} arquivo(s) anexado(s)`)
    } catch {
      setStatus('Nao consegui ler um dos arquivos.')
    } finally {
      event.target.value = ''
    }
  }

  async function finishOnboarding() {
    const cleanName = userName.trim()
    const data = await postJson<SettingsState>('/api/settings', {
      app: { userName: cleanName, onboardingComplete: true },
    })
    setSettings(data)
    setShowOnboarding(false)
    if (cleanName) {
      setMessages([{ role: 'bmo', text: `Prazer, ${cleanName}! Eu sou o BMO. Vamos fazer coisas legais juntos.` }])
    }
  }

  async function refreshHistory() {
    const data = await getJson<{ sessions: HistorySession[] }>('/api/history')
    setHistory(data.sessions || [])
  }

  function openSession(session: HistorySession) {
    rememberActiveSession(session.id)
    setMessages(session.messages?.length ? session.messages : [{ role: 'bmo', text: 'Conversa aberta.' }])
    setActivePanel('Chat')
  }

  function newSession() {
    rememberActiveSession(window.crypto.randomUUID())
      setMessages([{ role: 'bmo', text: 'Nova conversa pronta. O que vamos resolver?' }])
    setActivePanel('Chat')
  }

  async function deleteSession(id: string) {
    const data = await postJson<{ sessions: HistorySession[] }>('/api/history', { action: 'delete', id })
    setHistory(data.sessions || [])
    if (activeSessionId === id) newSession()
  }

  async function exportHistory(format: 'txt' | 'json' | 'md') {
    setHistoryExportOpen(false)
    const data = await postJson<{ ok: boolean; filename: string; content: string; mime: string; format: string }>('/api/history/export', {
      sessionId: null,
      format,
    })
    const extension = data.format === 'md' ? 'md' : data.format === 'json' ? 'json' : 'txt'
    const filters = [{ name: data.format === 'md' ? 'Markdown' : data.format.toUpperCase(), extensions: [extension] }]
    if (window.bmoDesktop?.saveFile) {
      const result = await window.bmoDesktop.saveFile({ defaultPath: data.filename, content: data.content, filters })
      if (result.ok) {
        setStatus(`Historico exportado: ${result.path || data.filename}`)
      } else if (result.error) {
        setStatus(result.error)
      }
      return
    }
    const blob = new Blob([data.content], { type: data.mime || 'text/plain' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = data.filename
    link.click()
    URL.revokeObjectURL(url)
    setStatus(`Historico exportado: ${data.filename}`)
  }

  async function completeReminder() {
    if (!dueReminder) return
    await postJson('/api/reminders', { action: 'complete', id: dueReminder.id })
    setDueReminder(null)
    setStatus('Lembrete concluido')
  }

  async function snoozeReminder(minutes = 10) {
    if (!dueReminder) return
    await postJson('/api/reminders', { action: 'snooze', id: dueReminder.id, minutes })
    setDueReminder(null)
    setStatus(`Lembrete adiado por ${minutes} minutos`)
  }

  async function clearFinishedSubagents() {
    const data = await postJson<{ items: SubagentItem[] }>('/api/subagents', { action: 'clear_finished' })
    setSubagents(data.items || [])
    setStatus('Agentes finalizados limpos')
  }

  async function completeTask(task: TaskItem) {
    const data = await postJson<{ items: TaskItem[] }>('/api/tasks', { action: 'complete', id: task.id })
    setTasks(data.items || [])
    setStatus('Tarefa concluida')
  }

  async function saveChannel(channel: ChannelItem, enabled = channel.enabled) {
    const data = await postJson<{ channels: ChannelItem[] }>('/api/channels', {
      id: channel.id,
      enabled,
      secrets: channelSecrets[channel.id] || {},
    })
    setChannels(data.channels || [])
    setStatus(`${channel.label} salvo`)
  }

  async function testChannel(channel: ChannelItem) {
    await saveChannel(channel, channel.enabled)
    const data = await postJson<{ ok: boolean; message: string }>('/api/channels', { action: 'test', id: channel.id })
    setStatus(data.message)
    if (!data.ok) setLastError(data.message)
  }

  function renderPanel() {
    if (activePanel === 'Chat') {
      return (
        <>
          <div className="messages-scroll">
            <div className="messages">
              {messages.map((message, index) => (
                <div className={`message ${message.role}`} key={`${message.role}-${index}`}>
                  <span>{message.role === 'user' ? ui.user : 'BMO'}</span>
                  {(message.attachments || (message.attachment ? [message.attachment] : [])).map((attachment) => (
                    <figure className="attachment-preview" key={attachment.name}>
                      {attachment.url ? <img src={attachment.url} alt={attachment.name} /> : <div className="file-preview"><Paperclip size={18} /></div>}
                      <figcaption>{attachment.name}</figcaption>
                    </figure>
                  ))}
                  <p>{message.text}</p>
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>
          </div>
          <div className="input-row">
            {!!pendingAttachments.length && (
              <div className="pending-attachment">
                {pendingAttachments[0].url ? <img src={pendingAttachments[0].url} alt={pendingAttachments[0].name} /> : <Paperclip size={20} />}
                <span>{pendingAttachments.length} arquivo(s): {pendingAttachments.map((item) => item.name).join(', ')}</span>
                <button onClick={() => setPendingAttachments([])}>{ui.remove}</button>
              </div>
            )}
            <div className="composer">
              <CameraControl onPhoto={url => setPendingAttachments(items => [...items, { name: 'foto.jpg', type: 'image/jpeg', url }])} />
              <button disabled={microphoneBusy && !continuousOn} aria-pressed={continuousOn} aria-label={continuousOn ? 'Desligar microfone' : 'Iniciar conversa contínua'} title={continuousOn ? 'Desligar microfone' : 'Iniciar conversa contínua'} className={continuousOn ? 'active-tool' : ''} onClick={() => { if (continuous.current) { continuous.current = false; void postJson('/api/listen/stop', {}).catch(() => {}); setContinuousOn(false) } else void handleVoiceChat() }}>
                <Mic size={20} />
              </button>
              <button onClick={() => fileInputRef.current?.click()} title={ui.attachFile}>
                <Paperclip size={20} />
              </button>
              <input ref={fileInputRef} className="hidden-file" type="file" multiple onChange={(event) => void handleAttachFile(event)} />
              <textarea
                ref={inputRef}
                placeholder={ui.inputPlaceholder}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault()
                    void handleSend()
                  }
                }}
              />
              <button className="send-button" aria-label="Enviar mensagem" onClick={() => void handleSend()}>
                <Send size={21} />
              </button>
              {bmoState === 'thinking' && <button aria-label="Interromper conversa" onClick={() => {
                userStoppedRef.current = true
                abortActiveFetches()
                void featureRequest({ action: 'session.stop', sessionId: activeSessionId }).catch(error => setLastError(String(error)))
                setStateWithStatus('idle', 'Interrupcao solicitada')
              }}>Parar</button>}
            </div>
          </div>
        </>
      )
    }

    if (activePanel === 'Provedores') {
      const providerInfo = settings.providers?.[provider]
      const localProvider = Boolean(providerInfo?.local)
      const providerOptions = Object.keys(settings.providers || {})
      const providersReady = !settingsLoadError && providerOptions.length > 0
      const busy = savingProvider || testingProvider
      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <h2>Provedores</h2>
            <p>Salvar guarda a configuração neste PC. Testar conexão faz uma solicitação ao provedor selecionado.</p>
            {settingsLoadError && (
              <div className="connection-result error" role="alert">
                <AlertCircle size={18} />
                <span>{settingsLoadError}</span>
                <button disabled={refreshing} onClick={() => void refreshAll()}>Tentar novamente</button>
              </div>
            )}
            {!settingsLoadError && !providerInfo?.hasKey && provider === 'openrouter' && (
              <div className="first-api-guide">
                <strong>Primeira vez com o BMO?</strong>
                <p>Crie uma chave gratuita no OpenRouter, cole aqui embaixo e clique em Salvar provedor. Eu cuido do resto.</p>
                <a href="https://openrouter.ai/keys" target="_blank" rel="noreferrer">Abrir OpenRouter Keys</a>
              </div>
            )}
            <div className="field-row">
              <label>
                Provedor ativo
                <select
                  value={provider}
                  disabled={busy || !providersReady}
                  onChange={(event) => {
                    const next = event.target.value
                    setProviderTest(null)
                    setProvider(next)
                    setApiBase(settings.providers?.[next]?.apiBase || '')
                    setApiKey('')
                  }}
                >
                  {providerOptions.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                API key
                <input
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  disabled={busy || !providersReady || providerInfo?.oauth}
                  value={apiKey}
                  placeholder={localProvider ? 'Provedor local sem chave' : providerInfo?.maskedKey || 'cole a chave aqui'}
                  onChange={(event) => setApiKey(event.target.value)}
                />
              </label>
              <label>
                API base / endpoint custom
                <input disabled={busy || !providersReady} value={apiBase} placeholder={providerInfo?.endpointHint || 'https://api.exemplo.com/v1'} onChange={(event) => setApiBase(event.target.value)} />
              </label>
            </div>
            <div className="button-row">
              <button disabled={busy || !providersReady} onClick={() => void saveProviderSettings()}>
                <Save size={16} /> Salvar provedor
              </button>
              {providerInfo?.oauth && <button disabled={busy || !providersReady} onClick={async () => {
                try { setProviderTest(await postJson<{ok:boolean; message:string}>('/api/provider/login', {provider})) }
                catch { setProviderTest({ok:false,message:'Falha ao iniciar a autorização.'}) }
              }}>Entrar com minha conta</button>}
              <button disabled={busy || !providersReady} onClick={() => void testProvider()}>
                <RefreshCw size={16} className={testingProvider ? 'spin' : ''} /> {testingProvider ? 'Testando...' : 'Testar conexao'}
              </button>
              {providersReady && <StatusPill ok={providerInfo?.hasKey || localProvider} label={providerInfo?.hasKey ? `Chave salva para ${provider}` : localProvider ? `${provider} local` : `Nenhuma chave salva para ${provider}`} />}
            </div>
            {providerTest && (
              <div className={providerTest.ok ? 'connection-result ok' : 'connection-result error'}>
                {providerTest.ok ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}
                <span>{providerTest.message}</span>
              </div>
            )}
          </section>
        </div>
      )
    }

    if (activePanel === 'Modelos') {
      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <h2>Modelos</h2>
            <p>Escolha o modelo padrao usado pelo BMO.</p>
            <div className="field-row">
              <label>
                Preset
                <select
                  value={model}
                  onChange={(event) => {
                    setModel(event.target.value)
                    setCustomModel(event.target.value)
                  }}
                >
                  {Array.from(new Set([model, ...(catalogs[provider] || []), ...(settings.providers?.[provider]?.models || []), ...(provider === 'openrouter' ? modelOptions : [])])).filter(Boolean).map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
              <label>
                Modelo custom
                <input value={customModel} placeholder="nvidia/nemotron-3-ultra-550b-a55b:free" onChange={(event) => setCustomModel(event.target.value)} />
              </label>
              <label>
                Temperature
                <input type="number" step="0.1" min="0" max="2" value={temperature} onChange={(event) => setTemperature(Number(event.target.value))} />
              </label>
              <label>
                Max tokens
                <input type="number" min="256" value={maxTokens} onChange={(event) => setMaxTokens(Number(event.target.value))} />
              </label>
              <label>
                Context window
                <input type="number" min="1024" value={contextWindowTokens} onChange={(event) => setContextWindowTokens(Number(event.target.value))} />
              </label>
              <label>
                Reasoning effort
                <select value={reasoningEffort} onChange={(event) => setReasoningEffort(event.target.value)}>
                  <option value="minimal">minimal</option>
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </label>
            </div>
            <div className="button-row">
              <button onClick={() => void saveModel()}>
                <Save size={16} /> {ui.saveModel}
              </button>
              <button disabled={refreshing} onClick={() => void refreshAll().then(() => setStatus('Modelos atualizados'))}>
                <RefreshCw size={16} className={refreshing ? 'spin' : ''} /> {refreshing ? ui.updating : ui.refresh}
              </button>
            </div>
          </section>
        </div>
      )
    }

    if (activePanel === 'Memoria') {
      // Categorizar memorias
      const nanobotMd = memories.find(m => m.id === 'nanobot-memory-md')
      const sections = nanobotMd?.sections
      const facts = sections?.facts ?? []
      const preferences = sections?.preferences ?? []
      const projects = sections?.projects ?? []
      // otherNotes are shown in the list-stack below

      const renderSection = (title: string, items: string[], icon: React.ReactNode) => {
        if (!items.length) return null
        return (
          <div className="memory-category">
            <h3>{icon} {title} <span className="badge">{items.length}</span></h3>
            <ul className="memory-list">
              {items.map((item, idx) => (
                <li key={idx} className="memory-item">{item}</li>
              ))}
            </ul>
          </div>
        )
      }

      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <h2>Memoria</h2>
            <p>Veja e edite o que o BMO guarda para lembrar de voce depois.</p>
            <div className="button-row">
              <button onClick={() => void openFolder('memory')}>
                <Database size={16} /> Abrir pasta da memoria
              </button>
              <button onClick={() => void clearMemory()}>
                <Trash2 size={16} /> Limpar memoria
              </button>
              <button onClick={() => void exportMemory()}>
                <Save size={16} /> Exportar backup
              </button>
              <button onClick={() => memoryImportRef.current?.click()}>
                <Paperclip size={16} /> Importar backup
              </button>
              <input ref={memoryImportRef} className="hidden-file" type="file" accept=".json,application/json" onChange={(event) => void importMemory(event)} />
            </div>
            <div className="composer compact">
              <Database size={18} />
              <textarea value={memoryText} onChange={(event) => setMemoryText(event.target.value)} placeholder={ui.addMemory} />
              <button className="send-button" onClick={() => void addMemory()}>
                <Save size={18} />
              </button>
            </div>

            {nanobotMd && (
              <>
                {renderSection('Fatos conhecidos', facts, <Info size={14} />)}
                {renderSection('Preferencias', preferences, <Heart size={14} />)}
                {renderSection('Projetos', projects, <Folder size={14} />)}
              </>
            )}

            <div className="list-stack">
              {memories.map((item) => {
                if (item.sections) return null // ja exibido acima
                if (['nanobot-soul', 'nanobot-user', 'bmo-memory-md'].includes(item.id)) return null
                return (
                  <div className="list-item" key={item.id}>
                    <p>{item.text}</p>
                    <button onClick={() => void deleteMemory(item.id)}>
                      <Trash2 size={16} />
                    </button>
                  </div>
                )
              })}
              {!memories.length && <p className="muted">Nenhuma memoria salva ainda.</p>}
            </div>

            {/* SOUL.md e USER.md como cartoes expandiveis */}
            {memories.filter(m => ['nanobot-soul', 'nanobot-user', 'bmo-memory-md'].includes(m.id)).map((item) => (
              <details key={item.id} className="memory-detail">
                <summary>{item.source || item.id}</summary>
                <pre className="memory-content">{item.text}</pre>
                {item.id !== 'bmo-memory-md' && (
                  <button className="small danger" onClick={() => void deleteMemory(item.id)}>
                    <Trash2 size={14} /> Esquecer
                  </button>
                )}
              </details>
            ))}
          </section>
        </div>
      )
    }

    if (activePanel === 'Voz') {
      return (
        <div className="panel-grid">
          <section className="config-card">
            <h2>Voz Piper</h2>
            <label className="toggle-row">
              Falar respostas
              <input type="checkbox" checked={voiceEnabled} onChange={(event) => void changeVoiceEnabled(event.target.checked)} />
            </label>
            <label>
              Idioma do BMO
              <select value={language} onChange={(event) => void changeLanguage(event.target.value as Language)}>
                <option value="pt-BR">Portugues (BR)</option>
                <option value="en">English</option>
              </select>
            </label>
            <label>
              Voz
              <select
                value={voiceModel}
                onChange={(event) => void changeVoiceModel(event.target.value)}
              >
                {(voiceModels.length ? voiceModels : [{ file: 'pt_BR-faber-medium.onnx', label: 'Portugues BR - Faber', language: 'pt-BR', path: '' }]).map((voice) => (
                  <option key={voice.file} value={voice.file} disabled={voice.ready === false} title={voice.problem || undefined}>
                    {voice.label} ({voice.language}){voice.user ? ' - sua voz' : ''}{voice.ready === false ? ' - incompleta' : ''}
                  </option>
                ))}
              </select>
            </label>
            <p className="muted">Para adicionar uma voz, abra a pasta de vozes, coloque os arquivos .onnx e .onnx.json e clique em Atualizar vozes.</p>
            <button onClick={() => void refreshAll()}>
              <RefreshCw size={16} /> {ui.refreshVoices}
            </button>
            <button onClick={() => void openFolder('voices')}>
              <Volume2 size={16} /> {ui.openVoicesFolder}
            </button>
            <button disabled={!voiceEnabled} onClick={() => void speak(voiceModel.startsWith('en_') ? 'Hi! I am BMO. My voice is working.' : 'Ola! Eu sou o BMO. Minha voz esta funcionando.')}>
              <Volume2 size={16} /> {ui.testVoice}
            </button>
            <StatusPill ok={system.piper} label="Piper TTS" />
          </section>
          <section className="config-card">
            <h2>Microfone / Whisper</h2>
            <p>Grave 5 segundos para testar a transcrição local. O resultado aparece aqui.</p>
            <button disabled={microphoneBusy} onClick={() => void handleVoiceChat(true)}>
              <Mic size={16} /> {microphoneBusy ? 'Aguardando transcrição...' : 'Testar microfone'}
            </button>
            <p role="status">{microphoneResult}</p>
            <StatusPill ok={system.whisper} label="Whisper local" />
          </section>
        </div>
      )
    }

    if (activePanel === 'Sistema') {
      return (
        <div className="panel-grid">
          <section className="config-card wide system-overview-card">
            <h2>Sistema do BMO</h2>
            <p>Status dos servicos principais e atividade recente.</p>
            <div className="status-list">
              <StatusPill ok={system.backend} label="Backend local" />
              <StatusPill ok={system.nanobot} label="IA local" />
              <StatusPill ok={system.piper} label="Piper" />
              <StatusPill ok={system.whisper} label="Whisper" />
            </div>
            <div className="settings-summary">
              <p>
                <strong>Backend</strong>
                <span>{system.backend ? 'Online' : 'Offline'}</span>
              </p>
              <p>
                <strong>Modelo ativo</strong>
                <span>{customModel || model}</span>
              </p>
              <p>
                <strong>Voz</strong>
                <span>{system.piper ? 'Piper Online' : 'Piper Offline'}</span>
              </p>
              <p>
                <strong>Microfone</strong>
                <span>{system.whisper ? 'Whisper Online' : 'Whisper Offline'}</span>
              </p>
              <p>
                <strong>Wake Word</strong>
                <span>{system.wakeword?.enabled ? 'Hey BMO ativo' : system.wakeword?.message || 'Aguardando OpenWakeWord'}</span>
              </p>
            </div>
            <button onClick={() => void postJson('/api/service/restart', {}).then(refreshAll)}>
              <RefreshCw size={16} /> Reiniciar servicos
            </button>
          </section>

          {/* Painel de Diagnostico — Fase 2 */}
          <section className="config-card wide">
            <h2>Diagnostico</h2>
            <p>Status detalhado de cada componente do BMO.</p>
            <div className="status-list">
              <StatusPill ok={system.diagnostic?.provider?.ok} label="Provedor" />
              <StatusPill ok={system.diagnostic?.memory?.ok} label="Memoria" />
              <StatusPill ok={system.diagnostic?.tools?.ok} label={`Ferramentas (${system.diagnostic?.tools?.count ?? 0})`} />
              <StatusPill ok={system.diagnostic?.skills?.ok} label={`Skills (${system.diagnostic?.skills?.count ?? 0})`} />
              <StatusPill ok={system.diagnostic?.workspace?.ok} label="Workspace" />
            </div>
            <div className="settings-summary">
              <p>
                <strong>Provedor</strong>
                <span>{system.diagnostic?.provider?.name ?? '-'} / {system.diagnostic?.provider?.model ?? '-'}</span>
              </p>
              <p>
                <strong>Memoria</strong>
                <span title={system.diagnostic?.memory?.path}>{system.diagnostic?.memory?.ok ? 'OK' : 'Vazia / nao encontrada'}</span>
              </p>
              <p>
                <strong>Workspace</strong>
                <span title={system.diagnostic?.workspace?.path}>{system.diagnostic?.workspace?.ok ? 'OK' : 'Ausente'}</span>
              </p>
              <p>
                <strong>Canais configurados</strong>
                <span>{system.diagnostic?.channels ? (() => {
                  const items = system.diagnostic!.channels!.items ?? system.diagnostic!.channels!.channels ?? []
                  const configured = items.filter(c => c.configured).length
                  return `${configured} / ${items.length}`
                })() : '-'}</span>
              </p>
            </div>
          </section>

          <section className="config-card wide">
            <h2>Logs recentes</h2>
            <p>{logs.logFile || 'Log ainda nao criado.'}</p>
            {lastError && <div className="connection-result error"><AlertCircle size={18} /><span>{lastError}</span></div>}
            <pre className="log-box">{logs.lines.length ? logs.lines.slice(-28).join('\n') : 'Sem logs recentes.'}</pre>
            <button disabled={refreshing} onClick={() => void refreshAll()}>
              <RefreshCw size={16} className={refreshing ? 'spin' : ''} /> Atualizar logs
            </button>
          </section>
        </div>
      )
    }

    if (activePanel === 'Ferramentas') {
      // Agrupar ferramentas por categoria
      const toolsByCategory: Record<string, ToolItem[]> = {}
      for (const tool of tools) {
        const cat = tool.category || 'Geral'
        if (!toolsByCategory[cat]) toolsByCategory[cat] = []
        toolsByCategory[cat].push(tool)
      }

      const pendingTasks = tasks.filter((task) => task.status !== 'concluida')
      const finishedTasks = tasks.filter((task) => task.status === 'concluida').slice(-6).reverse()

      return (
        <div className="panel-grid">
          <Automations request={payload => postJson('/api/cron/manage', payload)} />
          <Features sessionId={activeSessionId} request={featureRequest} />
          {/* Secao de Ferramentas (categorizadas) */}
          {tools.length > 0 && (
            <section className="config-card wide">
              <h2>Ferramentas</h2>
              <p>Ferramentas disponiveis para o BMO executar tarefas. Total: <strong>{tools.length}</strong></p>
              <div className="tools-grid">
                {Object.entries(toolsByCategory).map(([cat, catTools]) => (
                  <div key={cat} className="tools-category">
                    <h3>{cat}</h3>
                    {catTools.map((tool) => (
                      <div key={tool.id} className="tool-card">
                        <div className="tool-header">
                          <span className="tool-name">{tool.label}</span>
                          <StatusPill ok={tool.enabled} label={tool.status} />
                        </div>
                        <p className="tool-desc">{tool.description || 'Sem descricao.'}</p>
                        <label className="toggle-row compact">
                          Ativo
                          <input type="checkbox" checked={tool.enabled} readOnly disabled title="Use os controles de permissao acima para alterar os grupos de ferramentas." />
                        </label>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Tarefas */}
          <section className="config-card wide">
            <h2>Tarefas</h2>
            <p>Tarefas criadas pelo chat aparecem aqui para acompanhamento.</p>
            <div className="list-stack">
              {pendingTasks.map((task) => (
                <div className="list-item" key={task.id}>
                  <div className="list-main">
                    <strong>{task.title}</strong>
                    <span>Pendente</span>
                  </div>
                  <button onClick={() => void completeTask(task)}>Concluir</button>
                </div>
              ))}
              {!pendingTasks.length && <p className="muted">Nenhuma tarefa pendente.</p>}
            </div>
            {!!finishedTasks.length && (
              <>
                <h3>Historico concluido</h3>
                <div className="list-stack">
                  {finishedTasks.map((task) => (
                    <div className="list-item" key={task.id}>
                      <div className="list-main">
                        <strong>{task.title}</strong>
                        <span>Concluida</span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </section>

          {/* Subagentes */}
          <section className="config-card wide">
            <div className="panel-title-row">
              <div>
                <h2>Subagentes</h2>
                <p>Agentes em background com progresso real e resultado salvo em arquivo.</p>
              </div>
              <button onClick={() => void clearFinishedSubagents()}>
                <Trash2 size={16} /> Limpar finalizados
              </button>
            </div>
            <div className="list-stack">
              {subagents.map((agent) => (
                <div className="list-item subagent-item" key={agent.id}>
                  <div className="list-main">
                    <strong>Agente #{agent.id}</strong>
                    <span>{agent.status} • {agent.progress || 0}%</span>
                    <p>{agent.title}</p>
                    {agent.outputPath && <small className="muted">{agent.outputPath}</small>}
                    {agent.error && <small className="muted">{agent.error}</small>}
                    <div className="progress-track"><i style={{ width: `${Math.max(0, Math.min(agent.progress || 0, 100))}%` }} /></div>
                  </div>
                </div>
              ))}
              {!subagents.length && <p className="muted">Nenhum subagente ativo. Peça algo como: crie um subagente para pesquisar e salvar em resultado.txt.</p>}
            </div>
          </section>
        </div>
      )
    }

    if (activePanel === 'Workspace') {
      const categories = ['pasta', 'pesquisa', 'download', 'subagente', 'relatorio', 'documento', 'arquivo']
      const catLabels: Record<string, string> = {
        pasta: 'Pastas',
        pesquisa: 'Pesquisas',
        download: 'Downloads',
        subagente: 'Subagentes',
        relatorio: 'Relatorios',
        documento: 'Documentos',
        arquivo: 'Outros',
      }
      const catIcons: Record<string, React.ReactNode> = {
        pasta: <Folder size={14} />,
        pesquisa: <Search size={14} />,
        download: <Download size={14} />,
        subagente: <Bot size={14} />,
        relatorio: <FileText size={14} />,
        documento: <File size={14} />,
      }
      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <h2>Workspace</h2>
            <p>Arquivos, pesquisas, codigo, tarefas e resultados de subagentes no espaco de trabalho do BMO.</p>
            <div className="button-row">
              <button onClick={() => void openFolder('workspace')}>
                <FolderOpen size={16} /> Abrir pasta
              </button>
            </div>
            <p className="muted">{workspacePath}</p>
            {categories.map((cat) => {
              const catItems = workspaceItems.filter(i => i.category === cat)
              if (!catItems.length) return null
              return (
                <div key={cat} className="memory-category">
                  <h3>{catIcons[cat] || <File size={14} />} {catLabels[cat] || cat} <span className="badge">{catItems.length}</span></h3>
                  <div className="workspace-list">
                    {catItems.map((item) => (
                      <div key={item.name} className="workspace-item" title={item.path}>
                        <div className="workspace-item-icon">{item.is_dir ? <Folder size={16} /> : <File size={16} />}</div>
                        <div className="workspace-item-info">
                          <span className="workspace-item-name">{item.name}</span>
                          {item.is_dir ? (
                            <span className="workspace-item-meta">Pasta</span>
                          ) : (
                            <span className="workspace-item-meta">{(item.size / 1024).toFixed(1)} KB</span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )
            })}
            {!workspaceItems.length && <p className="muted">Workspace vazio. O BMO criara arquivos aqui quando voce pedir.</p>}
          </section>
        </div>
      )
    }

    if (activePanel === 'Skills') {
      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <h2>Skills do BMO</h2>
            <p>Veja skills instaladas e crie novas instrucoes sem abrir codigo.</p>
            <div className="field-row">
              <label>
                Nome da skill
                <input value={skillName} placeholder="Ex: Roteiros de video" onChange={(event) => setSkillName(event.target.value)} />
              </label>
              <label>
                Descricao
                <input value={skillDescription} placeholder="Quando e como o BMO deve usar essa skill" onChange={(event) => setSkillDescription(event.target.value)} />
              </label>
            </div>
            <button onClick={() => void addSkill()}>
              <Sparkles size={16} /> Adicionar skill
            </button>
          </section>

          {/* Skills instaladas */}
          {skills.length > 0 && (
            <section className="config-card wide">
              <h2>Skills Instaladas <span className="badge">{skills.length}</span></h2>
              <div className="tools-grid">
                {skills.map((skill) => {
                  const sk = skill
                  const statusOk = sk.status === 'carregada' || sk.status === 'ok'
                  return (
                    <div key={sk.id || sk.name || sk.title} className="tool-card">
                      <div className="tool-header">
                        <span className="tool-name">{sk.title || sk.name || sk.id}</span>
                        <StatusPill ok={statusOk} label={sk.status || 'desconhecido'} />
                      </div>
                      <p className="tool-desc">{sk.description || 'Skill instalada.'}</p>
                      {sk.path && <small className="muted">{sk.path}</small>}
                    </div>
                  )
                })}
              </div>
            </section>
          )}
        </div>
      )
    }

    if (activePanel === 'Configuracoes') {
      const selectedWhisperModel = settings.whisper?.models?.find((item) => item.id === whisperModelChoice)
      return (
        <div className="panel-grid">
          <section className="config-card">
            <h2>Tema</h2>
            <label>
              Tema visual
              <select value={theme} onChange={(event) => void changeTheme(event.target.value as Theme)}>
                <option value="cartoon">BMO Cartoon</option>
                <option value="led">Verde LED</option>
                <option value="bmo-face">BMO Close</option>
                <option value="treehouse">Casa da Arvore</option>
                <option value="night-forest">Floresta Noturna</option>
                <option value="dark">BMO Escuro</option>
                <option value="soft">BMO Suave</option>
              </select>
            </label>
            <p>Controla a identidade visual da janela inteira.</p>
          </section>
          <section className="config-card">
            <h2>Voz</h2>
            <label>
              Idioma
              <select value={language} onChange={(event) => void changeLanguage(event.target.value as Language)}>
                <option value="pt-BR">Portugues (BR)</option>
                <option value="en">English</option>
              </select>
            </label>
            <label className="toggle-row">
              Modo silencioso
              <input type="checkbox" checked={!voiceEnabled} onChange={(event) => void changeVoiceEnabled(!event.target.checked)} />
            </label>
            <label>
              Voz ativa
              <select
                value={voiceModel}
                onChange={(event) => void changeVoiceModel(event.target.value)}
              >
                {[voiceModel, ...voiceModels.map((voice) => voice.file)]
                  .filter((value, index, values) => value && values.indexOf(value) === index)
                  .map((voice) => <option key={voice} value={voice}>{voice}</option>)}
              </select>
            </label>
            <button onClick={() => void openFolder('voices')}>
              <Volume2 size={16} /> Abrir pasta de vozes
            </button>
          </section>
          <section className="config-card wide">
            <h2>Voz e Transcrição</h2>
            <label className="toggle-row">
              Usar GPU para reconhecimento de voz
              <input
                type="checkbox"
                checked={whisperGpuEnabled}
                onChange={(event) => {
                  const enabled = event.target.checked
                  setWhisperGpuEnabled(enabled)
                  void saveWhisperSettings({ gpu_enabled: enabled })
                }}
              />
            </label>
            <label>
              Modelo do Whisper
              <select
                value={whisperModelChoice}
                onChange={(event) => {
                  const next = event.target.value as WhisperModelChoice
                  setWhisperModelChoice(next)
                  void saveWhisperSettings({ model: next })
                }}
              >
                <option value="tiny">Leve (Tiny)</option>
                <option value="base">Equilibrado (Base)</option>
                <option value="small">Preciso (Small)</option>
              </select>
            </label>
            <p>
              Ativar GPU acelera o reconhecimento de voz e reduz o uso do processador. Funciona com GPU AMD, NVIDIA e Intel.
            </p>
            <div className="settings-summary">
              <p>
                <strong>Modelo ativo</strong>
                <span>{selectedWhisperModel?.label || whisperModelChoice}</span>
              </p>
              <p>
                <strong>Arquivo</strong>
                <span>{selectedWhisperModel?.exists ? 'Encontrado' : 'Nao encontrado'} • {selectedWhisperModel?.file || settings.whisper?.modelPath || 'modelo Whisper'}</span>
              </p>
              <p>
                <strong>Ultimo modo</strong>
                <span>{settings.whisper?.lastMode || system.whisperConfig?.lastMode || 'ainda nao testado'}</span>
              </p>
              <p>
                <strong>Runtime</strong>
                <span>{settings.whisper?.runtimeMessage || system.whisperConfig?.runtimeMessage || 'Verificando Whisper'}</span>
              </p>
              <p>
                <strong>Backend GPU</strong>
                <span>{(settings.whisper?.gpuBackends || system.whisperConfig?.gpuBackends || []).map((item) => item.label).join(', ') || 'Nao encontrado'}</span>
              </p>
            </div>
            <div className="button-row">
              <button disabled={testingWhisper} onClick={() => void testWhisperRuntime()}>
                <Volume2 size={16} /> {testingWhisper ? 'Testando...' : 'Testar Voz'}
              </button>
            </div>
            {whisperTest && (
              <p className={whisperTest.ok ? 'connection-result ok' : 'connection-result error'}>
                {whisperTest.ok ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />} {whisperTest.message}
              </p>
            )}
          </section>
          <section className="config-card">
            <h2>Acessibilidade</h2>
            <label>
              Tamanho do texto do chat
              <input
                type="range"
                min="0.85"
                max="1.35"
                step="0.05"
                value={chatFontScale}
                onChange={(event) => void changeFontScale(Number(event.target.value))}
              />
              <span className="muted">{Math.round(chatFontScale * 100)}%</span>
            </label>
          </section>
          <section className="config-card">
            <h2>Inicializacao</h2>
            <label className="toggle-row">
              Iniciar com o Windows
              <input
                type="checkbox"
                checked={startWithWindows}
                onChange={(event) => {
                  const enabled = event.target.checked
                  setStartWithWindows(enabled)
                  void saveAppPreferences({ startWithWindows: enabled })
                }}
              />
            </label>
            <label>
              Atalho para abrir
              <input
                value={hotkey}
                onChange={(event) => setHotkey(event.target.value)}
                onBlur={() => void saveAppPreferences({ hotkey })}
                placeholder="Ctrl+Alt+B"
              />
            </label>
          </section>
          <section className="config-card">
            <h2>Wake Word</h2>
            <div className="settings-summary">
              <p>
                <strong>Status</strong>
                <label><input type="checkbox" checked={Boolean(settings.app?.wakeWordEnabled)} onChange={event => void saveAppPreferences({ wakeWordEnabled: event.target.checked })} /> Ouvir a palavra de ativação</label>
                <span>{system.wakeword?.enabled ? 'Hey BMO ativo' : system.wakeword?.message || 'Escuta desativada'}</span>
              </p>
              <p>
                <strong>Modelo</strong>
                <span>{system.wakeword?.model || 'wakeword.onnx'}</span>
              </p>
            </div>
          </section>
          <section className="config-card">
            <h2>Personalidade</h2>
            <p>BMO fofo, divertido, educado e profissional. Ele conversa de forma natural e evita linguagem tecnica quando nao precisa.</p>
            <StatusPill ok label="Perfil BMO ativo" />
          </section>
          <section className="config-card">
            <h2>Aparencia</h2>
            <label className="toggle-row">
              Glow do personagem
              <input type="checkbox" checked={glow} onChange={(event) => setGlow(event.target.checked)} />
            </label>
            <label className="toggle-row">
              Particulas luminosas
              <input type="checkbox" checked={particles} onChange={(event) => setParticles(event.target.checked)} />
            </label>
          </section>
          <section className="config-card">
            <h2>Animacoes</h2>
            <label className="toggle-row">
              BMO flutuando
              <input type="checkbox" checked={floating} onChange={(event) => setFloating(event.target.checked)} />
            </label>
            <label className="toggle-row">
              Monitores ECG
              <input type="checkbox" checked={ecg} onChange={(event) => setEcg(event.target.checked)} />
            </label>
          </section>
          <section className="config-card wide">
            <h2>Preferencias</h2>
            <div className="privacy-note">
              O historico e salvo neste PC. As mensagens enviadas a provedores e canais seguem as configuracoes que voce ativou.
            </div>
            <div className="path-list">
              {Object.entries(system.paths || settings.paths || {}).map(([key, value]) => (
                <p key={key}>
                  <strong>{key}</strong>
                  <span>{value}</span>
                  <button onClick={() => void openFolder(key === 'voices' ? 'voices' : key === 'config' ? 'config' : key === 'memory' ? 'memory' : 'appData')}>Abrir pasta</button>
                </p>
              ))}
            </div>
            <div className="button-row">
              <button onClick={() => void openFolder('config')}>
                <Settings size={16} /> Abrir pasta de configuracoes
              </button>
              <button onClick={() => void openFolder('appData')}>
                <Database size={16} /> Abrir pasta de dados
              </button>
            </div>
          </section>
        </div>
      )
    }

    if (activePanel === 'Canais') {
      const displayChannels = channels.length ? channels : channelOptions.map((label) => ({ id: label.toLowerCase(), label, fields: [], enabled: false, configured: false, status: 'desconectado' }))
      return (
        <div className="panel-grid">
          {displayChannels.map((channel) => {
            // Usa schema fixo para garantir que os campos aparecam
            const schema = channelSchemas[channel.id]
            const fieldsToShow = schema ? schema.fields : channel.fields
            const hints = schema?.hints || channelHints[channel.id] || []
            return (
              <section className="config-card" key={channel.id}>
                <h2>{channel.label}</h2>
                <label className="toggle-row">
                  Ativar canal
                  <input type="checkbox" checked={channel.enabled} onChange={(event) => void saveChannel(channel, event.target.checked)} />
                </label>
                {fieldsToShow.length > 0 && (
                  <>
                    {fieldsToShow.map((field, index) => (
                      <label key={field}>
                        {field}
                        <input
                          type={field.toLowerCase().includes('token') || field.toLowerCase().includes('password') || field.toLowerCase().includes('secret') || field.toLowerCase().includes('key') ? 'password' : 'text'}
                          placeholder={hints[index] || field}
                          value={channelSecrets[channel.id]?.[field] || ''}
                          onChange={(event) =>
                            setChannelSecrets((current) => ({
                              ...current,
                              [channel.id]: { ...(current[channel.id] || {}), [field]: event.target.value },
                            }))
                          }
                        />
                      </label>
                    ))}
                    <button onClick={() => void testChannel(channel)}>
                      <RefreshCw size={16} /> Salvar e consultar estado
                    </button>
                  </>
                )}
                <StatusPill ok={channel.status === 'running' && channel.enabled} label={channel.status} />
              </section>
            )
          })}
        </div>
      )
    }

    if (activePanel === 'Historico') {
      const filtered = history.filter((session) =>
        `${session.title} ${session.preview || ''}`.toLowerCase().includes(historySearch.toLowerCase()),
      )
      return (
        <div className="panel-grid">
          <section className="config-card wide">
            <div className="panel-title-row">
              <div>
                <h2>Historico</h2>
                <p>Conversas salvas automaticamente quando voce conversa com o BMO.</p>
              </div>
              <div className="history-actions">
                <button onClick={() => setHistoryExportOpen((current) => !current)}>
                  <Save size={16} /> Exportar
                </button>
                {historyExportOpen && (
                  <div className="export-menu">
                    <button onClick={() => void exportHistory('txt')}>TXT</button>
                    <button onClick={() => void exportHistory('json')}>JSON</button>
                    <button onClick={() => void exportHistory('md')}>Markdown</button>
                  </div>
                )}
                <button onClick={newSession}>
                  <Bot size={16} /> {ui.newChat}
                </button>
              </div>
            </div>
            <input value={historySearch} placeholder={ui.searchChat} onChange={(event) => setHistorySearch(event.target.value)} />
            <div className="list-stack history-list">
              {filtered.map((session) => (
                <div className={activeSessionId === session.id ? 'list-item active' : 'list-item'} key={session.id}>
                  <button className="list-main" onClick={() => openSession(session)}>
                    <strong>{session.title}</strong>
                    <span>{new Date((session.updatedAt || session.createdAt || 0) * 1000).toLocaleString('pt-BR')}</span>
                    <p>{session.preview || 'Sem preview ainda.'}</p>
                  </button>
                  <button onClick={() => void deleteSession(session.id)} title="Apagar conversa">
                    <Trash2 size={16} />
                  </button>
                </div>
              ))}
              {!filtered.length && <p className="muted">Nenhuma conversa encontrada. Envie uma mensagem no chat para criar a primeira sessao.</p>}
            </div>
          </section>
        </div>
      )
    }

    return <EmptyPanel title={activePanel} text="Esta area sera conectada a uma funcao especifica do BMO." />
  }

  if (booting) {
    return (
      <main className="splash-screen">
        <img src={appIcon} alt="BMO" />
        <h1>BMO</h1>
        <p>Acordando o BMO...</p>
        <div className="loading-bars"><span /><span /><span /></div>
      </main>
    )
  }

  async function refreshSystem() {
    try {
      const data = await getJson<SystemState>('/api/system')
      if (!mountedRef.current) return
      if (data.busy) return
      setSystem(data)
    } catch {
      // The periodic status should never interrupt the chat.
    }
  }

  async function checkDueReminders() {
    try {
      if (document.hidden) return
      const data = await getJson<{ items: ReminderItem[] }>('/api/reminders?due=1')
      if (!mountedRef.current) return
      if (data.items?.length) {
        const next = data.items[0]
        setDueReminder((current) => {
          if (current) return current
          setMessages((current) => [...current, { role: 'bmo', text: `Lembrete: ${next.text}` }])
          void postJson('/api/reminders', { action: 'notify', id: next.id })
          void playUiSound('ack')
          if (!next.backendFired) void speak(`Ei. Lembrete: ${next.text}`)
          return next
        })
      }
    } catch {
      // Reminder checks are best effort.
    }
  }

  async function refreshSubagents() {
    try {
      if (document.hidden) return
      const data = await getJson<{ items: SubagentItem[]; busy?: boolean }>('/api/subagents')
      if (!mountedRef.current) return
      if (data.busy) return
      const items = data.items || []
      setSubagents(items)
      if (!subagentsHydratedRef.current) {
        markExistingFinishedSubagentsSeen(items)
        subagentsHydratedRef.current = true
        return
      }
      for (const agent of items) {
        const finished = agent.status === 'concluido' || agent.status === 'erro'
        if (finished && !agent.notified && !notifiedSubagentsRef.current.has(agent.id)) {
          notifiedSubagentsRef.current.add(agent.id)
          persistNotifiedSubagents(notifiedSubagentsRef.current)
          const ok = agent.status === 'concluido'
          const result = typeof agent.result === 'object' && agent.result ? agent.result : null
          const summary = typeof result?.summary === 'string' ? result.summary : ''
          const outputPath = agent.outputFile || agent.outputPath || result?.outputPath || 'arquivo de resultado'
          const text = ok
            ? `${summary || `Agente #${agent.id} terminou.`} Resultado salvo em ${outputPath}.`
            : `Agente #${agent.id} encontrou um problema: ${agent.error || result?.error || 'erro desconhecido'}`
          setActiveNotification({ title: ok ? 'Subagente concluido' : 'Subagente com erro', text, kind: ok ? 'success' : 'error' })
          setMessages((current) => [...current, { role: 'bmo', text }])
          void postJson('/api/subagents', { action: 'mark_notified', id: agent.id })
          void playUiSound('ack')
          void speak(text)
        }
      }
    } catch {
      // Background agent status should not interrupt the chat.
    }
  }

  async function addSkill() {
    const data = await postJson<{ ok?: boolean; error?: string; skills: SkillItem[] }>('/api/features', { action: 'skills.create', name: skillName, description: skillDescription })
    if (data.ok === false) { setLastError(data.error || 'Nao foi possivel criar a skill.'); return }
    setSkills(data.skills || [])
    setSkillName('')
    setSkillDescription('')
    setStatus('Skill criada e desativada. Revise e ative em Ferramentas.')
  }

  const onboardingScreens = [
    ['Oi! Eu sou o BMO', 'Seu assistente divertido para conversar, criar e resolver tarefas.'],
    ['Fale ou digite', 'Use o microfone ou o chat. Eu escuto, penso e respondo com voz.'],
    ['Eu posso ajudar', 'Arquivos, pesquisas, codigo, tarefas, memoria e ferramentas vao morar aqui.'],
    ['Primeira configuracao', 'Coloque sua chave API em Provedores para eu conseguir pensar online.'],
  ]


  return (
    <main className={`app-shell theme-${theme}`}>
      {dueReminder && (
        <div className="reminder-backdrop">
          <section className="reminder-popup">
            <img src={appIcon} alt="" />
            <div>
              <span>Lembrete do BMO</span>
              <h2>{dueReminder.text}</h2>
              <p>{new Date(dueReminder.dueAt * 1000).toLocaleString('pt-BR')}</p>
            </div>
            <div className="button-row">
              <button onClick={() => void snoozeReminder(5)}>Adiar 5 min</button>
              <button onClick={() => void snoozeReminder(10)}>Adiar 10 min</button>
              <button onClick={() => void completeReminder()}>Concluir</button>
            </div>
          </section>
        </div>
      )}
      {activeNotification && (
        <div className="notification-toast">
          <img src={appIcon} alt="" />
          <div>
            <span>{activeNotification.title}</span>
            <p>{activeNotification.text}</p>
          </div>
          <button onClick={() => setActiveNotification(null)}>OK</button>
        </div>
      )}
      {showOnboarding && (
        <div className="onboarding-backdrop">
          <section className="onboarding-card">
            <img src={appIcon} alt="BMO" />
            <span>Passo {onboardingStep + 1} de 4</span>
            <h2>{onboardingScreens[onboardingStep][0]}</h2>
            <p>{onboardingScreens[onboardingStep][1]}</p>
            {onboardingStep === 0 && (
              <input value={userName} placeholder="Como eu devo te chamar?" onChange={(event) => setUserName(event.target.value)} />
            )}
            <div className="button-row">
              {onboardingStep > 0 && <button onClick={() => setOnboardingStep((step) => step - 1)}>Voltar</button>}
              {onboardingStep < 3 ? (
                <button onClick={() => setOnboardingStep((step) => step + 1)}>Continuar</button>
              ) : (
                <button onClick={() => void finishOnboarding()}>Comecar</button>
              )}
            </div>
          </section>
        </div>
      )}
      <aside className={collapsed ? 'sidebar collapsed' : 'sidebar'}>
        <button aria-label={language === 'en' ? 'Toggle navigation' : 'Alternar menu'} aria-expanded={!collapsed} className="brand" onClick={() => setCollapsed((value) => !value)}>
          <span className="brand-mark">
            <img src={appIcon} alt="" />
          </span>
          {!collapsed && (
            <span className="brand-copy">
              <strong>BMO</strong>
              <small>{ui.subtitle}</small>
            </span>
          )}
        </button>
        <nav className="nav-list">
          {navItems.map((item) => (
            <button
              className={activePanel === item.label ? 'nav-item active' : 'nav-item'}
              key={item.label}
              onClick={() => setActivePanel(item.label)}
              aria-current={activePanel === item.label ? 'page' : undefined}
              aria-label={panelTitle(item.label)}
              title={panelTitle(item.label)}
            >
              <item.icon size={20} />
              {!collapsed && <span>{panelTitle(item.label)}</span>}
            </button>
          ))}
        </nav>
        <button className="sidebar-status" onClick={() => void refreshAll()}>
          <span className={bmoState === 'idle' ? 'pulse-dot' : 'pulse-dot active'} />
          {!collapsed && (
            <span>
              {refreshing ? ui.updating : status}
              <small>BMO v1.0.0</small>
            </span>
          )}
        </button>
      </aside>

      {activePanel === 'Chat' ? (
        <section className="workspace chat-workspace">
          <header className="chat-topbar">
            <button className="language-top-button" onClick={() => void changeLanguage(language === 'en' ? 'pt-BR' : 'en')} title={ui.languageToggle}>
              <Languages size={18} />
              {language === 'en' ? 'EN' : 'PT'}
            </button>
          </header>

          <main className="main-chat-screen">
            <div className="chat-stage">
              <div className="bmo-hero">
                {particles && <div className="hero-particles" aria-hidden="true" />}
                {ecg && (
                  <svg className="hero-ecg" aria-hidden="true" viewBox="0 0 100 24">
                    <path d="M0 14h30l4-4 5 9 6-18 5 22 5-9h45" />
                  </svg>
                )}
                <div className={`bmo-character state-${bmoState} bmo-character-center${floating ? ' is-floating' : ''}${glow ? '' : ' without-glow'}`}>
                  {glow && <div className="bmo-glow" />}
                  <img className="bmo-body" src={bodyImage} alt="BMO" />
                  <div className="bmo-screen-face">
                    <img className="bmo-face" src={faceImage} alt="" />
                  </div>
                </div>
                {bmoState === 'thinking' && <div className="thinking-loader chat-thinking-loader"><span /><span /><span /> {ui.thinking}</div>}
              </div>
              <section className="chat-box">{renderPanel()}</section>
            </div>
          </main>
        </section>
      ) : (
        <section className="workspace panel-workspace">
          <div className="panel-overlay" aria-hidden="true" />
          <div className="panel-modal" role="region" aria-label={panelTitle(activePanel)}>
            {renderPanel()}
          </div>
        </section>
      )}
    </main>
  )
}

export default App
