# Continuar a recuperacao no Windows

Esta e uma base consolidada em verificacao. Ainda nao e o instalador final.

1. Mantenha a instalacao atual intacta e copie sua pasta `%USERPROFILE%\.bmo` com o BMO fechado.
2. Extraia este projeto em outra pasta. Use Python 3.12 x64 e Node compativel com Vite 8 (22.12 ou superior).
3. Os tres modelos ja estao incluidos neste ZIP. Se forem perdidos em outra copia, execute `python tools\download_runtime_models.py`. Execute `python tools\check_windows_assets.py`; o retorno deve ser zero. A verificacao de presenca nao substitui teste funcional de audio.
4. Para testes separados dos seus dados, abra um terminal e defina `set BMO_HOME=%TEMP%\bmo-recuperacao-teste`. Inicie o Electron pelo mesmo terminal; backend e preferencias de desktop respeitam essa pasta.
5. Execute `python -m pip install -r requirements-backend.txt` e `npm ci`. Depois execute `python tools\run_recovery_checks.py`.
6. Execute `build_vm.bat` para compilar o backend e o instalador. O script interrompe em falhas e nao certifica o resultado automaticamente.
7. Verifique iniciar/fechar/reiniciar, token/autenticacao, chat com provedor configurado, lembrete com botoes, subagente/cancelamento, agendamento, persistencia, arquivos, voz, microfone, Hey BMO, bandeja, atalho e autostart.
8. Mantenha as funcionalidades faltantes como pendentes ate verificar os fluxos indicados no relatorio. Nao use apenas existencia de botao ou ferramenta como prova.

## Voltar aos dados anteriores

Feche o BMO e confirme que nao ha backend em execucao. Preserve a pasta atual antes de restaurar. Reponha o backup completo da pasta `.bmo` e use a versao anterior do aplicativo. O backup automatico desta atualizacao fica em `.bmo\backups\before-nanobot-v0.4.0-...`; o caminho exato e registrado em `.bmo\config\nanobot-v0.4.0-migration.json`.

Nao misture individualmente arquivos SQLite de versoes diferentes. A restauracao deve ocorrer com o aplicativo parado e com o conjunto completo de dados correspondente.

## Verificação das novas funções

Em Ferramentas, confira metas, subagentes, sessões @handle, memória, permissões, arquivos, clima, imagens e apps; em Skills, confira criação/importação desativada e revisão. Teste resposta em trechos e botão Parar. Dream/heartbeat ficam desligados por padrão: habilite apenas na cópia de teste. Comandos permitem somente consultas fixas; apps usam registro oficial e permissão, não um sandbox de Windows.

ClawHub precisa de Node/npm e rede. Skills importadas entram desativadas. Serviços de imagens, clima e canais precisam de verificação real separada; estado salvo não comprova entrega. Instale as dependências opcionais necessárias ao canal escolhido e configure credenciais somente localmente. Não compartilhe chaves nem a pasta de configuração.

Para o teste opcional de interface: instale Playwright e Chromium em ambiente de desenvolvimento, execute o build e `node tools/test_ui.cjs`. Se necessário configure `BMO_TEST_PYTHON` para Python e `BMO_TEST_CHROMIUM` para o navegador. Os cinco fluxos usam provedor de teste e não substituem testes manuais com sua conta.

Guarde resultados em `test-results/recovery/` e atualize o relatório com resultados concretos. Se ocorrer falha, registre a etapa e o erro sem incluir tokens. Não marque Windows como aprovado apenas porque os testes Linux passaram.

## Conferir o resultado do build

Após `build_vm.bat`, execute `python tools\test_packaged_backend.py`. Esse comando usa o `.exe` em `electron-release/win-unpacked/resources/bmo_backend/` e dados temporários. Não usa sua instalação atual. Resultados ficam em `windows-packaged-backend.json` e `.log`.

O build chama `python tools\check_windows_build.py`: deve encontrar o instalador exato, app/backend x64 e os recursos/modelos corretos. Relatório em `windows-build.json`. A checagem não substitui instalar/abrir o aplicativo, testar áudio e usar seu provedor.

`tools/test_nanobot_runtime.ps1` foi corrigido para poder ser chamado de qualquer pasta, sem caminho fixo antigo. A suíte principal agora contém 16 verificações locais.
