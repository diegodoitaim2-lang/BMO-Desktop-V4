"""Windows-only smoke test of the actual packaged backend, using isolated data."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != 'win32':
        print('NAO EXECUTADO: este teste exige Windows e o backend .exe gerado.')
        return 2
    executable = ROOT / 'electron-release/win-unpacked/resources/bmo_backend/bmo_backend.exe'
    if not executable.is_file():
        print('BLOQUEADO: compile primeiro com build_vm.bat. Backend empacotado ausente.')
        return 2
    output = ROOT / 'test-results/recovery'
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BMO_TEST_BACKEND_EXECUTABLE=str(executable))
    with (output/'windows-packaged-backend.log').open('w', encoding='utf-8') as log:
        try:
            result = subprocess.run([sys.executable, '-u', 'backend/test_process_lifecycle.py', '-v'],
                                    cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=120)
            code = result.returncode
        except (OSError, subprocess.TimeoutExpired) as error:
            log.write(str(error))
            code = 1
    record = {'passed': code == 0, 'exit_code': code, 'platform': sys.platform,
              'executable': str(executable.relative_to(ROOT)),
              'checks': ['process startup', 'stdout token', 'HTTP readiness', 'unauthenticated request denied',
                         'authenticated request accepted', 'startup routes 200 (settings/system/skills/tools)',
                         'native provider list', 'process termination'],
              'audio_verified': False, 'real_provider_verified': False}
    (output/'windows-packaged-backend.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record))
    return 0 if code == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
