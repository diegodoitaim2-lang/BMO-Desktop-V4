import { useCallback, useEffect, useRef, useState } from 'react'

export type FeatureResult = { ok?: boolean; error?: string; result?: string; data?: unknown; goal?: unknown; settings?: Settings; heartbeatText?: string; skills?: Skill[]; images?: { id: string; path: string; url: string }[] }
type Settings = { dreamEnabled: boolean; dreamMinutes: number; heartbeatEnabled: boolean; heartbeatMinutes: number;
  cliAppsEnabled: boolean;
  filesEnabled: boolean; webEnabled: boolean;
  commandsEnabled: boolean; allowRuntimeChanges: boolean; imagesEnabled: boolean; imageProvider: string; imageModel: string }
type Skill = { name: string; description: string; enabled: boolean; available: boolean; deletable: boolean; unavailable_reason?: string }
type Props = { sessionId: string | null; request: (payload: Record<string, unknown>) => Promise<FeatureResult> }

export default function Features({ sessionId, request }: Props) {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [skills, setSkills] = useState<Skill[]>([])
  const [result, setResult] = useState('')
  const [busy, setBusy] = useState(false)
  const locked = useRef(false)
  const [objective, setObjective] = useState('')
  const [heartbeat, setHeartbeat] = useState('## Active tasks\n')
  const [target, setTarget] = useState('')
  const [sessionText, setSessionText] = useState('')
  const [inspectKey, setInspectKey] = useState('model')
  const [noteKey, setNoteKey] = useState('nota')
  const [note, setNote] = useState('')
  const [skillName, setSkillName] = useState('')
  const [skillZip, setSkillZip] = useState('')
  const [reviewed, setReviewed] = useState(false)
  const [reviewedName, setReviewedName] = useState('')
  const [skillQuery, setSkillQuery] = useState('')
  const [clawhubName, setClawhubName] = useState('')
  const [city, setCity] = useState('')
  const [prompt, setPrompt] = useState('')
  const [reference, setReference] = useState('')
  const [ratio, setRatio] = useState('1:1')
  const [command, setCommand] = useState('python-version')
  const [images, setImages] = useState<{ id: string; path: string; url: string }[]>([])
  const [channelConfig, setChannelConfig] = useState('{}')
  const [channel, setChannel] = useState('bmo_desktop')
  const [recipient, setRecipient] = useState('local')
  const [message, setMessage] = useState('')
  const [media, setMedia] = useState('')
  const [buttonText, setButtonText] = useState('')
  const [appName, setAppName] = useState('')
  const [appArgs, setAppArgs] = useState('[]')
  const [agentTask, setAgentTask] = useState('')
  const [agentId, setAgentId] = useState('')
  const [agentMessage, setAgentMessage] = useState('')
  const [fileTool, setFileTool] = useState('list_dir')
  const [fileParams, setFileParams] = useState('{"path":"."}')
  const [executionId, setExecutionId] = useState('')
  const invoke = useCallback(async (payload: Record<string, unknown>) => {
    const value = await request({ ...payload, sessionId: sessionId || 'local' })
    if (value.ok === false) throw new Error(value.error || 'Nao foi possivel concluir.')
    return value
  }, [request, sessionId])
  useEffect(() => {
    let active = true
    void Promise.all([invoke({ action: 'status' }), invoke({ action: 'skills.list' })]).then(([status, listed]) => {
      if (!active) return
      setSettings(status.settings || null)
      setHeartbeat(status.heartbeatText || '## Active tasks\n')
      setSkills(listed.skills || [])
    }).catch(error => { if (active) setResult(error instanceof Error ? error.message : 'Falha ao carregar recursos.') })
    return () => { active = false }
  }, [invoke])
  async function run(action: string, fields: Record<string, unknown> = {}) {
    if (locked.current) return
    locked.current = true
    setBusy(true)
    try {
      const value = await invoke({ action, ...fields })
      setResult(value.result || JSON.stringify(value.data ?? value.goal ?? value, null, 2))
      if (value.settings) setSettings(value.settings)
      if (value.images) setImages(value.images)
      if (action.startsWith('skills.')) {
        const listed = await invoke({ action: 'skills.list' })
        setSkills(listed.skills || [])
      }
      return value
    } catch (error) {
      setResult(error instanceof Error ? error.message : 'Falha ao executar recurso.')
    } finally {
      locked.current = false
      setBusy(false)
    }
  }
  function toggle(key: keyof Settings, value: boolean | number | string) {
    if (settings) setSettings({ ...settings, [key]: value })
  }
  return <div className="feature-controls">
    <section className="config-card wide">
      <h2>Metas da conversa</h2>
      <p>A meta registrada orienta as proximas mensagens desta conversa. Registre um objetivo claro e verificavel.</p>
      <label>Objetivo<textarea value={objective} onChange={e => setObjective(e.target.value)} /></label>
      <div className="button-row">
        <button disabled={busy || !objective.trim()} onClick={() => void run('goal.create', { objective })}>Registrar meta</button>
        <button disabled={busy} onClick={() => void run('goal.status')}>Consultar meta</button>
        <button disabled={busy || !objective.trim()} onClick={() => void run('goal.update', { operation: 'replace', objective })}>Substituir meta</button>
        <button disabled={busy} onClick={() => void run('goal.update', { operation: 'block', recap: 'Pausada pelo usuario no painel.' })}>Marcar bloqueada</button>
        <button disabled={busy} onClick={() => void run('goal.update', { operation: 'complete', recap: 'Conclusao confirmada pelo usuario no painel.' })}>Marcar concluida</button>
        <button disabled={busy} onClick={() => void run('goal.update', { operation: 'cancel', recap: 'Cancelada pelo usuario no painel.' })}>Cancelar meta</button>
      </div>
    </section>
    <section className="config-card wide">
      <h2>Subagentes desta conversa</h2>
      <label>Tarefa para delegar<textarea value={agentTask} onChange={e => setAgentTask(e.target.value)} /></label>
      <button disabled={busy || !agentTask.trim()} onClick={() => void run('subagents.create', { task: agentTask })}>Criar subagente</button>
      <button disabled={busy} onClick={() => void run('subagents.list')}>Listar subagentes</button>
      <label>ID do subagente<input value={agentId} onChange={e => setAgentId(e.target.value)} /></label>
      <label>Mensagem adicional<textarea value={agentMessage} onChange={e => setAgentMessage(e.target.value)} /></label>
      <div className="button-row">
        <button disabled={busy || !agentId} onClick={() => void run('subagents.check', { id: agentId })}>Consultar resultado</button>
        <button disabled={busy || !agentId || !agentMessage.trim()} onClick={() => void run('subagents.send', { id: agentId, text: agentMessage })}>Enviar orientacao</button>
        <button disabled={busy || !agentId} onClick={() => void run('subagents.cancel', { id: agentId })}>Cancelar subagente</button>
      </div>
    </section>
    {settings && <section className="config-card wide">
      <h2>Memoria automatica e tarefas periodicas</h2>
      <p>Estas rotinas usam o provedor configurado e podem consumir creditos. Executam enquanto o BMO estiver aberto.</p>
      <label><input type="checkbox" checked={settings.dreamEnabled} onChange={e => toggle('dreamEnabled', e.target.checked)} /> Consolidar memoria automaticamente (Dream)</label>
      <label>Intervalo da memoria (minutos)<input type="number" min="1" max="10080" value={settings.dreamMinutes} onChange={e => toggle('dreamMinutes', Number(e.target.value))} /></label>
      <label><input type="checkbox" checked={settings.heartbeatEnabled} onChange={e => toggle('heartbeatEnabled', e.target.checked)} /> Verificar tarefas periodicamente (Heartbeat)</label>
      <label>Intervalo das tarefas (minutos)<input type="number" min="1" max="10080" value={settings.heartbeatMinutes} onChange={e => toggle('heartbeatMinutes', Number(e.target.value))} /></label>
      <label>Tarefas ativas<textarea rows={5} value={heartbeat} onChange={e => setHeartbeat(e.target.value)} /></label>
      <div className="button-row">
        <button disabled={busy} onClick={() => void run('configure', { settings })}>Salvar configuracoes</button>
        <button disabled={busy} onClick={() => void run('heartbeat.save', { text: heartbeat })}>Salvar tarefas</button>
        <button disabled={busy} onClick={() => void run('dream.run')}>Consolidar memoria agora</button>
        <button disabled={busy} onClick={() => void run('heartbeat.run')}>Verificar tarefas agora</button>
      </div>
    </section>}
    <section className="config-card wide">
      <h2>Conversas conectadas</h2>
      <p>Liste os identificadores @ das conversas, leia o historico ou envie uma mensagem para outra conversa.</p>
      <label>Conversa de destino<input placeholder="@nome" value={target} onChange={e => setTarget(e.target.value)} /></label>
      <label>Mensagem ou texto para buscar<textarea value={sessionText} onChange={e => setSessionText(e.target.value)} /></label>
      <div className="button-row">
        <button disabled={busy} onClick={() => void run('sessions.list')}>Listar conversas</button>
        <button disabled={busy || !target} onClick={() => void run('sessions.read', { target })}>Ler conversa</button>
        <button disabled={busy || !sessionText.trim()} onClick={() => void run('sessions.search', { query: sessionText })}>Buscar historico</button>
        <button disabled={busy || !target || !sessionText.trim()} onClick={() => void run('sessions.send', { target, text: sessionText })}>Enviar para essa conversa</button>
      </div>
    </section>
    <section className="config-card wide">
      <h2>Skills</h2>
      <p>As skills locais e incluidas no Nanobot sao mostradas aqui. Skills importadas ficam desativadas ate sua revisao.</p>
      {skills.map(skill => <div className="tool-card" key={skill.name}>
        <strong>{skill.name}</strong><p>{skill.description}</p>
        <small>{skill.enabled ? 'Ativada' : 'Desativada'}{!skill.available ? ` — ${skill.unavailable_reason || 'Dependencias ausentes'}` : ''}</small>
        <div className="button-row">
          <button disabled={busy} onClick={() => { setReviewed(false); setReviewedName(skill.name); void run('skills.detail', { name: skill.name }) }}>Ler conteudo</button>
          <button disabled={busy || (!skill.enabled && (!reviewed || reviewedName !== skill.name))} onClick={() => void run('skills.enable', { name: skill.name, enabled: !skill.enabled })}>{skill.enabled ? 'Desativar' : 'Ativar'}</button>
          {skill.deletable && <button disabled={busy} onClick={() => void run('skills.delete', { name: skill.name })}>Remover</button>}
        </div>
      </div>)}
      <label><input type="checkbox" checked={reviewed} disabled={!reviewedName} onChange={e => setReviewed(e.target.checked)} /> Revisei {reviewedName || 'a skill selecionada'} e autorizo seu uso pelo BMO.</label>
      <label>Nome para importar<input placeholder="minha-skill" value={skillName} onChange={e => setSkillName(e.target.value)} /></label>
      <label>Arquivo ZIP da skill<input type="file" accept=".zip" onChange={e => {
        const file = e.target.files?.[0]
        setSkillZip('')
        if (!file) return
        if (file.size > 10 * 1024 * 1024) { setResult('ZIP excede 10 MiB.'); return }
        const reader = new FileReader()
        reader.onload = () => setSkillZip(String(reader.result).split(',')[1] || '')
        reader.readAsDataURL(file)
      }} /></label>
      <button disabled={busy || !skillName || !skillZip} onClick={() => void run('skills.install', { name: skillName, zip: skillZip })}>Importar desativada</button>
      <label>Buscar skills nos catalogos<input value={skillQuery} onChange={e => setSkillQuery(e.target.value)} /></label>
      <button disabled={busy || skillQuery.trim().length < 2} onClick={() => void run('skills.search', { query: skillQuery })}>Buscar skills</button>
      <button disabled={busy || skillQuery.trim().length < 2} onClick={() => void run('clawhub.search', { query: skillQuery })}>Buscar no ClawHub</button>
      <label>Identificador ClawHub<input placeholder="@autor/nome-da-skill" value={clawhubName} onChange={e => setClawhubName(e.target.value)} /></label>
      <p>Informe autor e nome para escolher a skill correta. Ela sera instalada desativada.</p>
      <button disabled={busy || !clawhubName} onClick={() => void run('clawhub.install', { name: clawhubName })}>Instalar do ClawHub desativada</button>
    </section>
    <section className="config-card wide">
      <h2>Canais e mensagens separadas</h2>
      <p>Consulte o estado real dos canais e a caixa de entrada do BMO. A configuracao usa os campos oficiais do canal e fica salva somente neste computador.</p>
      <label>Configuracao dos canais (JSON)<textarea rows={5} value={channelConfig} onChange={e => setChannelConfig(e.target.value)} placeholder={'{"telegram":{"enabled":true,"token":"...","allowFrom":["seu-id"]}}'} /></label>
      <button disabled={busy} onClick={() => { try { void run('channels.save', { channels: JSON.parse(channelConfig) }).then(value => { if (value) setChannelConfig('{}') }) } catch { setResult('JSON de canais invalido.') } }}>Salvar e conectar canais</button>
      <button disabled={busy} onClick={() => void run('channels.status')}>Consultar conexoes</button>
      <button disabled={busy} onClick={() => void run('inbox')}>Ler caixa de entrada</button>
      <label>Canal<input value={channel} onChange={e => setChannel(e.target.value)} /></label>
      <label>Destinatario<input value={recipient} onChange={e => setRecipient(e.target.value)} /></label>
      <label>Mensagem<textarea value={message} onChange={e => setMessage(e.target.value)} /></label>
      <label>Anexo na pasta de trabalho (opcional)<input value={media} onChange={e => setMedia(e.target.value)} /></label>
      <label>Botoes separados por virgula (opcional)<input value={buttonText} onChange={e => setButtonText(e.target.value)} /></label>
      <button disabled={busy || !message.trim() || !recipient || !channel} onClick={() => void run('message.send', {
        text: message, channel, target: recipient, media: media ? [media] : [],
        buttons: buttonText ? [buttonText.split(',').map(value => value.trim()).filter(Boolean)] : [],
      })}>Enviar mensagem</button>
    </section>
    <section className="config-card wide">
      <h2>Estado do BMO e bloco de notas</h2>
      <label>Informacao para consultar<select value={inspectKey} onChange={e => setInspectKey(e.target.value)}>
        {['model', 'model_preset', 'context_window_tokens', 'workspace_sandbox', 'exec_config', 'web_config', 'request', 'scratchpad'].map(key => <option key={key}>{key}</option>)}
      </select></label>
      <button disabled={busy} onClick={() => void run('runtime.inspect', { key: inspectKey })}>Consultar</button>
      {settings && <label><input type="checkbox" checked={settings.allowRuntimeChanges} onChange={e => toggle('allowRuntimeChanges', e.target.checked)} /> Permitir ao BMO alterar suas configuracoes de execucao e notas (salvar configuracoes para aplicar)</label>}
      <label>Nome da nota<input value={noteKey} onChange={e => setNoteKey(e.target.value)} /></label>
      <label>Conteudo<textarea value={note} onChange={e => setNote(e.target.value)} /></label>
      <button disabled={busy || !settings?.allowRuntimeChanges} onClick={() => void run('scratchpad.set', { key: noteKey, value: note })}>Salvar nota temporaria</button>
    </section>
    {settings && <section className="config-card wide">
      <h2>Comandos permitidos</h2>
      <label><input type="checkbox" checked={settings.filesEnabled} onChange={e => toggle('filesEnabled', e.target.checked)} /> Permitir ferramentas de arquivos na pasta de trabalho</label>
      <label><input type="checkbox" checked={settings.webEnabled} onChange={e => toggle('webEnabled', e.target.checked)} /> Permitir busca e leitura de paginas na internet</label>
      <p>Esta permissao libera somente consultas de versao de Python/Node e estado do Git. Scripts e comandos livres continuam bloqueados.</p>
      <label><input type="checkbox" checked={settings.commandsEnabled} onChange={e => toggle('commandsEnabled', e.target.checked)} /> Autorizo executar os comandos desta lista</label>
      <button disabled={busy} onClick={() => void run('configure', { settings })}>Salvar permissoes</button>
      <select value={command} onChange={e => setCommand(e.target.value)}>
        <option value="python-version">Versao do Python</option><option value="node-version">Versao do Node</option><option value="git-status">Estado do Git na pasta de trabalho</option>
      </select>
      <button disabled={busy || !settings.commandsEnabled} onClick={() => void run('command.run', { command })}>Executar consulta</button>
    </section>}
    <section className="config-card wide">
      <h2>Clima</h2><label>Cidade<input value={city} onChange={e => setCity(e.target.value)} /></label>
      <button disabled={busy || !city.trim()} onClick={() => void run('weather', { city })}>Consultar clima e previsao</button>
    </section>
    <section className="config-card wide">
      <h2>Ferramentas avancadas de arquivos</h2>
      <p>Consulte os parametros reais da ferramenta antes de executar. Alteracoes afetam arquivos da pasta de trabalho.</p>
      <label>Ferramenta<select value={fileTool} onChange={e => setFileTool(e.target.value)}>
        {['list_dir', 'read_file', 'write_file', 'edit_file', 'apply_patch', 'find_files', 'grep', 'rg'].map(name => <option key={name}>{name}</option>)}
      </select></label>
      <button disabled={busy} onClick={() => void run('files.schema', { name: fileTool })}>Consultar parametros</button>
      <label>Parametros (objeto JSON)<textarea value={fileParams} onChange={e => setFileParams(e.target.value)} /></label>
      <button disabled={busy || !settings?.filesEnabled} onClick={() => {
        try { void run('files.execute', { name: fileTool, params: JSON.parse(fileParams) }) } catch { setResult('Parametros devem ser um objeto JSON valido.') }
      }}>Executar ferramenta de arquivos</button>
      <h3>Processos de comandos</h3>
      <button disabled={busy || !settings?.commandsEnabled} onClick={() => void run('execution.sessions')}>Listar processos desta conversa</button>
      <label>ID do processo<input value={executionId} onChange={e => setExecutionId(e.target.value)} /></label>
      <button disabled={busy || !executionId || !settings?.commandsEnabled} onClick={() => void run('execution.poll', { id: executionId })}>Consultar processo</button>
      <button disabled={busy || !executionId || !settings?.commandsEnabled} onClick={() => void run('execution.terminate', { id: executionId })}>Encerrar processo</button>
    </section>
    {settings && <section className="config-card wide">
      <h2>Aplicativos de linha de comando</h2>
      <p>Somente aplicativos instalados pelo catalogo oficial podem ser executados aqui. Eles podem alterar arquivos e usar a rede conforme sua funcao.</p>
      <label><input type="checkbox" checked={settings.cliAppsEnabled} onChange={e => toggle('cliAppsEnabled', e.target.checked)} /> Autorizo instalar e executar os aplicativos que eu selecionar</label>
      <button disabled={busy} onClick={() => void run('configure', { settings })}>Salvar permissao de aplicativos</button>
      <button disabled={busy} onClick={() => void run('apps.list')}>Listar aplicativos instalados</button>
      <button disabled={busy} onClick={() => void run('apps.catalog')}>Consultar catalogo oficial</button>
      <label>Nome do aplicativo no catalogo<input value={appName} onChange={e => setAppName(e.target.value)} /></label>
      <label>Argumentos (lista JSON)<input value={appArgs} onChange={e => setAppArgs(e.target.value)} /></label>
      <div className="button-row">{(['install', 'update', 'uninstall', 'test', 'run'] as const).map((action, index) =>
        <button key={action} disabled={busy || !settings.cliAppsEnabled || !appName} onClick={() => {
          try { void run('apps.' + action, { name: appName, args: JSON.parse(appArgs) }) } catch { setResult('Argumentos devem ser uma lista JSON, como ["--help"].') }
        }}>{['Instalar', 'Atualizar', 'Desinstalar', 'Testar', 'Executar'][index]}</button>)}</div>
    </section>}
    {settings && <section className="config-card wide">
      <h2>Criar e editar imagens</h2><p>Usa o provedor configurado e pode consumir creditos. Para editar, informe o caminho de uma imagem na pasta de trabalho.</p>
      <label><input type="checkbox" checked={settings.imagesEnabled} onChange={e => toggle('imagesEnabled', e.target.checked)} /> Permitir geracao de imagens</label>
      <label>Provedor<input value={settings.imageProvider} onChange={e => toggle('imageProvider', e.target.value)} /></label>
      <label>Modelo<input value={settings.imageModel} onChange={e => toggle('imageModel', e.target.value)} /></label>
      <button disabled={busy} onClick={() => void run('configure', { settings })}>Salvar configuracao de imagens</button>
      <label>Descricao<textarea value={prompt} onChange={e => setPrompt(e.target.value)} /></label>
      <label>Imagem de referencia (opcional)<input value={reference} onChange={e => setReference(e.target.value)} /></label>
      <select value={ratio} onChange={e => setRatio(e.target.value)}>{['1:1', '16:9', '9:16'].map(value => <option key={value}>{value}</option>)}</select>
      <button disabled={busy || !settings.imagesEnabled || !prompt.trim()} onClick={() => void run('images.generate', { prompt, references: reference ? [reference] : [], ratio })}>Gerar imagem</button>
      {images.map(image => <figure key={image.id}><img src={image.url} alt="Imagem gerada pelo provedor configurado" style={{ maxWidth: '100%', maxHeight: 420 }} />
        <figcaption><button onClick={() => setReference(image.path)}>Usar como referencia para editar</button><a href={image.url} download={image.id + '.png'}>Salvar imagem</a></figcaption></figure>)}
    </section>}
    <section className="config-card wide" aria-live="polite"><h2>Resultado da operacao</h2>
      <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxHeight: 420, overflow: 'auto' }}>{busy ? 'Processando...' : result || 'Os resultados aparecem aqui.'}</pre>
    </section>
  </div>
}
