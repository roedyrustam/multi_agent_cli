import json
from types import SimpleNamespace
from unittest.mock import patch
from typer.testing import CliRunner

from cli import app

runner = CliRunner()


def _mock_resp(content="", total_tokens=10):
    msg = SimpleNamespace(content=content, tool_calls=None)
    choice = SimpleNamespace(message=msg)
    usage = SimpleNamespace(total_tokens=total_tokens)
    return SimpleNamespace(choices=[choice], usage=usage)


def test_cli_list_agents():
    result = runner.invoke(app, ["list-agents"])
    assert result.exit_code == 0
    assert "Researcher" in result.stdout
    assert "Writer" in result.stdout


def test_cli_list_skills_and_inspect():
    res_list = runner.invoke(app, ["list-skills"])
    assert res_list.exit_code == 0
    assert "research-expert" in res_list.stdout

    res_inspect = runner.invoke(app, ["inspect-skill", "research-expert"])
    assert res_inspect.exit_code == 0
    assert "research-expert" in res_inspect.stdout

    res_missing = runner.invoke(app, ["inspect-skill", "does-not-exist-xyz"])
    assert res_missing.exit_code == 1


def test_cli_doctor():
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "agents.yaml" in result.stdout
    assert "Agent Skills" in result.stdout


def test_cli_run_workflow_mocked(tmp_path, monkeypatch):
    monkeypatch.setattr("cli._ensure_env", lambda: None)
    with patch(
        "agent.litellm.completion",
        side_effect=[
            _mock_resp("Research output", 20),
            _mock_resp("Final article", 30),
        ],
    ):
        result = runner.invoke(
            app, ["run", "Test topic", "--workflow", "research_and_write"], input="y\n"
        )
    assert result.exit_code == 0
    assert "Researcher" in result.stdout
    assert "Writer" in result.stdout


def test_cli_swarm_mocked(monkeypatch):
    monkeypatch.setattr("cli._ensure_env", lambda: None)
    plan = json.dumps([{"agent": "Researcher", "instructions": "Check facts"}])
    with patch(
        "agent.litellm.completion",
        side_effect=[_mock_resp(plan, 15), _mock_resp("Swarm result", 25)],
    ):
        result = runner.invoke(app, ["swarm", "Check something", "--max-steps", "3"])
    assert result.exit_code == 0
    assert "Swarm Execution Complete" in result.stdout


def test_cli_swarm_parallel_and_show_reasoning(monkeypatch):
    monkeypatch.setattr("cli._ensure_env", lambda: None)
    plan = json.dumps([
        {"agent": "Researcher", "instructions": "Part 1"},
        {"agent": "Writer", "instructions": "Part 2"},
    ])
    with patch(
        "agent.litellm.completion",
        side_effect=[
            _mock_resp(plan, 10),
            _mock_resp("Out 1", 15),
            _mock_resp("Out 2", 20),
        ],
    ):
        result = runner.invoke(
            app, ["swarm", "Parallel test", "--parallel", "--show-reasoning"]
        )
    assert result.exit_code == 0
    assert "Swarm Execution Complete" in result.stdout
