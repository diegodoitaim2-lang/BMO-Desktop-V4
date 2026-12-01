@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" set "PATH=%CD%\.venv\Scripts;%PATH%"

title [BMO] Build para VM

echo ============================================
echo  BMO — Build Seguro para VM
echo ============================================
echo.

REM ==============================================
REM 1. Verificar pré-requisitos
REM ==============================================
echo [1/6] Verificando pre-requisitos...

where python >nul 2>&1
if errorlevel 1 (
    echo ERRO: Python nao encontrado
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    echo ERRO: Node.js nao encontrado
    exit /b 1
)

python tools\check_windows_assets.py
if errorlevel 1 exit /b 1

set "missing="
for %%T in (tsc vite electron-builder) do (
    if not exist "node_modules\.bin\%%T.cmd" (
        echo PENDENTE: %%T - conferir package-lock.json
        set "missing=1"
    )
)
python -m PyInstaller --version
if errorlevel 1 (
    echo PENDENTE: PyInstaller - conferir requirements-backend.txt
    set "missing=1"
)
if defined missing exit /b 1
python -m pip --disable-pip-version-check install --dry-run --no-index --no-cache-dir --only-binary=:all: -r requirements-backend.txt
if errorlevel 1 exit /b 1
python -m pip check
if errorlevel 1 exit /b 1
REM O motor do Nanobot importa yaml sob demanda; sem ele o .exe abre, mas o motor nao liga.
python -c "import yaml, nanobot.agent.skill_metadata, nanobot.providers.registry"
if errorlevel 1 (
    echo ERRO: PyYAML ou Nanobot ausente no Python do build. Execute: python -m pip install -r requirements-backend.txt
    exit /b 1
)

echo OK
echo.

REM ==============================================
REM 2. Build do frontend React
REM ==============================================
echo [2/6] Compilando frontend React...
call npm run build
if errorlevel 1 (
    echo ERRO: Frontend nao compilou
    exit /b 1
)
echo OK — dist/ pronto
echo.

REM ==============================================
REM 3. Build do backend Python com PyInstaller
REM ==============================================
echo [3/6] Compilando backend Python...

REM Limpar builds anteriores
if exist "backend-dist\bmo_backend" rmdir /s /q "backend-dist\bmo_backend"
if exist "build\pyinstaller" rmdir /s /q "build\pyinstaller"

REM Garantir que os modulos novos sejam incluidos
set BMO_PYI_OPTS=--noconfirm --clean
REM Electron hides the console and requires stdout to receive the API token.
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --onedir --console
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --name bmo_backend
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --distpath backend-dist
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --workpath build\pyinstaller
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --specpath build\pyinstaller
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-data nanobot
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-submodules nanobot
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all sounddevice
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all yaml --collect-all oauth_cli_kit
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all numpy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all psutil
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all openwakeword
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all scipy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all sklearn
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all tiktoken
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all pydantic
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all loguru
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all httpx
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all json_repair
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot.cli.commands
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot_integration
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot_runtime
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.nanobot_runtime
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.migration_backup
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.bmo_features
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.desktop_channels
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.clawhub_adapter
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.paths
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.bmo_texts
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.bmo_tools
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.common
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.audio
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.home_setup
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.history
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.reminders
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.settings
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import chat_websocket
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-submodules websockets
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --paths .
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --paths backend
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import rate_limit
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import sounddevice
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import numpy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import psutil
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import openwakeword
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import scipy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import sklearn
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import tiktoken
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import loguru
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import pydantic_settings
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import httpx
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import json_repair
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import filelock
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import jinja2


echo Executando PyInstaller...
python -m PyInstaller !BMO_PYI_OPTS! backend\bmo_backend.py
if errorlevel 1 (
    echo ERRO: PyInstaller falhou
    exit /b 1
)

REM Verificar se o executavel foi criado
if not exist "backend-dist\bmo_backend\bmo_backend.exe" (
    echo ERRO: bmo_backend.exe nao foi gerado
    exit /b 1
)

echo OK — backend-dist/bmo_backend/bmo_backend.exe
echo.

REM ==============================================
REM 4. Copiar modulos adicionais para o bundle
REM ==============================================
echo [4/6] Copiando modulos adicionais...

if not exist "backend-dist\bmo_backend\nanobot_runtime.py" (
    copy "backend\nanobot_runtime.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: nanobot_runtime.py
)
if not exist "backend-dist\bmo_backend\nanobot_integration.py" (
    copy "backend\nanobot_integration.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: nanobot_integration.py
)
if not exist "backend-dist\bmo_backend\tools.py" (
    copy "backend\tools.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: tools.py
)
if not exist "backend-dist\bmo_backend\rate_limit.py" (
    copy "backend\rate_limit.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: rate_limit.py
)

echo OK
echo.

REM ==============================================
REM 5. Build do instalador Electron
REM ==============================================
echo [5/6] Compilando instalador Electron...
set CSC_IDENTITY_AUTO_DISCOVERY=false

REM Remove only generated setup artifacts so an old installer cannot pass validation.
if exist "electron-release\BMO-v*-x64-setup.exe" del /q "electron-release\BMO-v*-x64-setup.exe"
if exist "electron-release\BMO-v*-x64-setup.exe" (
    echo ERRO: Nao foi possivel remover instalador anterior.
    exit /b 1
)
call node_modules\.bin\electron-builder.cmd --win nsis --x64
if errorlevel 1 (
    echo ERRO: electron-builder falhou
    exit /b 1
)
echo OK
echo.

REM ==============================================
REM 6. Verificar resultado final
REM ==============================================
echo [6/6] Verificando resultado final...

python tools\check_windows_build.py
if errorlevel 1 (
    echo ERRO: Validacao dos artefatos falhou.
    exit /b 1
)
REM Abre o .exe empacotado e exige que as rotas da tela inicial respondam.
python tools\test_packaged_backend.py
if errorlevel 1 (
    echo ERRO: o backend empacotado falhou no teste de inicializacao. Veja test-results\recovery\windows-packaged-backend.log
    exit /b 1
)
echo Build gerado e estrutura verificada. Execucao nativa e audio ainda exigem testes.
echo Consulte test-results\recovery\windows-build.json e CONTINUAR_NO_WINDOWS.md.
endlocal
exit /b 0
