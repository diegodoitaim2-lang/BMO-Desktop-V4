const sockets = new Set<WebSocket>()

export function closeChatSockets() {
  for (const socket of sockets) socket.close()
  sockets.clear()
}

export function socketChat<T>(url: string, token: string, payload: unknown, onDelta: (text: string) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(url)
    sockets.add(socket)
    let finished = false
    const timer = window.setTimeout(() => finish(new Error('A conversa excedeu o tempo de espera.')), 310000)
    const finish = (error?: Error, data?: T) => {
      if (finished) return
      finished = true
      window.clearTimeout(timer)
      sockets.delete(socket)
      socket.close()
      if (error) reject(error)
      else resolve(data as T)
    }
    socket.onopen = () => socket.send(JSON.stringify({ token, payload }))
    socket.onmessage = event => {
      try {
        const packet = JSON.parse(String(event.data))
        if (packet.type === 'delta') onDelta(String(packet.text || ''))
        if (packet.type === 'done') finish(undefined, packet.data as T)
        if (packet.type === 'error') finish(new Error(String(packet.error || 'Falha na conversa.')))
      } catch {
        finish(new Error('Resposta de conversa invalida.'))
      }
    }
    // A failed connection is never replayed as HTTP: the server may already have acted.
    socket.onerror = () => finish(new Error('A conexao da conversa falhou.'))
    socket.onclose = () => { if (!finished) finish(new Error('A conversa foi desconectada; nenhuma mensagem foi reenviada automaticamente.')) }
  })
}
