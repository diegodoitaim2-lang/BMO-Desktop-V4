export type BmoState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'error'
export type Panel =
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
export type Theme = 'dark' | 'soft' | 'cartoon' | 'led' | 'bmo-face' | 'treehouse' | 'night-forest'
export type Language = 'pt-BR' | 'en'

export type AttachmentItem = { name: string; type: string; url?: string; text?: string; size?: number }
export type Message = { role: 'user' | 'bmo'; text: string; streamId?: string; attachment?: AttachmentItem; attachments?: AttachmentItem[] }
export type MemoryItem = { id: string; text: string; createdAt?: number; source?: string; sections?: { facts: string[]; preferences: string[]; projects: string[]; other: string[] } }
export type ProviderState = { hasKey?: boolean; maskedKey?: string; apiBase?: string; oauth?: boolean; local?: boolean; endpointHint?: string; models?: string[] }
export type ProviderTestState = { ok: boolean; message: string } | null
export type VoiceModel = { file: string; label: string; language: string; path: string; user?: boolean; ready?: boolean; problem?: string }
export type WhisperModelChoice = 'tiny' | 'base' | 'small'
export type WhisperModelOption = { id: WhisperModelChoice; label: string; file: string; path: string; exists: boolean }
export type WhisperSettings = {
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
export type WhisperTestState = { ok: boolean; message: string; mode?: string; whisper?: WhisperSettings } | null
export type HistorySession = {
  id: string
  title: string
  preview?: string
  createdAt?: number
  updatedAt?: number
  messages?: Message[]
}
export type SettingsState = {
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
export type SystemState = {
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
export type ToolItem = { id: string; label: string; description: string; enabled: boolean; status: string; native?: boolean; category?: string }
export type ChannelItem = { id: string; label: string; fields: string[]; hints?: string[]; enabled: boolean; configured: boolean; status: string }
export type LogsState = { logFile?: string; lines: string[] }
export type SkillItem = { id: string; title: string; description: string; path: string; name?: string; status?: string }
export type ReminderItem = { id: string; text: string; dueAt: number; createdAt?: number; done?: boolean; backendFired?: boolean }
export type BmoNotification = { title: string; text: string; kind?: 'success' | 'error' | 'info' } | null

declare global {
  interface Window {
    bmoDesktop?: {
      getBmoToken?: () => Promise<string>
      saveFile: (options: { defaultPath: string; content: string; filters?: Array<{ name: string; extensions: string[] }> }) => Promise<{ ok: boolean; path?: string; error?: string }>
    }
  }
}
export type SubagentItem = {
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
export type TaskItem = { id: string; title: string; status: string; createdAt?: number; completedAt?: number }
