import os
import typer
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt
from rich.markdown import Markdown
from rich.panel import Panel
from config import load_config, get_agent_config, get_base_dir
from orchestrator import (
    Orchestrator,
    make_safe_confirmer,
    make_tool_logger,
    print_token_table,
    render_reasoning,
)
from director import SwarmDirector
from skills_parser import get_all_skills, get_skill_info
from agent import Agent

app = typer.Typer(help="Multi-Agent CLI for Vibes-Plug Ecosystem")
console = Console()


def _ensure_env():
    env_path = os.path.join(get_base_dir(), ".env")
    if not os.path.exists(env_path):
        console.print("[yellow]No .env file found. Running initial setup...[/yellow]\n")
        setup()


@app.command()
def setup():
    """Interactive setup wizard for API Keys."""
    console.print("[bold yellow]Welcome to the Setup Wizard![/bold yellow]")
    console.print(
        "Let's configure your API keys. You can leave a key blank if you don't plan to use that provider.\n"
    )

    gemini_key = Prompt.ask("Enter your GEMINI_API_KEY (from Google AI Studio)", default="")
    groq_key = Prompt.ask("Enter your GROQ_API_KEY (from Groq Console)", default="")
    openai_key = Prompt.ask("Enter your OPENAI_API_KEY", default="")
    anthropic_key = Prompt.ask("Enter your ANTHROPIC_API_KEY", default="")
    xai_key = Prompt.ask("Enter your XAI_API_KEY (for Grok)", default="")
    deepseek_key = Prompt.ask("Enter your DEEPSEEK_API_KEY", default="")
    openrouter_key = Prompt.ask("Enter your OPENROUTER_API_KEY (for multi-provider routing)", default="")
    ollama_base = Prompt.ask("Enter your OLLAMA_API_BASE (e.g., http://localhost:11434)", default="")

    console.print("\n[bold cyan]Select Default Model[/bold cyan]")
    default_model = Prompt.ask(
        "Enter your DEFAULT_MODEL (e.g., gemini/gemini-2.5-flash, openai/gpt-4.1, anthropic/claude-sonnet-4-5, xai/grok-3, deepseek/deepseek-chat)",
        default="gemini/gemini-2.5-flash",
    )

    env_content = (
        f"GEMINI_API_KEY={gemini_key}\n"
        f"GROQ_API_KEY={groq_key}\n"
        f"OPENAI_API_KEY={openai_key}\n"
        f"ANTHROPIC_API_KEY={anthropic_key}\n"
        f"XAI_API_KEY={xai_key}\n"
        f"DEEPSEEK_API_KEY={deepseek_key}\n"
        f"OPENROUTER_API_KEY={openrouter_key}\n"
        f"OLLAMA_API_BASE={ollama_base}\n"
        f"DEFAULT_MODEL={default_model}\n"
    )

    env_path = os.path.join(get_base_dir(), ".env")
    with open(env_path, "w", encoding="utf-8") as f:
        f.write(env_content)

    console.print("\n[bold green]Success![/bold green] Your keys have been saved to .env")


@app.command()
def run(
    task: str,
    workflow: str = typer.Option(
        "research_and_write", "--workflow", "-w", help="Name of the workflow to run"
    ),
    safe: bool = typer.Option(
        False, "--safe", "-s", help="Prompt before executing file-writing or shell tools"
    ),
    show_reasoning: bool = typer.Option(
        False, "--show-reasoning", help="Display model reasoning traces when available"
    ),
):
    """Runs a specific workflow with the given task."""
    _ensure_env()
    try:
        config = load_config()
        orch = Orchestrator(config)
        orch.run_workflow(
            workflow, task, safe_mode=safe, show_reasoning=show_reasoning
        )
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")


@app.command()
def list_skills():
    """Lists all available skills in the global registry (Local + Antigravity + Claude)."""
    skills = get_all_skills()
    if not skills:
        console.print("[yellow]No skills found globally or locally.[/yellow]")
        return

    table = Table(title="Global Skill Registry")
    table.add_column("Skill Name", style="cyan")
    table.add_column("Source", style="magenta")
    table.add_column("Description", style="green")

    for skill_name, info in sorted(skills.items()):
        desc = info["description"]
        if len(desc) > 60:
            desc = desc[:57] + "..."
        table.add_row(skill_name, info["source"], desc)

    console.print(table)


@app.command()
def inspect_skill(
    skill_name: str = typer.Argument(..., help="The name of the skill to inspect")
):
    """Display full metadata and instructions for a specific skill."""
    info = get_skill_info(skill_name)
    if not info:
        console.print(f"[bold red]Error:[/bold red] Skill '{skill_name}' not found.")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold]Source:[/bold] {info['source']}\n"
            f"[bold]Path:[/bold] {info['path']}\n"
            f"[bold]Description:[/bold] {info['description']}",
            title=f"Skill: {skill_name}",
            border_style="cyan",
        )
    )
    console.print(Markdown(info["content"]))


@app.command()
def list_agents():
    """Lists all configured agents."""
    try:
        config = load_config()
        agents = config.get("agents", [])

        table = Table(title="Configured Agents")
        table.add_column("Name", style="cyan")
        table.add_column("Role", style="magenta")
        table.add_column("Model", style="green")
        table.add_column("Skills", style="yellow")

        for agent in agents:
            skills_str = ", ".join(agent.get("skills", []))
            table.add_row(
                agent.get("name"), agent.get("role"), agent.get("model"), skills_str
            )

        console.print(table)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")


@app.command()
def create_skill():
    """Interactive wizard to create a new Markdown skill."""
    console.print("[bold cyan]Skill Generator Wizard[/bold cyan]")
    skill_name = (
        Prompt.ask("Enter the skill filename (e.g., python-expert)").strip().lower()
    )

    skill_name = skill_name.replace(" ", "-")
    if skill_name.endswith(".md"):
        skill_name = skill_name[:-3]

    description = Prompt.ask("Enter a brief description for this skill")

    skill_content = f"""---
name: {skill_name}
description: {description}
---

# Guidelines
1. Step one...
2. Step two...

# Rules
- Do not...
"""
    skills_dir = os.path.join(get_base_dir(), "skills")
    os.makedirs(skills_dir, exist_ok=True)
    file_path = os.path.join(skills_dir, f"{skill_name}.md")

    if os.path.exists(file_path):
        console.print(f"[bold red]Error:[/bold red] Skill '{skill_name}' already exists.")
        return

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(skill_content)

    console.print(
        f"[bold green]Success![/bold green] Skill created at {file_path}. You can now edit it with your custom instructions!"
    )


@app.command()
def doctor():
    """Run health diagnostics on .env, agents.yaml, skills, and tools."""
    table = Table(title="🩺 Multi-Agent CLI Diagnostics")
    table.add_column("Check", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Details", style="white")

    base_dir = get_base_dir()
    env_path = os.path.join(base_dir, ".env")
    if os.path.exists(env_path):
        table.add_row(".env file", "[green]OK[/green]", env_path)
    else:
        table.add_row(".env file", "[yellow]MISSING[/yellow]", "Run 'macli setup'")

    try:
        config = load_config()
        agents = config.get("agents", [])
        workflows = config.get("workflows", [])
        table.add_row(
            "agents.yaml",
            "[green]OK[/green]",
            f"{len(agents)} agents, {len(workflows)} workflows",
        )
    except Exception as e:
        table.add_row("agents.yaml", "[red]ERROR[/red]", str(e))
        console.print(table)
        return

    key_vars = [
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GROQ_API_KEY",
        "XAI_API_KEY",
        "DEEPSEEK_API_KEY",
        "OPENROUTER_API_KEY",
        "OLLAMA_API_BASE",
    ]
    configured_keys = [k for k in key_vars if os.getenv(k)]
    default_model = os.getenv("DEFAULT_MODEL", "gemini/gemini-2.5-flash (fallback)")
    table.add_row(
        "API Keys",
        "[green]OK[/green]" if configured_keys else "[yellow]NONE[/yellow]",
        ", ".join(configured_keys) if configured_keys else "No provider keys set",
    )
    table.add_row("DEFAULT_MODEL", "[cyan]INFO[/cyan]", default_model)

    registry = get_all_skills()
    missing_skills = []
    for ag in agents:
        for sk in ag.get("skills", []):
            if sk not in registry:
                missing_skills.append(f"{ag.get('name')}:{sk}")
    if missing_skills:
        table.add_row(
            "Agent Skills",
            "[yellow]WARN[/yellow]",
            f"Missing: {', '.join(missing_skills)}",
        )
    else:
        table.add_row(
            "Agent Skills",
            "[green]OK[/green]",
            f"All referenced skills resolved ({len(registry)} total available)",
        )

    try:
        import duckduckgo_search  # noqa: F401
        table.add_row("web_search tool", "[green]OK[/green]", "duckduckgo-search available")
    except ImportError:
        table.add_row(
            "web_search tool", "[yellow]WARN[/yellow]", "duckduckgo-search not installed"
        )

    console.print(table)


@app.command()
def chat(
    agent_name: str = typer.Argument(
        ..., help="The name of the agent to chat with (defined in agents.yaml)"
    ),
    safe: bool = typer.Option(
        False, "--safe", "-s", help="Prompt before executing file-writing or shell tools"
    ),
    show_reasoning: bool = typer.Option(
        False, "--show-reasoning", help="Display model reasoning traces when available"
    ),
):
    """Start an interactive chat session with a specific agent."""
    _ensure_env()
    try:
        from logger import ConversationLogger

        config = load_config()
        agent_cfg = get_agent_config(agent_name, config)
        confirmer = make_safe_confirmer(console) if safe else None
        agent = Agent(
            agent_cfg,
            on_tool_call=make_tool_logger(console),
            confirm_tool_call=confirmer,
        )

        logger = ConversationLogger("chat", agent_name)

        console.print(
            f"\n[bold green]Started interactive chat with {agent_name} ({agent.role})[/bold green]"
        )
        console.print(
            "Commands: [bold]/clear[/bold] reset history, [bold]/tokens[/bold] show usage, "
            "[bold]/help[/bold] show commands, [bold red]exit[/bold red]/[bold red]quit[/bold red] to end.\n"
        )

        while True:
            user_input = Prompt.ask("[bold blue]You[/bold blue]")
            cmd = user_input.strip().lower()

            if cmd in ["exit", "quit"]:
                console.print("[yellow]Ending chat session...[/yellow]")
                console.print(f"[green]Chat log saved to: {logger.get_filepath()}[/green]\n")
                print_token_table(console, {agent_name: agent})
                break

            if cmd == "/clear":
                agent.reset_history()
                console.print("[yellow]Conversation history cleared.[/yellow]\n")
                continue

            if cmd == "/tokens":
                print_token_table(console, {agent_name: agent})
                console.print()
                continue

            if cmd == "/help":
                console.print(
                    "[cyan]/clear[/cyan] - Reset conversation memory\n"
                    "[cyan]/tokens[/cyan] - Show token & cost tracker\n"
                    "[cyan]exit / quit[/cyan] - End session\n"
                )
                continue

            if not user_input.strip():
                continue

            logger.log_user(user_input)

            if safe:
                reply = agent.chat(user_input)
            else:
                with console.status(
                    f"[bold yellow]{agent_name} is typing...[/bold yellow]", spinner="dots"
                ):
                    reply = agent.chat(user_input)

            logger.log_agent(agent_name, reply)

            if show_reasoning:
                render_reasoning(console, agent_name, agent.last_reasoning)

            console.print(Panel(Markdown(reply), title=agent_name, border_style="green"))
            console.print()

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")


@app.command()
def swarm(
    task: str,
    max_steps: int = typer.Option(10, "--max-steps", "-m", help="Maximum swarm steps to execute"),
    approve: bool = typer.Option(
        False, "--approve", "-a", help="Require human approval after each step"
    ),
    safe: bool = typer.Option(
        False, "--safe", "-s", help="Prompt before executing file-writing or shell tools"
    ),
    show_reasoning: bool = typer.Option(
        False, "--show-reasoning", help="Display model reasoning traces when available"
    ),
    parallel: bool = typer.Option(
        False, "--parallel", "-p", help="Execute planned swarm steps concurrently"
    ),
):
    """Launch the Autonomous Swarm Director to dynamically orchestrate agents and tools."""
    _ensure_env()
    try:
        config = load_config()
        director = SwarmDirector(config)
        director.run_swarm(
            task,
            max_steps=max_steps,
            require_approval=approve,
            safe_mode=safe,
            show_reasoning=show_reasoning,
            parallel=parallel,
        )
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")


if __name__ == "__main__":
    console.print("[bold magenta]Welcome to Multi-Agent CLI![/bold magenta]")
    app()
