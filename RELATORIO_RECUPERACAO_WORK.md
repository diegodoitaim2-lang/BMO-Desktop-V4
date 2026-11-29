# BMO Desktop — relatório consolidado de recuperação

Atualização: 09/11/2026. Base recebida preservada; não houve reinício do projeto nem substituição das correções pelo repositório original.

## Resultado e limite da entrega

A integração local foi ampliada e verificada com ferramentas oficiais, armazenamento real e testes de interface. O pacote contém fontes, frontend compilado, modelos, testes, evidências e roteiro Windows. **Ainda não é um instalador Windows validado.** Não há fundamento para afirmar que todas as 74 capacidades do relatório antigo estão certificadas: ele analisou outra organização de arquivos. A matriz abaixo acompanha suas 17 prioridades sem inventar porcentagem.

## Estabilização preservada e ampliada

- Mantidos token, CORS, validação JSON, limites de tamanho, backups anteriores à migração, lembretes e cancelamento. Testes usam diretórios temporários.
- Chat e API compartilham o registro oficial de ferramentas. Erros e timeouts são propagados; timeout cancela a operação. Corrigida resposta vazia do motor que antes causava erro ao gravar histórico.
- A primeira conversa recebe identificador antes da chamada ao motor; metas, mensagens, histórico e cancelamento usam a mesma sessão.
- Exclusão limpa SQLite, tarefas associadas e entradas identificadas no diário. Limpeza geral remove também diário legado sem identificador. Memória consolidada e backups permanecem: não é apagamento de todas as lembranças.
- Botão Parar encerra o transporte e cancela a chamada direta do motor. Não há reenvio automático de uma chamada WebSocket parcialmente executada.
- WebSocket local autentica antes da conversa, valida origem, limita conexões/tamanho e entrega trechos reais em ordem. O socket padrão não autenticado do SDK permanece desativado.
- Texto de privacidade corrigido para informar uso dos provedores e canais configurados. Chaves não retornam nos estados dos canais.

## Nanobot oficial

Tag **v0.4.0**, repositório `https://github.com/HKUDS/nanobot`, commit `8f7a7d17590de7ab187650381894dba2b9e060ab`, objeto da tag `59d435ff79c2681023b2e85fc919b3cf1c367cca`, licença MIT. Comparação renovada: **821 arquivos, zero diferenças**. Adaptações BMO ficam fora do código oficial. Versão fixada em `NANOBOT_VERSION.json`.

## Matriz das prioridades do relatório Nanobot

“Verificado localmente” usa SDK e arquivos reais; o provedor de linguagem é determinístico nos testes. Não certifica contas externas ou hardware.

| Item | Entrega e evidência | Limite restante |
|---|---|---|
| 1. exec / my / CLI e permissão | Controles reais; inspeção, revogação e subprocesso verificados | Comandos livres não implementados: só consultas fixas; nenhum sandbox de SO |
| 2. Subagentes | Criar, consultar, enviar e cancelar pelo gerenciador oficial; testes de runtime | Provedor real e notificação Electron no Windows |
| 3. Goals | Criar/atualizar/encerrar na sessão; permissão explícita; fluxo UI verificado | Execução prolongada com provedor real |
| 4. Dream | Controle, execução manual/agendada, memória e cursor reais; cursor preservado em falha | Qualidade da consolidação com provedor real; desligado por padrão |
| 5. Heartbeat | Controle, agenda, leitura de tarefas e descarte de lista vazia verificados | Tarefas reais de longa duração; desligado por padrão |
| 6. Cron | Adicionar/editar/pausar/retomar/executar/excluir e histórico; SDK real | Notificações e persistência do aplicativo empacotado |
| 7. ClawHub / skills | Criar/importar ZIP/revisar/ativar/excluir; busca e instalação real de `@steipete/weather` | Skill entra desativada; scripts de terceiros não foram executados |
| 8. Imagens | Gerar/editar com referências, persistir e pré-visualizar; teste com cliente de imagem simulado | Conta/modelo de imagem pagos não chamados |
| 9. Clima | Painel e consulta com cidade codificada e host fixo; resposta simulada e consulta HTTPS real pelo handler BMO aprovadas | Disponibilidade futura do serviço depende da rede |
| 10. Iniciar com Windows | Preferência ligada ao Electron; teste do adaptador aprovado | Registro real de inicialização Windows |
| 11. Streaming | Trechos reais via WebSocket; autenticação/origem/ordem/cancelamento e UI testados | Electron empacotado e provedor real |
| 12. Sessões @handle | Listar/ler/buscar/enviar; entrega real ao destino verificada | Conversas reais simultâneas com provedor |
| 13. Hey BMO | Modelo original recuperado e inferência sintética aprovada | Microfone e executável Windows |
| 14. Limpar histórico | Sessões, diário e legado verificados; bloqueio durante conversa ativa | Memória consolidada/backups preservados intencionalmente |
| 15. Run CLI Apps | Catálogo/instalação/atualização/remoção/teste/execução via SDK e permissão; app de teste executado com argv | Instalação de aplicativos reais e permissões Windows |
| 16. Message | Canal desktop real e caixa persistida; anexos/botões verificados | Entrega em contas externas não testada |
| 17. Scratchpad | Interface, leitura/gravação reais e permissão verificadas | Conteúdo temporário, não memória permanente |

Também foram expostas as ferramentas oficiais de arquivos: escrita, leitura, edição por ocorrência, patch, busca por nome e conteúdo. Testes verificam efeitos nos arquivos e revogação. Acesso permanece restrito ao workspace; exec/CLI/imagens e alterações de runtime exigem ativação. Controles antigos que apenas aparentavam alterar permissões foram desativados.

Canais usam o ChannelManager real, com descoberta correta de 19 manifestos, configuração persistida e estado de execução. Uma configuração salva ou um módulo listado não prova conexão. Dependências opcionais e credenciais de cada canal precisam de validação individual. O canal desktop foi efetivamente testado.

## Verificações reproduzíveis

Na pasta do projeto: `python tools/run_recovery_checks.py`. São **16 verificações aprovadas**, com códigos de saída e logs em `test-results/recovery/`.

| Verificação | Evidência |
|---|---|
| HTTP local | 6 testes: autenticação/CORS/JSON, lembretes, primeira sessão e resposta vazia |
| Runtime oficial | 11 testes: ferramentas, cron, memória, backup, subagentes, exclusão e cancelamento |
| Novas funções | 17 testes: metas, permissões, subprocesso, arquivos, memória, skills, mensagens, imagens, clima, sessões e parada |
| WebSocket | 2 testes reais de socket: autenticação/origem, ordem e desconexão |
| Processo backend | Inicialização real e HTTP autenticado com token recebido por stdout |
| API, BOM e fallback | Verificações existentes aprovadas |
| Migração | 10 grupos estruturais; não significa cobertura funcional completa |
| Electron | Sintaxe e 1 teste do adaptador de autostart |
| Frontend / Python | Build Vite/TypeScript, lint e compilação backend aprovados |
| Checagem do pacote Windows | 5 testes: layout, instalador ausente, arquitetura errada, recurso ausente e modelo divergente |
| Modelos Windows | Presença e hashes aprovados; não substituem execução nativa |

Teste adicional `tools/test_ui.cjs`: **5 fluxos aprovados**, nenhum erro de página. Navegador Chromium com frontend compilado e backend real isolado; somente o provedor é de teste. Fluxos: meta na sessão, configuração Dream, criação de skill desativada, streaming em vários trechos e botão Parar. Resultado em `ui.json`. Não é teste do Electron nativo.

Para reproduzir o teste opcional de UI, instale Playwright/Chromium em ambiente de desenvolvimento e execute `node tools/test_ui.cjs`; `BMO_TEST_CHROMIUM` permite selecionar o executável. O navegador utilizado nos testes não acompanha a distribuição.

ClawHub: CLI fixada em `0.25.1`; busca e instalação reais em diretório temporário, importação local desativada, nenhum script da skill executado. Evidência em `clawhub-live.json`. Requer Node/npm e acesso à rede. Importação de ZIP rejeita caminhos externos e links simbólicos, com limites de arquivos e tamanho.

Imagens foram testadas com respostas controladas; não houve chamada paga. Clima teve também consulta HTTPS real para São Paulo, pelo handler de produção, aprovada e registrada em `weather-live.json`. Ferramentas, scheduler, sessões, memória, diretórios e processos mencionados como reais não são simples mocks. Não foram usadas credenciais pessoais para dar aparência de validação.

## Recuperacao dos modelos apos receber o repositorio original

Repositorio fornecido: `https://github.com/diegodoitaim2-lang/bmo-nanobot-desktop`, commit consultado `08bb671f82bcc0ba74b69bb77b4f5151826d1efe`. Nenhum codigo dessa copia substituiu as correcoes consolidadas.

- **Hey BMO:** recuperado o objeto Git LFS original, 205430 bytes, SHA-256 `2b359120c5facbc7cfe58e87812cb7c303b697f3360cb99d3cd6f9a5e1dd64b9`. ONNX Runtime carregou o modelo e executou uma entrada sintetica com resultado finito. Isso nao comprova deteccao por microfone.
- **Piper Faber:** ausente do GitHub porque foi excluido pelo `.gitignore`; recuperado de `rhasspy/piper-voices` no Hugging Face, revisao `4ddc3e5fe132918785d98c0c8c7d6ca295c0034c`. O JSON oficial corresponde exatamente ao JSON que ja estava no BMO. O modelo carregou e gerou 6912 amostras finitas a partir de fonemas de teste. Nao houve reproducao de audio no Windows.
- **Whisper base:** tambem excluido pelo `.gitignore`; recuperado de `ggerganov/whisper.cpp` no Hugging Face. Arquivo de 147951465 bytes; SHA-1 conferido com o publicado pelo mantenedor: `465707469ff3a37a2b9b8d8f89f2f99de7299dac`. Nao houve teste de transcricao pelo executavel Windows.

Hashes SHA-256 e resultados constam em `test-results/recovery/models-recovered.json`. A verificacao `python tools/check_windows_assets.py` agora passou. `python tools/download_runtime_models.py` confirmou os hashes dos tres arquivos; seu caminho publico de recuperacao do Hey BMO tambem foi conferido.

O bloqueio dos arquivos ausentes foi resolvido. **Nao e necessario reenviar o codigo-fonte ou esses modelos.** Continua necessario um ambiente Windows para verificar instalador, processo empacotado, bandeja, atalhos, autostart, notificacoes e audio. A conexao real com o provedor deve ser configurada localmente, sem publicar chaves.


## Preparação Windows e pendências reais

`build_vm.bat` interrompe em erros, preserva stdout necessário ao token e inclui os novos módulos backend/WebSocket. Os modelos reais acompanham o pacote e possuem recuperação por hash. `CONTINUAR_NO_WINDOWS.md` contém o roteiro e a restauração de dados.

Faltam execução nativa e correções que ela eventualmente revelar: resolução de dependências Python/PyInstaller, instalador, abertura/fechamento/reinício, bandeja, atalhos, autostart, notificações, Piper/Whisper/Hey BMO com microfone e alto-falantes. Faltam ainda provedor real, geração de imagem real e cada canal externo escolhido. Execução livre de comandos continua fora da implementação verificada.

O ambiente desta recuperação é Linux: não há como certificar instalador ou áudio Windows aqui. Não é necessário reenviar fonte ou modelos. Credenciais devem ser configuradas localmente, nunca incluídas no ZIP.

## Conteúdo e preservação

ZIP com fontes consolidadas, frontend compilado, três modelos, licenças, testes, logs finais, instruções e manifesto SHA-256. Exclui caches, dependências reinstaláveis, dados pessoais e chaves. O ZIP original permanece preservado. Relatórios históricos permanecem identificados como históricos. Não substitua sua instalação sem backup e validação em pasta separada.

## Continuação: checagem de entrega Windows e clima real

- `build_vm.bat` agora remove apenas instaladores gerados antigos antes do build e exige o instalador com nome/versionamento esperado. Não usa mais a busca recursiva por qualquer `.exe`, que poderia aceitar apenas o aplicativo descompactado.
- `tools/check_windows_build.py` verifica executáveis PE, arquitetura x64 de app/backend, recursos e correspondência de modelos com a fonte. Grava resultado em `windows-build.json`; estrutura aprovada não declara execução nativa aprovada.
- Corrigido `tools/test_nanobot_runtime.ps1`: sem caminho fixo para pasta antiga, executa os testes locais a partir da própria localização e propaga falhas.
- Adicionado `python tools/test_packaged_backend.py`: no Windows executa o backend realmente empacotado, com dados temporários, e verifica inicialização, token, HTTP e autenticação. Em Linux encerra com código 2 e mensagem de não execução; não produz aprovação falsa. O caminho compartilhado de teste do processo passou novamente usando Python neste ambiente. O teste do `.exe` permanece pendente.
- A consulta de clima foi verificada ao vivo pelo mesmo handler usado pela interface, não apenas por uma chamada de rede separada.

Sem acesso a Windows neste ambiente, a próxima etapa efetiva é executar `build_vm.bat` e `python tools/test_packaged_backend.py` nesse sistema, seguir o roteiro manual de áudio/desktop e corrigir eventuais falhas registradas.

O executor agora exige também o resumo final `Ran ... OK` nos testes unittest, além do código de saída zero, para não aprovar logs incompletos. A rodada final passou as 16 verificações com esse critério.
