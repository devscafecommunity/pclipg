<p align="center">
  <img src="assets/banner.png" alt="pclipg — Procedural CLI RPG">
</p>

<h1 align="center">pclipg</h1>

<p align="center"><b>Seu mundo, suas regras. Um motor de RPG determinístico com um narrador imaginativo.</b></p>

<p align="center">
  <a href="https://github.com/devscafecommunity/pclipg/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/devscafecommunity/pclipg/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg?style=flat-square"></a>
  <a href="pyproject.toml"><img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue.svg?style=flat-square"></a>
  <a href="https://textual.textualize.io/"><img alt="Textual" src="https://img.shields.io/badge/feito%20com-Textual-7c3aed?style=flat-square"></a>
  <a href="#estado-e-próximos-passos"><img alt="status" src="https://img.shields.io/badge/status-alpha%20inicial-orange?style=flat-square"></a>
</p>

<p align="center"><a href="README.md">English</a> · <a href="#início-rápido">Início rápido</a> · <a href="#interface-de-terminal">Interface</a> · <a href="#arquitetura">Arquitetura</a> · <a href="#desenvolvimento">Desenvolvimento</a></p>

> [!TIP]
> **Veja funcionando em 30 segundos — sem LLM:** `uv venv && uv pip install -e ".[dev]" && source .venv/bin/activate && pclipg tui --demo`

## Por que pclipg?

Um modelo de linguagem pode dar vida a um mundo, mas não deve ser responsável pela matemática dos dados nem reescrever fatos estabelecidos silenciosamente. **No pclipg, o motor é a fonte da verdade:** o LLM narra e solicita chamadas de ferramentas; o aplicativo as valida e resolve as mecânicas do jogo.

```text
Jogador ↔ Interface de terminal ↔ Sessão / agendador de turnos ↔ LLM narrador
                                               │                 (ferramentas)
                                               ▼
                                 Roteador → Motor de jogo → SQLite
                                 dados · medidores · mapas · fatos
```

- **Jogue no gênero que quiser:** defina atributos, medidores, relógios e regras para fantasia, terror, ficção científica ou o que imaginar.
- **Um terminal cheio de vida:** interface animada com Textual e uma demonstração roteirizada sem LLM.
- **Oito ferramentas de jogo:** dados, entidades, locais e fatos vinculados ao estado da campanha.
- **Conhecimento separado:** contexto e ferramentas específicos por papel ajudam a evitar que jogadores de IA ajam com informações privadas.
- **Seu idioma, seu modelo:** traduções em inglês e português brasileiro; endpoints compatíveis com OpenAI. Os erros concisos das ferramentas foram pensados para modelos locais menores, de 7B–14B, sem garantia de desempenho.

## Capturas de tela

| Menu | Jogo |
|---|---|
| <img src="docs/screenshots/menu.svg" alt="Menu principal animado" width="480"> | <img src="docs/screenshots/play.svg" alt="História e painéis de jogo" width="480"> |
| Boas-vindas animadas | História, dados e estado da campanha |

| Mapa | Nova campanha | Configurações |
|---|---|---|
| <img src="docs/screenshots/map.svg" alt="Mapa de locais" width="320"> | <img src="docs/screenshots/new.svg" alt="Formulário de nova campanha" width="320"> | <img src="docs/screenshots/settings.svg" alt="Tela de configurações" width="320"> |
| Explore os locais | Sessão Zero | Configure seu endpoint |

## Início rápido

É necessário ter Python 3.10+ e [uv](https://docs.astral.sh/uv/). A partir de um clone do repositório:

```bash
uv venv && uv pip install -e ".[dev]"
source .venv/bin/activate
cp config.example.yaml config.yaml
pclipg tui --demo
```

Experimente a demonstração roteirizada sem um LLM. Ela usa arquivos temporários e não altera suas campanhas salvas. Para uma campanha real, configure o endpoint e o modelo em `config.yaml` ou nas Configurações e execute `pclipg`. Você pode usar Ollama, llama.cpp server, LM Studio, vLLM ou outro endpoint compatível com OpenAI que ofereça `/chat/completions` e `tools=[...]`.

Como alternativa, crie um ambiente virtual padrão e instale com pip:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Interface de terminal

Execute `pclipg` em um terminal ou use explicitamente `pclipg tui`. Sem subcomando e fora de um terminal, `pclipg` exibe a ajuda. O menu oferece Continuar, Nova campanha, Demonstração rápida, Configurações, Ajuda, Sobre e Sair. O banner brilha em um gradiente violeta-ciano e o subtítulo aparece como se fosse digitado.

| Tecla no menu | Ação | Tecla no menu | Ação |
|---|---|---|---|
| `n` | Nova campanha | `c` | Continuar campanha salva |
| `d` | Demonstração roteirizada | `s` | Configurações |
| `l` | Alternar idiomas ao vivo | `h` | Ajuda |
| `a` | Sobre | `q` | Sair |

A **Sessão Zero** reúne nome, gênero, tom, sistema de resolução e idioma. É possível optar por atributos padrão (`vigor`, `wits`, `nerve`) e medidores (`hp`, `resolve`). Continuar lista as campanhas salvas.

A tela de **jogo** apresenta história com efeito de máquina de escrever, indicador animado de pensamento, cena, grupo, relógios e eventos recentes. A animação dos dados termina no resultado real do motor; as barras dos medidores se movem e mudam de cor. O mapa mostra o grafo de locais como árvore, marca o local atual com ★ e exibe detalhes ao selecionar. Erros de rede e do LLM aparecem na própria interface.

| Durante o jogo | Ação |
|---|---|
| `Esc` | Pular a digitação da narração; caso contrário, voltar ao menu quando não estiver ocupado |
| `Ctrl+S` | Salvar um snapshot |
| `F2` / `F1` | Mapa / ajuda |
| `Ctrl+Q` | Sair |
| `/help`, `/map`, `/who` | Ajuda, mapa, entidades |
| `/save`, `/menu`, `/quit` | Snapshot, voltar ao menu, sair |

Em Configurações, edite endpoint, modelo, chave de API, timeout e idioma. **Testar conexão** consulta `/models`; **Salvar** grava no arquivo de configuração escolhido (por padrão, `config.yaml`), preserva as outras chaves e tenta definir a permissão `600`.

### Comandos manuais

A CLI manual continua disponível. `--config` é uma opção global e vem antes do subcomando:

```bash
pclipg --config config.yaml init my_campaign --genre "noir investigation" --resolution-mode d100_under
pclipg --config config.yaml map my_campaign
pclipg --config config.yaml who my_campaign
pclipg --config config.yaml turn my_campaign --actor narrator --controller llm_gm --message "Set the scene"
pclipg --config config.yaml save my_campaign
```

`init`, `map`, `who` e `save` não precisam de LLM; `turn` executa um turno com LLM. Consulte `pclipg --help` e `pclipg <comando> --help` para ver as opções.

## Configuração

Copie `config.example.yaml` para `config.yaml` e ajuste para seu servidor. Por exemplo:

```yaml
language: en
llm:
  base_url: "http://localhost:11434/v1"
  api_key: "ollama"  # valor de exemplo para muitos servidores locais
  model: "llama3.1:8b"
  tool_call_temperature: 0.2
  narration_temperature: 0.8
  timeout_s: 120
storage:
  saves_dir: "saves"
autopilot:
  max_turns: 20
```

Para desativar animações e mostrar imediatamente o estado final, defina `TEXTUAL_ANIMATIONS=none` ou `PCLIPG_NO_ANIM=1` ao iniciar a interface. Mantenha as chaves de API em privado.

## Arquitetura

O agendador de turnos conecta a interface e o cliente LLM a um `ToolRouter`. O motor cuida de dados e geração aleatória (`engine/dice.py`), estado da campanha, registro de eventos e snapshots em SQLite (`engine/storage.py`), além do grafo de locais e mapas ASCII (`engine/mapgen.py`).

### Oito ferramentas independentes de gênero

| Ferramenta | Responsabilidade |
|---|---|
| `init_ruleset` | Definir atributos, medidores, sistema de resolução e idioma da campanha |
| `upsert_entity` | Criar ou atualizar personagem, NPC, facção ou objeto |
| `modify_track` | Alterar um medidor dentro dos limites e informar gatilhos `on_zero` |
| `roll_check` | Resolver um teste com o sistema de dados da campanha |
| `tick_clock` | Criar ou avançar um relógio de progresso ou ameaça |
| `upsert_location` | Criar ou atualizar um nó de local |
| `move_entity` | Mover uma entidade e retornar a cena visível |
| `log_fact` | Registrar um fato canônico global ou privado de uma entidade |

A Sessão Zero pode definir atributos livres, medidores com limites e comportamento `on_zero`, e relógios. Os sistemas de resolução são `d20_target`, `2d6_tiers`, `d100_under` e `dice_pool`. As ferramentas retornam respostas estruturadas de sucesso ou erro para que o modelo possa corrigir chamadas inválidas.

### Turnos e limites de conhecimento

- **Narrador (`llm_gm`):** estado completo, incluindo fatos privados, relógios e eventos recentes; acesso às oito ferramentas.
- **Jogador de IA (`llm_player`):** sua própria ficha, cena atual, fatos globais e seus próprios fatos privados. Suas ferramentas se limitam a `roll_check`, `move_entity` e `log_fact`.
- **Pessoa jogadora:** texto livre é tratado pelo papel de LLM ativo.

Essas separações buscam reduzir o meta-gaming; elas não garantem que o modelo sempre se comporte como esperado.

### Idiomas

`locales/en.yaml` e `locales/pt.yaml` fornecem prompts, descrições de ferramentas e mensagens da interface, incluindo as chaves `tui.*`. `language` seleciona o idioma; arquivos ou chaves ausentes recorrem ao inglês. A demonstração roteirizada também contém conteúdo narrativo fixo em inglês.

## Desenvolvimento

```text
src/rpg_cli/engine/  dados, armazenamento e mapas
src/rpg_cli/llm/     cliente, papéis e esquemas de ferramentas
src/rpg_cli/tools/   implementação das ferramentas
src/rpg_cli/tui/     telas, componentes e serviços Textual
locales/             traduções
tests/               testes do motor, CLI e interface
```

Instale as dependências de desenvolvimento como indicado acima e execute:

```bash
pytest
```

A suíte inclui testes de interface com o piloto do Textual. As dependências de execução são PyYAML, HTTPX, Click, Rich e Textual (`>=8.0,<9.0`); as de desenvolvimento incluem pytest e pytest-cov. A CI usa GitHub Actions.

Para adicionar um idioma, crie `locales/<code>.yaml` com base em um arquivo existente, traduza prompts, descrições das ferramentas, mensagens da CLI e a seção `tui`, e selecione o código na configuração. Contribuições são bem-vindas: abra uma issue ou pull request, explique a mudança e inclua testes relevantes.

## Estado e próximos passos

**Esqueleto inicial:** o motor (dados, armazenamento e mapas), as oito ferramentas, i18n e CLI manual estão implementados e testados. A interface Textual e sua demonstração roteirizada também estão implementadas, com testes de interface. O ciclo completo de jogo com um LLM local real continua **exploratório**; espere iterar nos prompts e no comportamento para diferentes tamanhos de modelo e servidores.

Possíveis evoluções incluem melhorar prompts, aprimorar o ciclo de jogo e ampliar a interoperabilidade com modelos; são ideias, não funcionalidades prometidas.

## Licença e créditos

MIT. Criado pela **Dev's Café Community**, com [Textual](https://textual.textualize.io/) e [Rich](https://rich.readthedocs.io/).
