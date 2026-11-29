"""Pinned ClawHub CLI; fixed arguments, no shell interpolation or provider secrets."""
import os
from pathlib import Path
import re
import shutil
import subprocess

VERSION = '0.25.1'


def command():
    node = shutil.which('node')
    npx = shutil.which('npx.cmd' if os.name == 'nt' else 'npx')
    if not node or not npx:
        raise ValueError('ClawHub precisa de Node.js e npm instalados.')
    script = Path(npx).resolve()
    if script.suffix.lower() == '.cmd':
        script = script.parent / 'node_modules/npm/bin/npx-cli.js'
    if not script.is_file():
        raise ValueError('Nao foi possivel localizar o iniciador do npm.')
    return [node, str(script), '--yes', 'clawhub@' + VERSION]


def run(action, value, workspace):
    if action == 'search':
        value = str(value).strip()
        if not 2 <= len(value) <= 100 or value.startswith('-'):
            raise ValueError('Busca deve conter de 2 a 100 caracteres.')
        args = ['search', value, '--limit', '8']
    elif action == 'install':
        if not re.fullmatch(r'(?:@[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}/)?[a-z0-9]+(?:-[a-z0-9]+)*', str(value)) or len(value) > 140:
            raise ValueError('Identificador ClawHub invalido.')
        args = ['install', value]
    else:
        raise ValueError('Acao ClawHub desconhecida.')
    allowed = {'PATH', 'HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'SystemRoot', 'SYSTEMROOT',
               'TEMP', 'TMP', 'TMPDIR', 'COMSPEC', 'PATHEXT', 'HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY',
               'http_proxy', 'https_proxy', 'no_proxy', 'NODE_EXTRA_CA_CERTS', 'NODE_USE_ENV_PROXY',
               'SSL_CERT_FILE', 'SSL_CERT_DIR', 'NPM_CONFIG_CAFILE', 'npm_config_cafile'}
    env = {k: v for k, v in os.environ.items() if k in allowed}
    env['DISABLE_TELEMETRY'] = '1'
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
    result = subprocess.run(command() + args + ['--workdir', str(workspace), '--no-input'],
                            cwd=workspace, env=env, text=True, encoding='utf-8', errors='replace',
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120,
                            creationflags=flags)
    if result.returncode:
        raise RuntimeError('ClawHub nao concluiu: ' + result.stdout[-2000:])
    return result.stdout[-12000:]
