"""Inspect an existing Windows build. Does not certify native execution."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]


def pe_machine(path):
    with path.open('rb') as stream:
        if stream.read(2) != b'MZ':
            raise ValueError(f'{path.name}: cabecalho MZ ausente')
        stream.seek(0x3c)
        offset = struct.unpack('<I', stream.read(4))[0]
        if offset > path.stat().st_size - 6:
            raise ValueError(f'{path.name}: cabecalho PE invalido')
        stream.seek(offset)
        if stream.read(4) != b'PE\0\0':
            raise ValueError(f'{path.name}: assinatura PE ausente')
        return struct.unpack('<H', stream.read(2))[0]


VOICE_FIXES = (
    'wakeword-assets/melspectrogram.onnx',
    'wakeword-assets/embedding_model.onnx',
    'whisper.cpp/systems-go-16k.wav',
    'whisper.cpp/models/ggml-tiny.bin',
    'whisper.cpp/Vulkan/whisper-cli.exe',
    'whisper.cpp/Vulkan/whisper.dll',
    'whisper.cpp/Vulkan/ggml.dll',
    'whisper.cpp/Vulkan/ggml-base.dll',
    'whisper.cpp/Vulkan/ggml-cpu.dll',
    'whisper.cpp/Vulkan/ggml-vulkan.dll',
    'whisper.cpp/Win32/Release/whisper-cli-cpu.exe',
)


def inspect(root):
    version = json.loads((root / 'package.json').read_text(encoding='utf-8'))['version']
    installer = root / 'electron-release' / f'BMO-v{version}-x64-setup.exe'
    app = root / 'electron-release/win-unpacked'
    required = {
        installer: {0x14c, 0x8664},  # NSIS may have a 32-bit bootstrap for x64 payloads.
        app / 'BMO.exe': {0x8664},
        app / 'resources/bmo_backend/bmo_backend.exe': {0x8664},
    }
    rows = []
    for path, allowed in required.items():
        if not path.is_file() or path.stat().st_size < 1024:
            raise ValueError(f'Arquivo de build ausente ou incompleto: {path.relative_to(root)}')
        machine = pe_machine(path)
        if machine not in allowed:
            raise ValueError(f'Arquitetura incorreta: {path.relative_to(root)}: {machine:#x}')
        rows.append({'path': str(path.relative_to(root)), 'bytes': path.stat().st_size,
                     'machine': hex(machine), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    resources = app / 'resources'
    for relative in ('app.asar', 'wakeword.onnx', 'piper/pt_BR-faber-medium.onnx',
                     'piper/pt_BR-faber-medium.onnx.json', 'piper/piper/piper.exe',
                     'whisper.cpp/Win32/Release/whisper-cli.exe', 'whisper.cpp/models/ggml-base.bin',
                     'vc_redist.x64.exe', 'SOUL.md', *VOICE_FIXES):
        path = resources / relative
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f'Recurso empacotado ausente: {relative}')
    for relative in ('wakeword.onnx', 'piper/pt_BR-faber-medium.onnx',
                     'piper/pt_BR-faber-medium.onnx.json', 'whisper.cpp/models/ggml-base.bin', *VOICE_FIXES):
        source = root / 'runtime' / relative
        if hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256((resources / relative).read_bytes()).digest():
            raise ValueError(f'Recurso diferente da fonte: {relative}')
    return {'passed': True, 'native_execution_verified': False, 'executables': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    output = args.root / 'test-results/recovery/windows-build.json'
    try:
        result = inspect(args.root)
    except (OSError, ValueError, KeyError, struct.error) as error:
        result = {'passed': False, 'native_execution_verified': False, 'error': str(error)}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
