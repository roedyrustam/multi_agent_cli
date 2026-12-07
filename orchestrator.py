from agent import Agent
from config import get_workflow_config, get_agent_config
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table
from rich.prompt import Prompt

console = Console()


def make_tool_logger(console_obj: Console):
    """Return an on_tool_call callback that prints concise tool activity."""
    def _on_tool_call(tool_name: str, args: dict):
        preview = ", ".join(f"{k}={repr(v)[:40]}" for k, v in args.items())
        console_obj.print(f"  [dim]↳ Tool: [cyan]{tool_name}[/cyan]({preview})[/dim]")
    return _on_tool_call


def print_token_table(console_obj: Console, agents_map: dict):
    """Print a Rich table summarizing token usage and estimated cost per agent."""
    table = Table(title="📊 Token & Cost Tracker")
    table.add_column("Agent", style="cyan")
    table.add_column("Tokens Used", style="magenta")
    table.add_column("Est. Cost (USD)", style="green")

    total_tokens = 0
    total_cost = 0.0

    for name, ag in agents_map.items():
        table.add_row(name, str(ag.total_tokens), f"${ag.total_cost:.6f}")
        total_tokens += ag.total_tokens
        total_cost += ag.total_cost

    table.add_row(
        "Total",
        str(total_tokens),
        f"[bold]${total_cost:.6f}[/bold]",
        style="yellow",
    )
    console_obj.print(table)


class Orchestrator:
    def __init__(self, config: dict):
        self.config = config
        self.agents = {}

    def initialize_agents(self, workflow_name: str):
        workflow = get_workflow_config(workflow_name, self.config)

        steps = workflow.get("steps", [])
        for step in steps:
            agent_name = step.get("agent")
            if agent_name not in self.agents:
                agent_cfg = get_agent_config(agent_name, self.config)
                self.agents[agent_name] = Agent(
                    agent_cfg, on_tool_call=make_tool_logger(console)
                )

        return workflow

    def run_workflow(self, workflow_name: str, task: str):
        from logger import ConversationLogger

        workflow = self.initialize_agents(workflow_name)

        logger = ConversationLogger("workflow", workflow_name)
        logger.log_user(task)

        current_input = task
        console.print(f"[bold blue]Starting workflow:[/bold blue] {workflow_name}")
        console.print(f"[bold blue]Initial Task:[/bold blue] {task}\n")

        steps = workflow.get("steps", [])
        for i, step in enumerate(steps):
            agent_name = step.get("agent")
            agent = self.agents[agent_name]

            console.rule(
                f"[bold green]Step {i+1}: Executing Agent {agent_name} ({agent.role})[/bold green]"
            )

            if i == 0:
                prompt = current_input
            else:
                prompt = (
                    f"Original Task: {task}\n\n"
                    f"Previous Agent Output to review/build upon:\n{current_input}"
                )

            with console.status(
                f"[bold yellow]{agent_name} is thinking...[/bold yellow]",
                spinner="dots",
            ):
                reply = agent.chat(prompt)

            logger.log_agent(agent_name, reply)

            console.print(
                Panel(Markdown(reply), title=f"{agent_name} Output", border_style="green")
            )
            current_input = reply

            if step.get("require_human_approval"):
                approval = Prompt.ask(
                    "[bold red]Approve this output to continue? (y/n)[/bold red]",
                    default="y",
                )
                if approval.lower() != "y":
                    console.print("[yellow]Workflow halted by user.[/yellow]")
                    break

        console.rule(f"[bold blue]Workflow '{workflow_name}' Completed[/bold blue]")
        console.print(f"[green]Log saved to: {logger.get_filepath()}[/green]\n")

        print_token_table(console, self.agents)

        return current_input
