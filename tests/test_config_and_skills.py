import pytest
from config import load_config, get_agent_config, get_workflow_config
from skills_parser import get_all_skills, load_skill, get_skill_info


def test_load_config_and_lookup():
    cfg = load_config()
    assert "agents" in cfg
    assert "workflows" in cfg

    researcher = get_agent_config("Researcher", cfg)
    assert researcher["role"] == "Senior AI Researcher"

    wf = get_workflow_config("research_and_write", cfg)
    assert len(wf["steps"]) == 2

    with pytest.raises(ValueError):
        get_agent_config("NonExistentAgent", cfg)

    with pytest.raises(ValueError):
        get_workflow_config("non_existent_workflow", cfg)


def test_skills_registry_and_loader():
    registry = get_all_skills(force_refresh=True)
    assert "research-expert" in registry
    assert registry["research-expert"]["source"] == "Local"

    loaded = load_skill("research-expert")
    assert "SKILL: research-expert" in loaded

    info = get_skill_info("research-expert")
    assert info is not None
    assert "content" in info

    missing = load_skill("definitely-missing-skill-xyz")
    assert "Warning:" in missing
