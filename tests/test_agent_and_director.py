import json
from types import SimpleNamespace
from unittest.mock import patch
import pytest

from agent import Agent
from director import extract_json_plan, SwarmDirector


def _make_response(content="", tool_calls=None, total_tokens=10):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(message=message)
    usage = SimpleNamespace(total_tokens=total_tokens)
    return SimpleNamespace(choices=[choice], usage=usage)


def _make_tool_call(call_id: str, name: str, arguments: dict):
    fn = SimpleNamespace(name=name, arguments=json.dumps(arguments))
    return SimpleNamespace(id=call_id, function=fn)


def test_agent_chat_and_reset():
    cfg = {"name": "Tester", "role": "QA", "model": "gpt-4o-mini", "skills": []}
    ag = Agent(cfg)

    with patch("agent.litellm.completion", return_value=_make_response("Hello!", total_tokens=25)):
        reply = ag.chat("Hi")

    assert reply == "Hello!"
    assert ag.total_tokens == 25
    assert len(ag.messages) == 3

    ag.reset_history()
    assert len(ag.messages) == 1
    assert ag.messages[0]["role"] == "system"


def test_agent_tool_call_loop_and_permission(tmp_path):
    target = tmp_path / "out.txt"
    calls_seen = []

    cfg = {
        "name": "Scoped",
        "role": "Worker",
        "model": "gpt-4o-mini",
        "tools": ["write_file", "read_file"],
    }
    ag = Agent(cfg, on_tool_call=lambda name, args: calls_seen.append(name))

    tc1 = _make_tool_call("c1", "write_file", {"filepath": str(target), "content": "abc"})
    tc2 = _make_tool_call("c2", "run_shell", {"command": "echo nope"})
    resp1 = _make_response("", tool_calls=[tc1, tc2], total_tokens=15)
    resp2 = _make_response("Done writing.", tool_calls=None, total_tokens=10)

    with patch("agent.litellm.completion", side_effect=[resp1, resp2]):
        reply = ag.chat("Write a file")

    assert reply == "Done writing."
    assert target.read_text(encoding="utf-8") == "abc"
    assert calls_seen == ["write_file"]
    # Verify assistant tool_call message was serialized as a plain dict
    assert isinstance(ag.messages[2], dict)
    assert ag.messages[2]["role"] == "assistant"
    # Verify disallowed tool returned error message
    assert "not permitted" in ag.messages[4]["content"]


def test_agent_enable_tools_false():
    cfg = {"name": "Planner", "role": "Director", "model": "gpt-4o-mini"}
    ag = Agent(cfg, enable_tools=False)

    with patch("agent.litellm.completion", return_value=_make_response("[]")) as mock_comp:
        ag.chat("Plan")
        _, kwargs = mock_comp.call_args
        assert "tools" not in kwargs


def test_extract_json_plan_variants():
    raw = '[{"agent": "Researcher", "instructions": "Search"}]'
    assert extract_json_plan(raw)[0]["agent"] == "Researcher"

    fenced = 'Here is the plan:\n```json\n[{"agent": "Writer", "instructions": "Write"}]\n```'
    assert extract_json_plan(fenced)[0]["agent"] == "Writer"

    with pytest.raises(Exception):
        extract_json_plan("not json at all")


def test_swarm_director_run_swarm():
    cfg = {
        "agents": [
            {"name": "Researcher", "role": "Research", "model": "default", "description": "Finds facts", "skills": []},
            {"name": "Writer", "role": "Write", "model": "default", "description": "Writes docs", "skills": []},
        ],
        "workflows": [],
    }
    director = SwarmDirector(cfg)

    plan_json = json.dumps([
        {"agent": "Researcher", "instructions": "Find X"},
        {"agent": "Writer", "instructions": "Summarize X"},
    ])
    responses = [
        _make_response(plan_json, total_tokens=20),
        _make_response("Facts about X", total_tokens=30),
        _make_response("Summary of X", total_tokens=40),
    ]

    with patch("agent.litellm.completion", side_effect=responses):
        final = director.run_swarm("Explain X", max_steps=2)

    assert final == "Summary of X"


def test_agent_reasoning_effort_and_tool_truncation(tmp_path):
    big_file = tmp_path / "big.txt"
    big_file.write_text("A" * 500, encoding="utf-8")

    cfg = {
        "name": "Reasoner",
        "role": "Analyst",
        "model": "deepseek/deepseek-reasoner",
        "reasoning_effort": "high",
    }
    ag = Agent(cfg, max_tool_output_chars=100)

    tc = _make_tool_call("c1", "read_file", {"filepath": str(big_file)})
    resp1 = _make_response("", tool_calls=[tc], total_tokens=10)
    resp2 = _make_response("Analyzed.", tool_calls=None, total_tokens=10)

    with patch("agent.litellm.completion", side_effect=[resp1, resp2]) as mock_comp:
        reply = ag.chat("Read big file")

    assert reply == "Analyzed."
    _, kwargs = mock_comp.call_args
    assert kwargs["reasoning_effort"] == "high"
    assert "truncated to protect context window" in ag.messages[3]["content"]


def test_agent_safe_mode_denial(tmp_path):
    target = tmp_path / "blocked.txt"
    cfg = {"name": "SafeAgent", "role": "Worker", "model": "gpt-4o-mini"}
    ag = Agent(cfg, confirm_tool_call=lambda name, args: False)

    tc = _make_tool_call("c1", "write_file", {"filepath": str(target), "content": "secret"})
    resp1 = _make_response("", tool_calls=[tc], total_tokens=10)
    resp2 = _make_response("Understood, skipped write.", tool_calls=None, total_tokens=10)

    with patch("agent.litellm.completion", side_effect=[resp1, resp2]):
        reply = ag.chat("Write blocked file")

    assert reply == "Understood, skipped write."
    assert not target.exists()
    assert "denied by user in safe mode" in ag.messages[3]["content"]


def test_swarm_director_parallel_execution():
    cfg = {
        "agents": [
            {"name": "Researcher", "role": "Research", "model": "default", "description": "Finds facts", "skills": []},
            {"name": "Writer", "role": "Write", "model": "default", "description": "Writes docs", "skills": []},
        ],
        "workflows": [],
    }
    director = SwarmDirector(cfg)

    plan_json = json.dumps([
        {"agent": "Researcher", "instructions": "Task A"},
        {"agent": "Writer", "instructions": "Task B"},
    ])
    responses = [
        _make_response(plan_json, total_tokens=15),
        _make_response("Result A", total_tokens=20),
        _make_response("Result B", total_tokens=25),
    ]

    with patch("agent.litellm.completion", side_effect=responses):
        combined = director.run_swarm("Run both", parallel=True)

    assert "Result A" in combined
    assert "Result B" in combined
