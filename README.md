<div align="center">

```text
  __  __              ___   _       ___ 
 |  \/  |  __ _   ___| \ \ | |     |_ _|
 | |\/| | / _` | / __| |\ \| |      | | 
 | |  | || (_| || (__| | \ \ |___   | | 
 |_|  |_| \__,_| \___|_|  \_\____| |___|
          S W A R M   D I R E C T O R
            Crafted by Roedy Rustam
```
*A Cyberpunk-Inspired Neural Uplink for AI Swarm Orchestration*

[![CI](https://github.com/roedyrustam/multi_agent_cli/actions/workflows/ci.yml/badge.svg)](https://github.com/roedyrustam/multi_agent_cli/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![LiteLLM](https://img.shields.io/badge/powered%20by-LiteLLM-blueviolet.svg)](https://github.com/BerriAI/litellm)

</div>
A lightweight, beginner-friendly Python Command Line Interface (CLI) for orchestrating multiple AI agents. Built with **LiteLLM**, **Typer**, and **Rich**, this tool makes it incredibly easy to experiment with multi-agent workflows using any LLM provider (OpenAI, Anthropic, Gemini, Groq, xAI/Grok, DeepSeek, Ollama, etc.)—even on free tiers!

This project features native integration with the **Vibes-Plug** ecosystem, allowing agents to automatically learn new "skills" from simple Markdown files.

## ✨ Features
- **Frontier Multi-Provider Support**: Switch between Gemini, GPT-4.1/GPT-5/o3, Claude, Grok 3, DeepSeek Reasoner, OpenRouter, Groq, or local Ollama effortlessly via `LiteLLM` (with `reasoning_effort` & `drop_params` support).
- **9 Built-in Agent Tools**: `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files`, `execute_python`, `run_shell`, `web_search`, and `fetch_url` (with per-agent tool scoping via `agents.yaml`).
- **Markdown Skill Injection**: Define expert skills in Markdown (`skills/` directory) and they will be automatically injected into your agent's system prompt.
- **Beautiful Terminal UI**: Uses `Rich` for gorgeous tables, colors, live tool-call visibility, and loading animations.
- **YAML Configuration**: Easily define your agents, their roles, reasoning effort, and step-by-step workflows in `agents.yaml`.
- **Beginner Friendly**: No heavy abstractions like LangGraph or AutoGen—just pure, transparent Python code that is easy to study and modify.

---

## 🛠️ Installation

### 🚀 Quick Install (Windows)

**Using PowerShell:**
```powershell
irm https://raw.githubusercontent.com/roedyrustam/multi_agent_cli/main/install.ps1 | iex
```

**Using CMD (requires curl):**
```cmd
curl -sSL https://raw.githubusercontent.com/roedyrustam/multi_agent_cli/main/install.bat -o install.bat && install.bat
```

### 🐳 Using Docker (Recommended)
If you have Docker and Docker Compose installed, you can skip Python environment setup entirely!
```bash
# Ensure you have your .env file ready
docker-compose up -d

# To attach to the interactive chat session:
docker attach multi_agent_cli_cli_1
```

### 🔧 Manual Installation
1. **Clone the repository**
   ```bash
   git clone https://github.com/roedyrustam/multi_agent_cli.git
   cd multi-agent-cli
   ```

2. **Create a virtual environment & Install**
   ```bash
   python -m venv venv
   # Windows:
   .\venv\Scripts\activate
   # Mac/Linux:
   source venv/bin/activate
   
   pip install -e .
   ```


3. **Set up Environment Variables & Default Model**
   The application comes with an interactive setup wizard! Simply run the setup command to configure your API keys (Gemini, Groq, OpenAI, Anthropic, xAI, DeepSeek, OpenRouter, Ollama) and your `DEFAULT_MODEL` (e.g., `gemini/gemini-2.5-flash`, `openai/gpt-4.1`, `anthropic/claude-sonnet-4-5`, `xai/grok-3`, `deepseek/deepseek-reasoner`):
   ```bash
   macli setup
   ```
   Or you can manually copy `.env.example` to `.env` and fill in your keys.

### 🧹 Uninstallation

To completely remove the Swarm Director, remove the PATH registry and delete the environment, simply run the built-in uninstaller from the installation directory:

**Using PowerShell:**
```powershell
cd /path/to/multi-agent-cli
.\uninstall.ps1
```

**Using CMD:**
```cmd
cd \path\to\multi-agent-cli
uninstall.bat
```

---

## 🚀 Usage

### 1. View all Commands
```bash
macli --help
```

### 2. View all Available Agents
```bash
macli list-agents
```

### 3. Check Available Skills
List all skills currently loaded in your `skills/` directory:
```bash
macli list-skills
macli inspect-skill research-expert
```

### 4. Health Diagnostics (`doctor`)
Verify `.env`, API keys, `DEFAULT_MODEL`, `agents.yaml`, and skill resolution:
```bash
macli doctor
```

### 5. Autonomous Swarm Director (Advanced)
Turn the CLI into a dynamic Swarm (like OpenDevin or Hermes). The Swarm Director will dynamically parse your prompt, delegate to agents, and the agents can execute real Python code, run shell commands, search the web, and read/write/edit files!
```bash
macli swarm "Search the web for the latest Python version, write a simple script to print it, and execute it to verify." --max-steps 8 --approve --safe --show-reasoning
# Or run independent steps concurrently:
macli swarm "Research Python 3.14 and Rust 2024 features" --parallel
```

### 6. Run a static Workflow
Execute a multi-agent workflow defined strictly in `agents.yaml`. By default, it runs the `research_and_write` workflow.
```bash
macli run "Build a simple Hello World in Python" --workflow research_and_write
```

### 7. Interactive Chat Mode
Want to chat directly with a single agent to test its skills? You can enter an interactive chat mode!
```bash
macli chat Researcher
```
Inside chat, use `/clear` to reset memory, `/tokens` to check token & cost usage, `/help` for commands, or `exit`/`quit` to leave.

### 8. Auto-Saved Conversation Logs
Every time you run a workflow or chat with an agent, the full conversation is automatically exported as a Markdown file in the `outputs/` directory.

---

## 🧠 How to Add New Skills
The CLI provides a built-in generator to help you create new skills easily:
```bash
macli create-skill
```
This will launch a wizard asking for the skill name and description, and will automatically generate a `.md` file in the `skills/` directory with the proper YAML frontmatter.

For example, a `python-expert.md` skill looks like this:
```markdown
---
name: python-expert
description: You are a Python 3.10+ expert.
---

# Guidelines
1. Always use type hints.
2. Write clean, PEP8 compliant code.
```
Then, assign `python-expert` to any agent in `agents.yaml`.

---

## 🧰 Built-in Tools & Agent Configuration

Agents automatically have access to 9 core tools (or a custom subset via `tools:` in `agents.yaml`):

| Tool | Purpose |
| :--- | :--- |
| `read_file` | Read contents of a local file |
| `write_file` | Write text to a file (auto-creates parent directories) |
| `edit_file` | Replace an exact text snippet inside an existing file |
| `list_directory` | List files and subdirectories |
| `search_files` | Regex/text search across workspace files |
| `execute_python` | Run Python code in an isolated temporary file |
| `run_shell` | Execute a local shell command (30s timeout) |
| `web_search` | Search the web via DuckDuckGo |
| `fetch_url` | Fetch an HTTP(S) URL and extract clean text |

Example `agents.yaml` entry with frontier options:
```yaml
agents:
  - name: "Reviewer"
    role: "Code Reviewer"
    model: "deepseek/deepseek-reasoner" # or "default"
    reasoning_effort: "medium"          # optional: low | medium | high
    max_loops: 10                       # optional tool-call loop cap
    tools: ["read_file", "search_files", "list_directory"]
    description: "Reviews code for bugs and security."
    skills:
      - "security-expert"
```

---

## 🧪 Testing & Architecture

Run the automated test suite:
```bash
pip install -e . pytest
pytest -v
```

For full module-level architecture, API details, and extension guides, see [DOCUMENTATION.md](DOCUMENTATION.md).

---

## 🤝 Contributing
Contributions, issues, and feature requests are welcome! This is an educational project aimed at helping beginners understand AI agents without being overwhelmed by massive frameworks.

## 📝 License
This project is [MIT](LICENSE) licensed.
