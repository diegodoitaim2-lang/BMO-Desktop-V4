"""Vozes: pasta do usuario, escolha da voz certa e bloqueio de caminhos."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
_temp = tempfile.TemporaryDirectory(prefix="bmo-voices-")
os.environ["BMO_HOME"] = _temp.name
sys.path.insert(0, str(ROOT / "backend"))
import bmo_backend  # noqa: E402
from backend import audio  # noqa: E402

BIG = b"\0" * (1024 * 1024 + 1)


def make_voice(folder: Path, name: str, language: str = "pt-br", with_config: bool = True) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.onnx").write_bytes(BIG)
    if with_config:
        (folder / f"{name}.onnx.json").write_text(json.dumps({"language": {"code": language}}), encoding="utf-8")


class Voices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bmo_backend.ensure_bmo_home_layout()
        cls.bundled = Path(tempfile.mkdtemp(prefix="bmo-bundled-"))
        make_voice(cls.bundled, "pt_BR-faber-medium")
        make_voice(cls.bundled, "pt-BR-razo-medium")
        audio.PIPER_ROOT = cls.bundled
        audio.PIPER_MODEL = cls.bundled / "pt_BR-faber-medium.onnx"
        make_voice(bmo_backend.USER_VOICES_DIR, "en_US-amy-medium", language="en_US")
        make_voice(bmo_backend.USER_VOICES_DIR, "sem-config", with_config=False)

    def by_file(self):
        return {voice["file"]: voice for voice in bmo_backend.list_voice_models()}

    def test_user_folder_is_in_app_data_with_readme(self):
        folder = bmo_backend.USER_VOICES_DIR
        self.assertTrue(folder.is_dir())
        self.assertTrue(str(folder).startswith(_temp.name))
        self.assertTrue((folder / "LEIA-ME.txt").is_file())

    def test_bundled_and_user_voices_are_listed(self):
        voices = self.by_file()
        self.assertEqual(voices["pt_BR-faber-medium.onnx"]["label"], "Faber (pt-BR)")
        self.assertEqual(voices["pt-BR-razo-medium.onnx"]["label"], "Razo (pt-BR)")
        self.assertTrue(voices["en_US-amy-medium.onnx"]["user"])
        self.assertEqual(voices["en_US-amy-medium.onnx"]["language"], "en")

    def test_voice_without_config_is_flagged_not_used(self):
        voice = self.by_file()["sem-config.onnx"]
        self.assertFalse(voice["ready"])
        self.assertIn(".onnx.json", voice["problem"])
        self.assertEqual(bmo_backend.resolve_voice_model("sem-config.onnx"), audio.PIPER_MODEL)

    def test_user_voice_is_really_used(self):
        chosen = bmo_backend.resolve_voice_model("en_US-amy-medium.onnx")
        self.assertEqual(chosen, bmo_backend.USER_VOICES_DIR / "en_US-amy-medium.onnx")
        self.assertEqual(bmo_backend.resolve_voice_model("pt-BR-razo-medium.onnx").name, "pt-BR-razo-medium.onnx")

    def test_paths_are_rejected(self):
        for bad in ("../../segredo.onnx", "C:\\Windows\\x.onnx", "/etc/passwd"):
            self.assertEqual(bmo_backend.resolve_voice_model(bad), audio.PIPER_MODEL)

    def test_settings_point_voices_to_user_folder(self):
        paths = bmo_backend.current_settings()["paths"]
        self.assertEqual(paths["voices"], str(bmo_backend.USER_VOICES_DIR))


if __name__ == "__main__":
    unittest.main()
