# Multi-Agent CLI — Technical Documentation

Comprehensive architecture, configuration, and developer reference for `multi_agent_cli`.

---

## 1. System Architecture

`multi_agent_cli` is a lightweight, transparent multi-agent orchestration CLI built on **Typer**, **Rich**, and **LiteLLM**.

```text
cli.py (Typer entrypoint: setup, doctor, run, swarm, chat, list-*, inspect-skill, create-skill)
 ├── config.py           -> Loads .env and agents.yaml
 ├── skills_parser.py    -> Discovers & loads Markdown skills (Local + Antigravity + Plugins)
 ├── director.py         -> SwarmDirector: dynamic JSON planning + step execution + cost summary
 ├── orchestrator.py     -> Orchestrator: static YAML workflow runner + live tool logger + cost table
 ├── agent.py            -> Agent: LiteLLM completion loop, reasoning_effort, tool scoping, token tracking
 ├── logger.py           -> ConversationLogger: exports Markdown transcripts to outputs/
 └── tools/
     └── core_tools.py   -> 9 built-in tools + schema filtering
```

---

## 2. Module Reference

### `cli.py`
Entrypoint registered as both `macli` and `swarmcli` in `pyproject.toml` and `setup.py`.

| Command | Description |
| :--- | :--- |
| `macli setup` | Interactive `.env` wizard (Gemini, Groq, OpenAI, Anthropic, xAI, DeepSeek, OpenRouter, Ollama, `DEFAULT_MODEL`). |
| `macli doctor` | Health check for `.env`, `agents.yaml`, API keys, `DEFAULT_MODEL`, skill resolution, and `duckduckgo-search`. |
| `macli list-agents` | Displays configured agents, roles, models, and skills from `agents.yaml`. |
| `macli list-skills` | Lists all skills discovered across local `skills/` and global Antigravity/plugin directories. |
| `macli inspect-skill <name>` | Renders a skill's source, path, description, and Markdown instructions. |
| `macli create-skill` | Interactive wizard to generate a new `skills/<name>.md` template. |
| `macli run "<task>" [-w <workflow>] [--safe] [--show-reasoning]` | Executes a static workflow defined in `agents.yaml` (default: `research_and_write`). |
| `macli swarm "<task>" [-m <max_steps>] [-a] [-s] [-p] [--show-reasoning]` | Launches `SwarmDirector` (`--approve`, `--safe`, `--parallel`, `--show-reasoning`). |
| `macli chat <agent_name> [--safe] [--show-reasoning]` | Interactive chat session supporting `/clear`, `/tokens`, `/help`, and `exit`/`quit`. |

### `agent.py` (`Agent`)
- Sets `litellm.drop_params = True` for cross-provider compatibility with reasoning/frontier models.
- Supports `model: "default"` (resolved from `DEFAULT_MODEL`, fallback `gemini/gemini-2.5-flash`) or any LiteLLM provider string.
- Optional config fields:
  - `reasoning_effort`: `"low" | "medium" | "high"` forwarded to `litellm.completion`.
  - `tools`: list of allowed tool names from `AVAILABLE_TOOLS_MAP` (defaults to all 9 tools).
  - `max_loops`: maximum tool-calling iterations per turn (default `10`).
- Constructor options:
  - `enable_tools=False`: disables tool schemas (used by `SwarmDirector` planner).
  - `on_tool_call(tool_name, args)`: callback invoked before executing each tool.
  - `max_tool_output_chars=16000`: truncates oversized tool outputs to protect context windows.
- Tracks `total_tokens`, `total_cost`, and `last_reasoning`.

### `director.py` (`SwarmDirector`)
- Uses a tool-disabled `Swarm Director` agent to decompose a task into a JSON array of `{"agent": ..., "instructions": ...}` steps, aware of each agent's role, description, and skills.
- `extract_json_plan()` handles raw JSON, markdown code fences, and prose-wrapped arrays, with 1 automatic JSON repair attempt on parse failure.
- Executes steps up to `max_steps`, supports `require_approval`, logs transcripts to `outputs/`, and prints a combined token/cost summary table (including the Director).

### `orchestrator.py` (`Orchestrator`)
- Loads static `workflows` from `agents.yaml` and runs steps sequentially, passing each agent's output as context to the next step.
- Supports `require_human_approval: true` per step and prints `print_token_table()` on completion.

### `skills_parser.py`
Scans skill directories in priority order:
1. Local `<repo>/skills/` (highest priority on duplicate skill names)
2. `~/.gemini/antigravity/builtin/skills/`
3. `~/.gemini/config/plugins/*/skills/`

Skips non-skill subdirectories (`.git`, `node_modules`, `__pycache__`, `references`, `scripts`, `assets`).

### `tools/core_tools.py`
Provides 9 tools (`read_file`, `write_file`, `edit_file`, `list_directory`, `search_files`, `execute_python`, `run_shell`, `web_search`, `fetch_url`) and `get_tools_schema(allowed_tools)`.

---

## 3. Configuration (`agents.yaml` & `.env`)

### `.env` Variables
See `.env.example`:
- `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `XAI_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`
- `OLLAMA_API_BASE` (e.g. `http://localhost:11434`)
- `DEFAULT_MODEL` (e.g. `gemini/gemini-2.5-flash`)

### `agents.yaml` Schema
```yaml
agents:
  - name: "Researcher"
    role: "Senior AI Researcher"
    model: "default"
    description: "Responsible for gathering facts and searching for information."
    skills:
      - "research-expert"
    # Optional:
    # reasoning_effort: "medium"
    # max_loops: 10
    # tools: ["web_search", "fetch_url", "read_file"]

workflows:
  - name: "research_and_write"
    description: "Research a topic and then write a comprehensive guide."
    steps:
      - agent: "Researcher"
        require_human_approval: true
      - agent: "Writer"
```

---

## 4. Testing & CI

Run the full test suite locally:
```bash
.\venv\Scripts\python.exe -m pytest -v
```
Tests live in `tests/` (`test_core_tools.py`, `test_config_and_skills.py`, `test_agent_and_director.py`, `test_cli.py`) and mock `litellm.completion` / network calls so they run deterministically offline. GitHub Actions CI is configured in `.github/workflows/ci.yml`.
