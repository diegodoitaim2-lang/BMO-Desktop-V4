import { useState } from 'react'

type Props = { request: (payload: Record<string, unknown>) => Promise<{ ok?: boolean; result?: string; error?: string }> }

export default function Automations({ request }: Props) {
  const [name, setName] = useState('')
  const [message, setMessage] = useState('')
  const [minutes, setMinutes] = useState(60)
  const [jobId, setJobId] = useState('')
  const [result, setResult] = useState('')
  const [busy, setBusy] = useState(false)
  async function run(action: string) {
    setBusy(true)
    try {
      const payload: Record<string, unknown> = { action }
      if (action === 'add') Object.assign(payload, { name, message, every_seconds: minutes * 60 })
      if (action === 'update') Object.assign(payload, { job_id: jobId, name, message, every_seconds: minutes * 60 })
      if (['remove', 'enable', 'disable', 'history'].includes(action)) payload.job_id = jobId
      if (action === 'list') payload.include_disabled = true
      const response = await request(payload)
      setResult(response.ok ? response.result || 'Concluido.' : response.error || 'Nao foi possivel concluir.')
    } catch (error) {
      setResult(error instanceof Error ? error.message : 'Falha ao acessar os agendamentos.')
    } finally {
      setBusy(false)
    }
  }
  return <section className="config-card wide">
    <h2>Agendamentos</h2>
    <p>Crie tarefas recorrentes ou consulte e altere as existentes. O BMO precisa estar aberto para executa-las.</p>
    <label>Nome<input value={name} onChange={e => setName(e.target.value)} /></label>
    <label>O que o BMO deve fazer<textarea value={message} onChange={e => setMessage(e.target.value)} /></label>
    <label>Repetir a cada (minutos)<input type="number" min="1" value={minutes} onChange={e => setMinutes(Number(e.target.value))} /></label>
    <div className="button-row">
      <button disabled={busy || !message.trim() || minutes < 1} onClick={() => void run('add')}>Criar</button>
      <button disabled={busy} onClick={() => void run('list')}>Listar tarefas</button>
    </div>
    <label>ID da tarefa (mostrado na lista)<input value={jobId} onChange={e => setJobId(e.target.value)} /></label>
    <div className="button-row">
      <button disabled={busy || !jobId || !name || !message || minutes < 1} onClick={() => void run('update')}>Salvar alteracoes</button>
      <button disabled={busy || !jobId} onClick={() => void run('disable')}>Pausar</button>
      <button disabled={busy || !jobId} onClick={() => void run('enable')}>Retomar</button>
      <button disabled={busy || !jobId} onClick={() => void run('history')}>Ver execucoes</button>
      <button disabled={busy || !jobId} onClick={() => void run('remove')}>Excluir tarefa</button>
    </div>
    <pre role="status" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{busy ? 'Processando...' : result}</pre>
  </section>
}
