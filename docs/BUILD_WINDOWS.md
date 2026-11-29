# Build do instalador Windows x64

Execute `npm run electron:build` na raiz do projeto. Esse comando e os atalhos `build-electron.bat` e `build-self-contained.bat` usam `build_vm.bat`.

O ambiente de build precisa das dependências Node de `package-lock.json`, incluindo as de desenvolvimento, e das dependências Python de `requirements-backend.txt`, que inclui `requirements-nanobot.txt`. O script prioriza o Python de `.venv\Scripts`. O provisionamento desses pacotes é uma etapa separada. Para compilar offline, prepare também os caches do Electron e das ferramentas do electron-builder.

O script verifica os insumos, compila o frontend em `dist`, gera o backend em `backend-dist\bmo_backend` e chama o electron-builder para produzir o instalador NSIS x64. Para compilar somente o frontend, use `npm run build`.

A configuração de empacotamento fica em `package.json`. O hook `build-support/after-pack.cjs` aplica o ícone com o rcedit incluído nas dependências Windows bloqueadas no lockfile. De `build-support`, o builder usa `icon.ico` para o aplicativo e `electron-installer.nsh` durante a compilação do instalador. A lista de recursos copia o ícone e `redist\vc_redist.x64.exe` para `resources`. O instalador de WebView2 fica fora do pacote.

O resultado esperado é `electron-release\BMO-v<versão>-x64-setup.exe`. A verificação final em `tools\check_windows_build.py` registra arquitetura, hashes dos executáveis e resultado em `test-results\recovery\windows-build.json`. Instalação, inicialização do backend e áudio exigem teste funcional no Windows.
