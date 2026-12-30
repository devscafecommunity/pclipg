<p align="center">
  <img src="assets/banner.png" alt="pclipg — Procedural CLI RPG">
</p>

<h1 align="center">pclipg</h1>

<p align="center"><b>Your world, your rules. A deterministic RPG engine with an imaginative narrator.</b></p>

<p align="center">
  <a href="https://github.com/devscafecommunity/pclipg/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/devscafecommunity/pclipg/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square"></a>
  <a href="pyproject.toml"><img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue.svg?style=flat-square"></a>
  <a href="https://textual.textualize.io/"><img alt="Textual" src="https://img.shields.io/badge/built%20with-Textual-7c3aed?style=flat-square"></a>
  <a href="#status-and-direction"><img alt="status" src="https://img.shields.io/badge/status-early%20alpha-orange?style=flat-square"></a>
</p>

<p align="center"><a href="README.pt-BR.md">Português do Brasil</a> · <a href="#quick-start">Quick start</a> · <a href="#terminal-interface">Interface</a> · <a href="#architecture">Architecture</a> · <a href="#development">Development</a></p>

> [!TIP]
> **See it in 30 seconds — no LLM needed:** `uv venv && uv pip install -e ".[dev]" && source .venv/bin/activate && pclipg tui --demo`

## Why pclipg?

A language model can bring a world to life, but it should not be trusted to do the dice math or quietly rewrite established facts. **pclipg keeps the engine as the source of truth:** the LLM narrates and requests tool calls; the host validates them and resolves game mechanics.

```text
Player ↔ Terminal interface ↔ Session / turn scheduler ↔ LLM narrator
                                      │                  (tool calls)
                                      ▼
                            Tool router → Game engine → SQLite
                            dice · tracks · maps · facts
```

- **Play your genre:** define attributes, tracks, clocks and resolution rules for fantasy, horror, sci-fi, or anything in between.
- **A lively terminal:** an animated Textual interface, with an LLM-free scripted demo.
- **Eight game tools:** keep dice, entities, locations and campaign facts grounded in state.
- **Separate knowledge:** role-specific context and tools help prevent AI players from acting on private information.
- **Your language, your model:** English and Brazilian Portuguese locales; OpenAI-compatible endpoints. The concise tool errors are designed with smaller 7B–14B local models in mind, not a guarantee of model performance.

## Screenshots

| Menu | Play |
|---|---|
| <img src="docs/screenshots/menu.svg" alt="Animated main menu" width="480"> | <img src="docs/screenshots/play.svg" alt="Story and game panels" width="480"> |
| Animated welcome | Story, dice and campaign state |

| Map | New campaign | Settings |
|---|---|---|
| <img src="docs/screenshots/map.svg" alt="Location map" width="320"> | <img src="docs/screenshots/new.svg" alt="New campaign form" width="320"> | <img src="docs/screenshots/settings.svg" alt="Settings screen" width="320"> |
| Explore locations | Session Zero | Configure your endpoint |

## Quick start

Requires Python 3.10+ and [uv](https://docs.astral.sh/uv/). From a clone of this repository:

```bash
uv venv && uv pip install -e ".[dev]"
source .venv/bin/activate
cp config.example.yaml config.yaml
pclipg tui --demo
```

Try the scripted demo without an LLM. It uses temporary files and does not modify your saved campaigns. For a real campaign, configure an endpoint and model in `config.yaml` or in Settings, then run `pclipg`. You can use Ollama, llama.cpp server, LM Studio, vLLM, or another endpoint supporting OpenAI-compatible `/chat/completions` and `tools=[...]`.

Alternatively, create a standard virtual environment and install with pip:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Terminal interface

Run `pclipg` in a terminal or explicitly use `pclipg tui`. With no subcommand outside a terminal, `pclipg` prints help instead. The menu offers Continue, New Campaign, Quick Demo, Settings, Help, About and Quit. Its violet-to-cyan banner glows and its subtitle is typed on screen.

| Menu key | Action | Menu key | Action |
|---|---|---|---|
| `n` | New campaign | `c` | Continue a saved campaign |
| `d` | Scripted demo | `s` | Settings |
| `l` | Cycle languages live | `h` | Help |
| `a` | About | `q` | Quit |

**Session Zero** collects a name, genre, tone, resolution mode and language. You can opt into default attributes (`vigor`, `wits`, `nerve`) and tracks (`hp`, `resolve`). Continue lists saved campaigns.

**Play** shows a typewriter-style story log, an animated thinking indicator, scene, party, clocks and recent events. Dice animation ends on the actual engine result; track bars animate and change color. The map displays the location graph as a tree, marks the current location with ★ and shows details on selection. Network and LLM errors are displayed in the interface.

| In play | Action |
|---|---|
| `Esc` | Skip narration typing; otherwise return to the menu when not busy |
| `Ctrl+S` | Save a snapshot |
| `F2` / `F1` | Map / help |
| `Ctrl+Q` | Quit |
| `/help`, `/map`, `/who` | Help, map, entities |
| `/save`, `/menu`, `/quit` | Snapshot, return to menu, quit |

Settings edits the endpoint, model, API key, timeout and language. **Test connection** queries `/models`; **Save** writes the selected config file (default `config.yaml`), preserving other keys and attempting to set permissions to `600`.

### Manual commands

The manual CLI remains available. `--config` is a global option, before the subcommand:

```bash
pclipg --config config.yaml init my_campaign --genre "noir investigation" --resolution-mode d100_under
pclipg --config config.yaml map my_campaign
pclipg --config config.yaml who my_campaign
pclipg --config config.yaml turn my_campaign --actor narrator --controller llm_gm --message "Set the scene"
pclipg --config config.yaml save my_campaign
```

`init`, `map`, `who` and `save` do not require an LLM; `turn` runs one LLM-driven turn. Use `pclipg --help` and `pclipg <command> --help` for options.

## Configuration

Copy `config.example.yaml` to `config.yaml` and adjust it for your server. For example:

```yaml
language: en
llm:
  base_url: "http://localhost:11434/v1"
  api_key: "ollama"  # placeholder for many local servers
  model: "llama3.1:8b"
  tool_call_temperature: 0.2
  narration_temperature: 0.8
  timeout_s: 120
storage:
  saves_dir: "saves"
autopilot:
  max_turns: 20
```

To disable animations and show their final state immediately, set `TEXTUAL_ANIMATIONS=none` or `PCLIPG_NO_ANIM=1` when launching the interface. Keep API keys private.

## Architecture

The session scheduler connects the interface and LLM client to a `ToolRouter`. The engine handles dice and RNG (`engine/dice.py`), campaign state, event log and snapshots in SQLite (`engine/storage.py`), and location graphs and ASCII maps (`engine/mapgen.py`).

### Eight genre-agnostic tools

| Tool | Responsibility |
|---|---|
| `init_ruleset` | Define campaign attributes, tracks, resolution mode and language |
| `upsert_entity` | Create or update a PC, NPC, faction or object |
| `modify_track` | Change a bounded track and report `on_zero` triggers |
| `roll_check` | Resolve a check using the campaign's dice system |
| `tick_clock` | Create or advance a progress or threat clock |
| `upsert_location` | Create or update a location node |
| `move_entity` | Move an entity and return the visible scene |
| `log_fact` | Record a global or entity-private canonical fact |

Session Zero can define free-form stats, bounded tracks with `on_zero` behavior, and clocks. Resolution modes are `d20_target`, `2d6_tiers`, `d100_under` and `dice_pool`. Tool handlers return structured success or error responses so the model can correct invalid calls.

### Turns and knowledge boundaries

- **Narrator (`llm_gm`):** full state, including private facts, clocks and recent events; all eight tools.
- **AI player (`llm_player`):** its own sheet, current scene, global facts and its own private facts. Its tools are limited to `roll_check`, `move_entity` and `log_fact`.
- **Human:** free text is handled by the active LLM role.

These boundaries are intended to reduce meta-gaming; they do not guarantee a model will always behave as intended.

### Languages

`locales/en.yaml` and `locales/pt.yaml` provide prompts, tool descriptions and interface messages, including the `tui.*` keys. `language` selects the locale; missing files or keys fall back to English. The scripted demo also contains fixed English story content.

## Development

```text
src/rpg_cli/engine/  dice, storage and maps
src/rpg_cli/llm/     client, roles and tool schemas
src/rpg_cli/tools/   tool handlers
src/rpg_cli/tui/     Textual screens, widgets and services
locales/             translations
tests/               engine, CLI and interface tests
```

Install the development dependencies as shown above, then run:

```bash
pytest
```

The suite includes Textual pilot tests. Runtime dependencies are PyYAML, HTTPX, Click, Rich and Textual (`>=8.0,<9.0`); development dependencies include pytest and pytest-cov. CI runs through GitHub Actions.

To add a language, create `locales/<code>.yaml` based on an existing locale, translate prompts, tool descriptions, CLI messages and the `tui` section, and select the code in configuration. Contributions are welcome: open an issue or pull request, explain the change and include relevant tests.

## Status and direction

**Early skeleton:** the engine (dice, storage and maps), eight tool handlers, i18n and manual CLI are implemented and tested. The Textual interface and its scripted demo are also implemented, with interface tests. The end-to-end game loop against a real local LLM remains **exploratory**; expect to iterate on prompts and behavior for different model sizes and servers.

Possible future work includes refining prompts, improving the game loop and broadening model interoperability; these are ideas, not promised features.

## License and credits

MIT. Built by **Dev's Café Community**, with [Textual](https://textual.textualize.io/) and [Rich](https://rich.readthedocs.io/).
