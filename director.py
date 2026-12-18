from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from agent import Agent
from config import get_agent_config
from orchestrator import (
    Orchestrator,
    make_safe_confirmer,
    make_tool_logger,
    print_token_table,
    render_reasoning,
)

console = Console()


def extract_json_plan(raw_text: str) -> list:
    """Extract and validate a JSON array plan from an LLM response."""
    text = raw_text.strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    if not text.startswith("["):
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    plan = json.loads(text)
    if not isinstance(plan, list):
        raise ValueError("Plan JSON must be an array of step objects.")
    for idx, step in enumerate(plan):
        if not isinstance(step, dict) or "agent" not in step or "instructions" not in step:
            raise ValueError(
                f"Step {idx + 1} must be an object with 'agent' and 'instructions' keys."
            )
    return plan


class SwarmDirector:
    def __init__(self, config: dict):
        self.config = config
        self.orchestrator = Orchestrator(config)

        director_cfg = {
            "name": "Swarm Director",
            "role": "Master AI Orchestrator",
            "model": os.getenv("DEFAULT_MODEL", "gemini/gemini-2.5-flash"),
            "description": (
                "You manage a swarm of specialized AI agents. You analyze complex tasks "
                "and break them down into steps for your swarm. "
                "You must return ONLY valid JSON."
            ),
        }
        self.director_agent = Agent(director_cfg, enable_tools=False)

    def _formulate_plan(self, task: str) -> list:
        agents_info = []
        for ag in self.config.get("agents", []):
            skills_str = ", ".join(ag.get("skills", [])) or "none"
            agents_info.append(
                f"- Name: {ag.get('name')}, Role: {ag.get('role')}, "
                f"Skills: [{skills_str}], Description: {ag.get('description')}"
            )

        agents_list_str = "\n".join(agents_info)

        prompt = f"""You are the Swarm Director. Break down this task into a workflow using ONLY the available agents below.
Task: {task}

Available Agents:
{agents_list_str}

Return ONLY a valid JSON array of objects, where each object has:
- "agent": exact name of one of the available agents
- "instructions": clear, actionable instructions for that agent

Do NOT include markdown code blocks or any extra commentary—just raw JSON."""

        with console.status(
            "[bold yellow]Director is formulating a plan...[/bold yellow]",
            spinner="dots",
        ):
            response = self.director_agent.chat(prompt)

        try:
            return extract_json_plan(response)
        except Exception as first_err:
            repair_prompt = (
                f"Your previous output was not valid JSON ({first_err}). "
                "Return ONLY a valid JSON array of objects with 'agent' and 'instructions' keys."
            )
            with console.status(
                "[bold yellow]Repairing Director plan JSON...[/bold yellow]",
                spinner="dots",
            ):
                repaired = self.director_agent.chat(repair_prompt)
            return extract_json_plan(repaired)

    def _run_parallel_plan(
        self,
        plan: list,
        task: str,
        logger,
        show_reasoning: bool = False,
    ) -> str:
        """Execute all plan steps concurrently using isolated Agent instances."""
        console.print("[bold cyan]Running swarm steps in parallel...[/bold cyan]")
        results = {}

        def _exec_step(idx: int, step: dict):
            agent_name = step.get("agent")
            instructions = step.get("instructions")
            agent_cfg = get_agent_config(agent_name, self.config)
            ag = Agent(agent_cfg, on_tool_call=make_tool_logger(console))
            prompt = (
                f"Your specific task from the Director: {instructions}\n\n"
                f"Original Task:\n{task}"
            )
            reply = ag.chat(prompt)
            return idx, agent_name, ag, reply

        with ThreadPoolExecutor(max_workers=min(4, len(plan))) as pool:
            futures = [pool.submit(_exec_step, i, step) for i, step in enumerate(plan)]
            for future in as_completed(futures):
                idx, agent_name, ag, reply = future.result()
                results[idx] = (agent_name, ag, reply)

        combined_outputs = []
        for idx in sorted(results.keys()):
            agent_name, ag, reply = results[idx]
            self.orchestrator.agents[f"{agent_name}#{idx + 1}"] = ag
            logger.log_agent(agent_name, reply)
            if show_reasoning:
                render_reasoning(console, agent_name, ag.last_reasoning)
            console.print(
                Panel(
                    Markdown(reply),
                    title=f"{agent_name} (Parallel #{idx + 1})",
                    border_style="cyan",
                )
            )
            combined_outputs.append(f"## {agent_name}\n{reply}")

        return "\n\n".join(combined_outputs)

    def run_swarm(
        self,
        task: str,
        max_steps: int = 10,
        require_approval: bool = False,
        safe_mode: bool = False,
        show_reasoning: bool = False,
        parallel: bool = False,
    ):
        from logger import ConversationLogger

        logger = ConversationLogger("swarm", "director")
        logger.log_user(task)

        console.print(
            "[bold magenta]Swarm Director is analyzing your task...[/bold magenta]"
        )

        try:
            plan = self._formulate_plan(task)
        except Exception as e:
            console.print(
                f"[bold red]Failed to parse Director's plan as JSON:[/bold red] {e}"
            )
            return None

        if len(plan) > max_steps:
            console.print(
                f"[yellow]Plan has {len(plan)} steps; truncating to max_steps={max_steps}.[/yellow]"
            )
            plan = plan[:max_steps]

        logger.log_agent("Swarm Director", json.dumps(plan, indent=2))

        console.print("[bold green]Swarm Director Plan Created![/bold green]")
        for i, step in enumerate(plan, 1):
            console.print(
                f"  {i}. [cyan]{step['agent']}[/cyan]: {step['instructions']}"
            )

        if parallel and not safe_mode and not require_approval and len(plan) > 1:
            current_input = self._run_parallel_plan(
                plan, task, logger, show_reasoning=show_reasoning
            )
        else:
            confirmer = make_safe_confirmer(console) if safe_mode else None
            current_input = task
            for i, step in enumerate(plan):
                agent_name = step.get("agent")
                instructions = step.get("instructions")

                if agent_name not in self.orchestrator.agents:
                    try:
                        agent_cfg = get_agent_config(agent_name, self.config)
                        self.orchestrator.agents[agent_name] = Agent(
                            agent_cfg,
                            on_tool_call=make_tool_logger(console),
                            confirm_tool_call=confirmer,
                        )
                    except ValueError:
                        console.print(
                            f"[bold red]Agent '{agent_name}' not found in configuration. Skipping.[/bold red]"
                        )
                        continue

                agent = self.orchestrator.agents[agent_name]
                console.rule(
                    f"[bold green]Step {i+1}/{len(plan)}: Executing Agent {agent_name} ({agent.role})[/bold green]"
                )

                combined_prompt = (
                    f"Your specific task from the Director: {instructions}\n\n"
                    f"Context/Previous Output:\n{current_input}"
                )

                if safe_mode:
                    reply = agent.chat(combined_prompt)
                else:
                    with console.status(
                        f"[bold yellow]{agent_name} is thinking and acting...[/bold yellow]",
                        spinner="dots",
                    ):
                        reply = agent.chat(combined_prompt)

                logger.log_agent(agent_name, reply)
                if show_reasoning:
                    render_reasoning(console, agent_name, agent.last_reasoning)
                console.print(
                    Panel(
                        Markdown(reply),
                        title=f"{agent_name} Output",
                        border_style="cyan",
                    )
                )
                current_input = reply

                if require_approval and i < len(plan) - 1:
                    approval = Prompt.ask(
                        "[bold red]Approve this step to continue? (y/n)[/bold red]",
                        default="y",
                    )
                    if approval.lower() != "y":
                        console.print("[yellow]Swarm execution halted by user.[/yellow]")
                        break

        console.rule("[bold magenta]Swarm Execution Complete[/bold magenta]")
        console.print(f"[green]Log saved to: {logger.get_filepath()}[/green]\n")

        tracked = {"Swarm Director": self.director_agent, **self.orchestrator.agents}
        print_token_table(console, tracked)
        return current_input
