"""Fail the release build when required models contain only Git LFS pointers."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def usable(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    with path.open('rb') as stream:
        return not stream.read(128).startswith(b'version https://git-lfs.github.com/spec/v1')


def main() -> int:
    required = [ROOT / 'build-support/icon.ico',
                ROOT / 'build-support/electron-installer.nsh',
                ROOT / 'build-support/redist/vc_redist.x64.exe',
                ROOT / 'runtime/wakeword.onnx',
                ROOT / 'runtime/wakeword-assets/melspectrogram.onnx',
                ROOT / 'runtime/wakeword-assets/embedding_model.onnx',
                ROOT / 'runtime/piper/piper/piper.exe',
                ROOT / 'runtime/piper/pt_BR-faber-medium.onnx',
                ROOT / 'runtime/piper/pt_BR-faber-medium.onnx.json',
                ROOT / 'runtime/piper/pt-BR-razo-medium.onnx',
                ROOT / 'runtime/piper/pt-BR-razo-medium.onnx.json',
                ROOT / 'runtime/whisper.cpp/systems-go-16k.wav',
                ROOT / 'runtime/whisper.cpp/models/ggml-tiny.bin',
                ROOT / 'runtime/whisper.cpp/Vulkan/whisper-cli.exe',
                ROOT / 'runtime/whisper.cpp/Vulkan/whisper.dll',
                ROOT / 'runtime/whisper.cpp/Vulkan/ggml.dll',
                ROOT / 'runtime/whisper.cpp/Vulkan/ggml-base.dll',
                ROOT / 'runtime/whisper.cpp/Vulkan/ggml-cpu.dll',
                ROOT / 'runtime/whisper.cpp/Vulkan/ggml-vulkan.dll',
                ROOT / 'runtime/whisper.cpp/Win32/Release/whisper-cli.exe',
                ROOT / 'runtime/whisper.cpp/Win32/Release/whisper-cli-cpu.exe',
                ROOT / 'runtime/whisper.cpp/models/ggml-base.bin']
    missing = [str(path.relative_to(ROOT)) for path in required if not usable(path)]
    if missing:
        print('BLOQUEADO: insumos ausentes, vazios ou representados por ponteiros Git LFS:')
        print('\n'.join(missing))
        return 1
    print('Arquivos obrigatorios presentes. Execucao e qualidade de voz ainda exigem Windows.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
