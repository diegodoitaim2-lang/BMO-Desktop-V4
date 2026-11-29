"""Provedor e modelo padrao precisam ser coerentes numa instalacao limpa."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FREE_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

_temp = tempfile.TemporaryDirectory(prefix="bmo-default-provider-")
os.environ["BMO_HOME"] = _temp.name
sys.path.insert(0, str(ROOT / "backend"))
import bmo_backend  # noqa: E402


class DefaultProvider(unittest.TestCase):
    def setUp(self):
        bmo_backend.RUNTIME_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        if bmo_backend.RUNTIME_CONFIG.exists():
            bmo_backend.RUNTIME_CONFIG.unlink()

    def runtime_defaults(self):
        data = json.loads(bmo_backend.RUNTIME_CONFIG.read_text(encoding="utf-8"))
        return data["agents"]["defaults"]

    def save_runtime(self, provider, model):
        bmo_backend.RUNTIME_CONFIG.write_text(json.dumps(
            {"agents": {"defaults": {"provider": provider, "model": model}}}), encoding="utf-8")

    def test_bundled_default_matches_free_openrouter_model(self):
        defaults = json.loads((ROOT / "config" / "nanobot_config.json").read_text(encoding="utf-8"))["agents"]["defaults"]
        self.assertEqual(defaults["model"], FREE_MODEL)
        self.assertEqual(defaults["provider"], "openrouter")

    def test_clean_install_uses_openrouter(self):
        bmo_backend.ensure_runtime_config()
        self.assertEqual(self.runtime_defaults()["provider"], "openrouter")
        self.assertEqual(bmo_backend.current_settings()["nanobot"]["provider"], "openrouter")

    def test_broken_legacy_combination_is_repaired(self):
        self.save_runtime("deepseek", FREE_MODEL)
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            bmo_backend.ensure_runtime_config()
        self.assertEqual(self.runtime_defaults()["provider"], "openrouter")
        self.assertEqual(self.runtime_defaults()["model"], FREE_MODEL)

    def test_valid_user_choice_is_kept(self):
        self.save_runtime("deepseek", "deepseek-chat")
        bmo_backend.ensure_runtime_config()
        self.assertEqual(self.runtime_defaults()["provider"], "deepseek")
        self.assertEqual(self.runtime_defaults()["model"], "deepseek-chat")

    def test_startup_routes_list_native_providers(self):
        providers = bmo_backend.current_settings()["providers"]
        for name in ("openrouter", "ollama", "lm_studio", "openai", "openai_codex"):
            self.assertIn(name, providers)


if __name__ == "__main__":
    unittest.main()
