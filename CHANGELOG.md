# Changelog

All notable changes to `multi-agent-cli` are documented in this file.

## [1.0.0] - Stable Release

### Added
- **9 Built-in Core Tools** (`tools/core_tools.py`): `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files`, `execute_python`, `run_shell`, `web_search`, and `fetch_url`, with per-agent tool scoping via `agents.yaml`.
- **Frontier LLM Compatibility** (`agent.py`): `litellm.drop_params = True`, optional `reasoning_effort` (`low` / `medium` / `high`), `reasoning_content` capture (`--show-reasoning`), and `max_tool_output_chars` context protection.
- **Safe Mode Guardrails** (`--safe` / `-s`): Interactive confirmation prompt before executing mutating tools (`write_file`, `edit_file`, `execute_python`, `run_shell`) in `run`, `chat`, and `swarm`.
- **Parallel Swarm Execution** (`--parallel` / `-p`): Concurrent execution of planned swarm steps via `ThreadPoolExecutor` in `SwarmDirector`.
- **CLI Diagnostics & Skill Inspection**: `macli doctor`, `macli inspect-skill <name>`, and in-chat `/clear`, `/tokens`, `/help` commands.
- **Packaging, Documentation & CI**: `pyproject.toml`, `DOCUMENTATION.md`, GitHub Actions CI (`.github/workflows/ci.yml`), and offline-deterministic `pytest` suite (`tests/`).

### Fixed
- Fixed `write_file` failure when writing bare filenames without a parent directory.
- Replaced `.temp_script.py` in `execute_python` with auto-cleaned `tempfile.NamedTemporaryFile`.
- Hardened `SwarmDirector` JSON plan parsing with code-fence/bracket extraction and 1x automatic repair.
- Added missing local skills (`typescript-expert.md`, `security-expert.md`) referenced in `agents.yaml`.
