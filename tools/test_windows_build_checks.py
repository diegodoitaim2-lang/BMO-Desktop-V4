"""Reject missing installers, wrong architecture and altered packaged models."""
import json
from pathlib import Path
import struct
import tempfile
import unittest

from check_windows_build import VOICE_FIXES, inspect


def executable(path, machine):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = bytearray(2048)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3c, 128)
    data[128:132] = b'PE\0\0'
    struct.pack_into('<H', data, 132, machine)
    path.write_bytes(data)


class BuildChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root/'package.json').write_text(json.dumps({'version': '1.0.0'}))
        self.installer = self.root/'electron-release/BMO-v1.0.0-x64-setup.exe'
        self.app = self.root/'electron-release/win-unpacked'
        executable(self.installer, 0x14c)
        executable(self.app/'BMO.exe', 0x8664)
        executable(self.app/'resources/bmo_backend/bmo_backend.exe', 0x8664)
        resources = self.app/'resources'
        for relative in ('app.asar', 'wakeword.onnx', 'piper/pt_BR-faber-medium.onnx',
                         'piper/pt_BR-faber-medium.onnx.json', 'piper/piper/piper.exe',
                         'whisper.cpp/Win32/Release/whisper-cli.exe', 'whisper.cpp/models/ggml-base.bin',
                         'vc_redist.x64.exe', 'SOUL.md', *VOICE_FIXES):
            p=resources/relative;p.parent.mkdir(parents=True, exist_ok=True);p.write_bytes(b'fixture')
            if relative in ('wakeword.onnx','piper/pt_BR-faber-medium.onnx','piper/pt_BR-faber-medium.onnx.json','whisper.cpp/models/ggml-base.bin', *VOICE_FIXES):
                p=self.root/'runtime'/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture')

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_layout_does_not_claim_execution(self):
        self.assertFalse(inspect(self.root)['native_execution_verified'])

    def test_unpacked_executable_is_not_an_installer(self):
        self.installer.unlink()
        with self.assertRaisesRegex(ValueError, 'setup.exe'):
            inspect(self.root)

    def test_backend_must_be_x64(self):
        executable(self.app/'resources/bmo_backend/bmo_backend.exe',0x14c)
        with self.assertRaisesRegex(ValueError, 'Arquitetura'):
            inspect(self.root)

    def test_model_mismatch_fails(self):
        (self.app/'resources/wakeword.onnx').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'diferente'):
            inspect(self.root)

    def test_missing_resource_fails(self):
        (self.app/'resources/app.asar').unlink()
        with self.assertRaisesRegex(ValueError,'Recurso empacotado ausente'):
            inspect(self.root)


if __name__ == '__main__':
    unittest.main()
