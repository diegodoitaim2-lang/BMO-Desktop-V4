"""Lembrete como ferramenta da IA e chat sem atalhos por palavra-chave."""
import asyncio
from datetime import datetime
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
_temp = tempfile.TemporaryDirectory(prefix="bmo-tools-")
os.environ["BMO_HOME"] = _temp.name
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
import bmo_backend  # noqa: E402
from backend.bmo_tools import BmoReminderTool  # noqa: E402

NOW = 1_800_000_000.0


def run(coro):
    return asyncio.run(coro)


class ReminderTool(unittest.TestCase):
    def setUp(self):
        bmo_backend.REMINDERS_FILE.unlink(missing_ok=True)
        self.tool = BmoReminderTool(bmo_backend.update_reminder, lambda: NOW)

    def items(self):
        return bmo_backend.update_reminder({"action": "list"})["items"]

    def test_schema_is_valid_for_the_model(self):
        schema = self.tool.parameters
        self.assertEqual(schema["required"], ["action"])
        self.assertIn("in_seconds", schema["properties"])
        self.assertEqual(self.tool.name, "bmo_reminder")

    def test_create_in_seconds(self):
        reply = run(self.tool.execute(action="create", text="tomar agua", in_seconds=600))
        self.assertIn("Lembrete criado", reply)
        [item] = self.items()
        self.assertEqual(item["text"], "tomar agua")
        self.assertEqual(item["dueAt"], int(NOW) + 600)

    def test_create_at_local_time(self):
        when = datetime.fromtimestamp(NOW + 3600, ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None)
        run(self.tool.execute(action="create", text="reuniao", at=when.isoformat()))
        self.assertEqual(self.items()[0]["dueAt"], int(NOW) + 3600)

    def test_rejects_bad_requests(self):
        self.assertIn("Erro", run(self.tool.execute(action="create", text="", in_seconds=5)))
        self.assertIn("Erro", run(self.tool.execute(action="create", text="x")))
        self.assertIn("Erro", run(self.tool.execute(action="create", text="x", at="2000-01-01T10:00:00")))
        self.assertIn("Erro", run(self.tool.execute(action="create", text="x", in_seconds=5, at="2099-01-01T10:00:00")))
        self.assertIn("Erro", run(self.tool.execute(action="delete")))
        self.assertEqual(self.items(), [])

    def test_list_and_delete(self):
        run(self.tool.execute(action="create", text="a", in_seconds=60))
        item_id = self.items()[0]["id"]
        self.assertIn(item_id, run(self.tool.execute(action="list")))
        run(self.tool.execute(action="delete", id=item_id))
        self.assertEqual(run(self.tool.execute(action="list")), "Nenhum lembrete pendente.")


class ChatHasNoKeywordShortcuts(unittest.TestCase):
    def test_shortcut_functions_are_gone(self):
        for name in ("create_python_game_from_message", "create_file_from_message", "create_subagent_from_message",
                     "remember_profile_from_message", "create_reminder_from_message", "TICTACTOE_TKINTER_CODE"):
            self.assertFalse(hasattr(bmo_backend, name), name)

    def test_trigger_phrases_go_to_the_ai(self):
        phrases = ["crie um jogo da velha em python", "crie um arquivo chamado teste.txt com oi",
                   "crie um subagente para pesquisar IA", "me lembre daqui 5 minutos de beber agua",
                   "meu nome e Joao"]
        sent = []

        class FakeHandler:
            def send_json(self, payload, status=200, headers=None):
                sent.append(payload)

        with patch.object(bmo_backend, "ask_nanobot", side_effect=lambda m, *a, **k: f"IA: {m}") as ai, \
                patch.object(bmo_backend.nanobot_integration, "check_stream_cancelled", return_value=None):
            for phrase in phrases:
                bmo_backend.BmoHandler.handle_chat(FakeHandler(), {"message": phrase, "sessionId": "t"})
        self.assertEqual(ai.call_count, len(phrases))
        self.assertEqual([p["reply"] for p in sent], [f"IA: {p}" for p in phrases])
        self.assertFalse((bmo_backend.DESKTOP_DIR / "jogo_da_velha.py").exists())


class BackDoorsAreClosed(unittest.TestCase):
    CLOSED = ["/api/run-python", "/api/file/read", "/api/file/write", "/api/file/delete", "/api/file/move",
              "/api/shell/exec", "/api/longtask/start", "/api/nanobot/tool", "/api/channel/telegram",
              "/api/cron/run", "/api/memory/vector/upsert"]

    def test_routes_are_not_registered(self):
        for route in self.CLOSED:
            self.assertNotIn(route, bmo_backend.ALL_ROUTES, route)

    def test_legacy_shell_runners_are_gone(self):
        from backend import tools
        for name in ("shell_exec", "cron_tick", "longtask_start", "write_file", "delete_path"):
            self.assertFalse(hasattr(tools, name), name)
        self.assertFalse(hasattr(bmo_backend, "cron_loop"))

    def test_subagent_start_cannot_run_commands(self):
        with patch.object(bmo_backend.nanobot_integration, "is_runtime_ready", return_value=False):
            result = bmo_backend.update_subagents({"action": "start", "command": "calc.exe"})
        self.assertNotIn("task", result)


class ScreenAndBackendAgree(unittest.TestCase):
    def test_every_address_the_screen_calls_exists(self):
        import re
        called = set()
        for file in (ROOT / "src").rglob("*.ts*"):
            called |= set(re.findall(r"['`](/api/[a-zA-Z/_-]+)", file.read_text(encoding="utf-8")))
        missing = sorted(route for route in called if route not in bmo_backend.ALL_ROUTES)
        self.assertEqual(missing, [])


class NanobotParity(unittest.TestCase):
    def test_every_original_skill_and_channel_is_offered(self):
        import nanobot
        base = Path(nanobot.__file__).parent
        skills = {d.name for d in (base / "skills").iterdir() if d.is_dir() and (d / "SKILL.md").exists()}
        listed = {s.get("id") or s.get("name") for s in bmo_backend.list_skills().get("skills", [])}
        self.assertEqual(sorted(skills - listed), [])
        channels = {d.name for d in (base / "channels").iterdir() if d.is_dir() and not d.name.startswith("_") and d.name != "tests"}
        shown = {c["id"] for c in bmo_backend.channels_status().get("channels", [])}
        self.assertEqual(sorted(channels - shown), [])


if __name__ == "__main__":
    unittest.main()
