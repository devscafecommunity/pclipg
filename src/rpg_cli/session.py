"""Turn scheduler: decides who acts next (narrator, an AI-controlled
character, or the human), builds the right restricted context/prompt/tool
subset for that actor, and drives the tool-call loop against the
deterministic engine until the LLM has nothing left to call and produces
plain narration/dialogue.
"""
from __future__ import annotations

import dataclasses
import json

from rpg_cli.engine.storage import Storage
from rpg_cli.i18n import I18n
from rpg_cli.llm.client import LLMClient
from rpg_cli.llm.roles import narrator_context, narrator_system_prompt, player_context, player_system_prompt
from rpg_cli.llm.tools_schema import tools_for_role
from rpg_cli.tools.handlers import ToolRouter

MAX_TOOL_HOPS = 6  # safety cap so one turn can't tool-call forever


@dataclasses.dataclass
class TurnResult:
    actor_id: str
    narration: str | None
    tool_log: list[dict]


class Session:
    def __init__(self, storage: Storage, i18n: I18n, llm: LLMClient, router: ToolRouter | None = None):
        self.storage = storage
        self.i18n = i18n
        self.llm = llm
        self.router = router or ToolRouter(storage)
        self.turn = 0

    def run_turn(self, controller: str, actor_id: str, user_message: str | None = None) -> TurnResult:
        """controller: 'llm_gm' or 'llm_player'. actor_id: 'narrator' or an entity id."""
        self.turn += 1

        if controller == "llm_gm":
            system = narrator_system_prompt(self.i18n, self.storage)
            context = narrator_context(self.storage)
        else:
            system = player_system_prompt(self.i18n, self.storage, actor_id)
            context = player_context(self.storage, actor_id)

        tools = tools_for_role(self.i18n, controller)
        messages = [
            {"role": "system", "content": system},
            {"role": "system", "content": f"CONTEXT_JSON: {json.dumps(context, default=str)}"},
        ]
        if user_message:
            messages.append({"role": "user", "content": user_message})

        tool_log: list[dict] = []
        narration: str | None = None

        for _ in range(MAX_TOOL_HOPS):
            result = self.llm.chat(messages, tools=tools)
            if not result.tool_calls:
                narration = result.content
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": result.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                        }
                        for tc in result.tool_calls
                    ],
                }
            )
            for tc in result.tool_calls:
                outcome = self.router.dispatch(tc.name, tc.arguments)
                tool_log.append({"tool": tc.name, "args": tc.arguments, "result": outcome})
                messages.append(
                    {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(outcome, default=str)}
                )
        else:
            narration = result.content  # hit MAX_TOOL_HOPS, return whatever text we have

        return TurnResult(actor_id=actor_id, narration=narration, tool_log=tool_log)
