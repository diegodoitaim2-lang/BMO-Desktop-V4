import { closeChatSockets } from './chatTransport'

export const activeFetchControllers = new Set<AbortController>()
let fetchCancellationGeneration = 0

export function responseError(data: Record<string, unknown>, status: number) {
  return [data.error, data.detail, data.traceId ? `traceId: ${data.traceId}` : ''].filter(Boolean).join('\n') || `Backend respondeu ${status}`
}

export function abortActiveFetches() {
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

export async function _ensureBmoToken(): Promise<string> {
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

export async function _resolveBmoToken(): Promise<string> {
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

export async function getBmoHeaders(): Promise<Record<string,string>> {
  const token = await _ensureBmoToken()
  if (token) return { 'X-BMO-Token': token }
  return {}
}

export async function _fetchWithRetry(path: string, options: RequestInit, retries: number = 3): Promise<Response> {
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

export async function getJson<T>(path: string): Promise<T> {
  const response = await _fetchWithRetry(path, {})
  const data = await response.json().catch(() => ({} as Record<string, unknown>))
  if (!response.ok) throw new Error(responseError(data, response.status))
  return data as T
}

export async function postJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await _fetchWithRetry(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await response.json().catch(() => ({} as Record<string, unknown>))
  if (!response.ok) throw new Error(responseError(data, response.status))
  return data as T
}
