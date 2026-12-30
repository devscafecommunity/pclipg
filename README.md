# Procedural CLI RPG (pclipg)

A genre-agnostic toolkit for playing procedural, infinite RPG campaigns in a
terminal with a local LLM (Ollama, llama.cpp server, LM Studio, vLLM — any
OpenAI-compatible `/chat/completions` endpoint with `tools=[...]`).

The core idea: **the LLM never computes a result**. It narrates and
role-plays through tool calls; a deterministic engine (dice, HP, maps, save
files) is the single source of truth. This avoids the two classic failure
modes of LLM-run RPGs: hallucinated math and the model silently rewriting
canon in free text.

## Why genre-agnostic

Nothing game-specific is hardcoded. A campaign defines its own rules via
`init_ruleset` in a "Session Zero":

- **stats** — free list of attribute ids (`vigor`, `wits`, `nerve`, ...)
- **tracks** — generic gauges with `min`/`max`/`on_zero` (HP, sanity, oxygen,
  reputation — whatever the genre needs)
- **resolution_mode** — pick the dice math: `d20_target`, `2d6_tiers`
  (PbtA-style), `d100_under` (CoC/investigation), or `dice_pool`
- **clocks** — Blades-in-the-Dark-style progress/threat trackers

The same engine runs high fantasy, cosmic horror, noir investigation,
sci-fi, post-apoc, or slice-of-life without a single code change.

## Language-agnostic by design

Every string shown to the LLM (system prompts, tool descriptions) or to the
human (CLI messages) is pulled from `locales/<language>.yaml` through
`rpg_cli.i18n.I18n`, never hardcoded in Python. `config.yaml`'s `language`
field (default `en`) controls all of it — set it to `pt`, or add a new
`locales/<code>.yaml`, to run a campaign without ever "poisoning" the model
into replying in English when the table plays in another language. Falls
back to English for a missing locale file or an individual missing key.

## Architecture

```
[CLI]  <-->  [Session / turn scheduler]  <-->  [LLM client (OpenAI-compatible)]
                       |
                       v  (validated tool calls only)
             [ToolRouter -> Storage (SQLite)]
              engine/dice.py    — resolution engines + RNG
              engine/storage.py — campaign state, event log, snapshots
              engine/mapgen.py  — location graph + ASCII render
```

### The 8 agnostic tools

| Tool | Does |
|---|---|
| `init_ruleset` | Defines stats/tracks/resolution_mode/language for the campaign (Session Zero) |
| `upsert_entity` | Creates/updates a PC, NPC, faction, or object |
| `modify_track` | Changes a gauge (HP, sanity, fuel...), clamped to bounds, reports `on_zero` triggers |
| `roll_check` | Runs a deterministic check in the campaign's `resolution_mode` |
| `tick_clock` | Creates/advances a progress or threat clock |
| `upsert_location` | Creates/updates a map node (room, sector, district...) |
| `move_entity` | Moves an entity, returns the visible scene |
| `log_fact` | Records a canonical fact, `global` or private to one `entity:<id>` (prevents meta-gaming) |

Every handler returns `{"ok": true, ...}` or `{"ok": false, "error": "...",
"valid_ids": [...]}` so a small 7B-14B local model gets a short, correctable
error instead of a crash, per the "post-validation on the host" rule.

### Turn scheduler & anti-meta-gaming

Each turn has a `controller` (`human`, `llm_gm`, `llm_player`) and only gets
the tools/context appropriate to that role:

- **Narrator (`llm_gm`)** — full state: all facts (public + private), all
  clocks, recent events, and all 8 tools.
- **AI player (`llm_player`)** — only its own sheet, the scene it occupies,
  and facts scoped to `global` or `entity:<its own id>`. Only
  `roll_check`, `move_entity`, `log_fact` are exposed — it cannot touch the
  ruleset or other entities' state directly.
- **Human** — free text, translated into tool calls by whichever LLM role is
  active that turn.

## Quick start

```bash
uv venv && uv pip install -e ".[dev]"
cp config.example.yaml config.yaml   # set language + your local LLM endpoint
pclipg --config config.yaml init my_campaign --genre "noir investigation" --resolution-mode d100_under
pclipg --config config.yaml map my_campaign
```

## Tests

```bash
pytest
```

## Status

Early skeleton: engine (dice, storage, maps), the 8 tool handlers, i18n, and
a manual CLI are implemented and tested. The interactive `turn`/`play` loop
against a running local LLM is wired but exploratory — try it against
Ollama/llama.cpp and expect to iterate on prompts per model size.
