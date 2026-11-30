"""Ferramentas proprias do BMO entregues ao cerebro do Nanobot.

O lembrete do BMO e o unico que avisa em voz alta e aparece na tela,
entao a IA precisa usa-lo como ferramenta (em vez de atalhos por
palavra-chave no chat).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable
from zoneinfo import ZoneInfo

from nanobot.agent.tools.base import Tool, tool_parameters
from nanobot.agent.tools.schema import IntegerSchema, StringSchema, tool_parameters_schema

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
MAX_SECONDS = 366 * 24 * 3600


@tool_parameters(tool_parameters_schema(
    action=StringSchema("O que fazer", enum=["create", "list", "delete"]),
    text=StringSchema("Texto do lembrete, curto, como o BMO vai falar. Obrigatorio em create."),
    in_seconds=IntegerSchema(description="Daqui a quantos segundos avisar (use isto OU at).", minimum=1),
    at=StringSchema("Data e hora local do aviso, ISO, ex.: 2026-12-01T15:30:00 (horario de Brasilia)."),
    id=StringSchema("Id do lembrete. Obrigatorio em delete (pegue em list)."),
    required=["action"],
    description="Para avisos pontuais ao usuario do computador. Para tarefas que a IA deve executar depois, use cron.",
))
class BmoReminderTool(Tool):
    """Lembretes do BMO: o BMO fala o lembrete e mostra na tela na hora marcada."""

    _plugin_discoverable = False

    def __init__(self, update_reminder: Callable[[dict[str, Any]], dict[str, Any]],
                 now: Callable[[], float]):
        self._update = update_reminder
        self._now = now

    @property
    def name(self) -> str:
        return "bmo_reminder"

    @property
    def description(self) -> str:
        return ("Cria, lista ou apaga lembretes do BMO. Na hora marcada o BMO fala o lembrete em voz alta "
                "e mostra na tela. Use quando o usuario pedir para ser lembrado ou avisado de algo.")

    def _due_at(self, in_seconds: int | None, at: str | None) -> int:
        if in_seconds and at:
            raise ValueError("Use in_seconds OU at, nao os dois.")
        if in_seconds:
            seconds = int(in_seconds)
        elif at:
            when = datetime.fromisoformat(at.strip())
            if when.tzinfo is None:
                when = when.replace(tzinfo=SAO_PAULO)
            seconds = int(when.timestamp() - self._now())
        else:
            raise ValueError("Informe quando avisar: in_seconds ou at.")
        if seconds < 1:
            raise ValueError("Esse horario ja passou.")
        if seconds > MAX_SECONDS:
            raise ValueError("Lembretes podem ser marcados para no maximo um ano.")
        return int(self._now()) + seconds

    async def execute(self, action: str, text: str | None = None, in_seconds: int | None = None,
                      at: str | None = None, id: str | None = None, **_: Any) -> str:
        try:
            if action == "create":
                text = (text or "").strip()
                if not text:
                    return "Erro: o texto do lembrete esta vazio."
                due_at = self._due_at(in_seconds, at)
                data = self._update({"action": "create", "text": text[:500], "dueAt": due_at})
                item = (data.get("items") or [{}])[-1]
                hora = datetime.fromtimestamp(due_at, SAO_PAULO).strftime("%d/%m %H:%M")
                return f"Lembrete criado (id {item.get('id', '?')}) para {hora}: {text}"
            if action == "list":
                items = [i for i in self._update({"action": "list"}).get("items", []) if not i.get("completed")]
                if not items:
                    return "Nenhum lembrete pendente."
                lines = []
                for item in items:
                    due = item.get("dueAt")
                    hora = datetime.fromtimestamp(int(due), SAO_PAULO).strftime("%d/%m %H:%M") if due else "?"
                    lines.append(f"- id {item.get('id')}: {hora} - {item.get('text')}")
                return "\n".join(lines)
            if action == "delete":
                if not id:
                    return "Erro: informe o id do lembrete (use list)."
                self._update({"action": "delete", "id": id})
                return f"Lembrete {id} apagado."
            return f"Erro: acao desconhecida: {action}"
        except (ValueError, KeyError) as error:
            return f"Erro: {error}"
