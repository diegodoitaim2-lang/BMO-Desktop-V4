"""Reproducible checks, isolated processes, real exit codes and per-check logs."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'test-results' / 'recovery'


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm') or 'npm'
    checks = [(name, [sys.executable, '-u', f'backend/{name}.py', '-v']) for name in (
        'test_api_migration', 'test_no_fallback', 'test_bom', 'test_http_regression',
        'test_runtime_regression', 'test_features', 'test_websocket', 'test_process_lifecycle', 'test_default_provider', 'test_voices', 'test_log_redaction', 'test_bmo_tools',
        'test_migration_complete')]
    checks.append(('windows-build-checks', [sys.executable, '-u', 'tools/test_windows_build_checks.py', '-v']))
    checks.extend([('electron-syntax', ['node', '--check', 'electron/main.cjs']),
                   ('electron-login-settings', ['node', '--test', 'electron/login-settings.test.cjs']),
                   ('python-compile', [sys.executable, '-m', 'compileall', '-q', 'backend']),
                   ('frontend-build', [npm, 'run', 'build']),
                   ('frontend-lint', [npm, 'run', 'lint']),
                   ('windows-assets', [sys.executable, 'tools/check_windows_assets.py'])])
    results = []
    with tempfile.TemporaryDirectory(prefix='bmo-checks-') as home:
        env = dict(os.environ, BMO_HOME=home)
        for name, command in checks:
            with (OUTPUT / f'{name}.log').open('w', encoding='utf-8') as log:
                try:
                    result = subprocess.run(command, cwd=ROOT, env=env, stdout=log,
                                            stderr=subprocess.STDOUT, timeout=180)
                    code = result.returncode
                except (OSError, subprocess.TimeoutExpired) as error:
                    log.write(str(error))
                    code = 1
            # An exit code alone must not certify an incomplete unittest run.
            if name in {'test_bom', 'test_http_regression', 'test_runtime_regression',
                        'test_features', 'test_websocket', 'test_process_lifecycle', 'test_default_provider', 'test_voices', 'test_log_redaction', 'test_bmo_tools',
                        'windows-build-checks'}:
                content = (OUTPUT / f'{name}.log').read_text(encoding='utf-8', errors='replace')
                if not re.search(r'Ran [1-9]\d* tests? in [^\n]+\s+OK\s*$', content):
                    code = 1
                    with (OUTPUT / f'{name}.log').open('a', encoding='utf-8') as log:
                        log.write('\nFAIL: unittest completion summary is missing.\n')
            results.append({'check': name, 'exit_code': code, 'passed': code == 0})
            print(f'{name}: {"PASS" if code == 0 else "FAIL"}', flush=True)
    (OUTPUT / 'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    return int(any(not item['passed'] for item in results))


if __name__ == '__main__':
    sys.exit(main())
