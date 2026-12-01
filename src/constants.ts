import {
  Bot,
  Boxes,
  Brain,
  CheckCircle2,
  Code2,
  FolderOpen,
  History,
  KeyRound,
  Radio,
  Search,
  Settings,
  Sparkles,
  TerminalSquare,
  Volume2,
  Wrench,
} from 'lucide-react'
import type { BmoState, Language, Panel } from './types'

export const navItems = [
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

export const quickActions = [
  { label: 'Pesquisar', icon: Search, prompt: 'Pesquise sobre ' },
  { label: 'Criar tarefa', icon: CheckCircle2, prompt: 'Crie uma tarefa para ' },
  { label: 'Analisar', icon: Sparkles, prompt: 'Analise isto: ' },
  { label: 'Codigo', icon: Code2, prompt: 'Ajude com este codigo: ' },
]

export const uiText = {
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

export const modelOptions = [
  'nvidia/nemotron-3-ultra-550b-a55b:free',
  'openai/gpt-oss-120b:free',
  'openai/gpt-4.1-mini',
  'anthropic/claude-sonnet-4.5',
  'google/gemini-2.5-flash',
  'meta-llama/llama-3.3-70b-instruct',
]

export const channelOptions = [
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
export const channelSchemas: Record<string, { fields: string[]; hints: string[] }> = {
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
