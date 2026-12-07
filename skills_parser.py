from pathlib import Path
from typing import Optional
import frontmatter
from config import get_base_dir

# Cache to avoid rescanning every time
_GLOBAL_SKILLS_CACHE = {}
_SKIP_DIR_NAMES = {".git", "node_modules", "__pycache__", "references", "scripts", "assets"}


def get_search_paths():
    """Return a list of paths to scan for skills."""
    local_skills_dir = Path(get_base_dir()) / "skills"
    paths = [
        local_skills_dir.resolve(),
    ]

    home = Path.home()

    ag_builtin = home / ".gemini" / "antigravity" / "builtin" / "skills"
    if ag_builtin.exists():
        paths.append(ag_builtin)

    plugins_dir = home / ".gemini" / "config" / "plugins"
    if plugins_dir.exists():
        for plugin_folder in plugins_dir.iterdir():
            if plugin_folder.is_dir():
                skill_folder = plugin_folder / "skills"
                if skill_folder.exists():
                    paths.append(skill_folder)

    return paths


def _should_skip(md_file: Path, root: Path) -> bool:
    rel_parts = md_file.relative_to(root).parts[:-1]
    return any(part in _SKIP_DIR_NAMES for part in rel_parts)


def get_all_skills(force_refresh: bool = False) -> dict:
    """
    Scan all global paths and return a dictionary:
    { "skill_name": {"path": "absolute_path", "source": "...", "description": "..."} }
    """
    global _GLOBAL_SKILLS_CACHE
    if _GLOBAL_SKILLS_CACHE and not force_refresh:
        return _GLOBAL_SKILLS_CACHE

    skills_registry = {}
    paths_to_scan = get_search_paths()

    for search_path in paths_to_scan:
        if not search_path.exists():
            continue

        source_name = "Local"
        path_str = str(search_path).replace("\\", "/")
        if ".gemini/antigravity/builtin" in path_str:
            source_name = "Antigravity Built-in"
        elif ".gemini/config/plugins" in path_str:
            plugin_name = search_path.parent.name
            source_name = f"Plugin: {plugin_name}"

        for md_file in search_path.rglob("*.md"):
            if _should_skip(md_file, search_path):
                continue
            try:
                with open(md_file, "r", encoding="utf-8") as f:
                    post = frontmatter.load(f)

                metadata = post.metadata
                if "name" in metadata:
                    skill_name = metadata["name"]
                    if skill_name not in skills_registry or source_name == "Local":
                        skills_registry[skill_name] = {
                            "path": str(md_file),
                            "source": source_name,
                            "description": metadata.get("description", "No description"),
                        }
            except Exception:
                pass

    _GLOBAL_SKILLS_CACHE = skills_registry
    return skills_registry


def get_skill_info(skill_name: str) -> Optional[dict]:
    """Return registry metadata + raw content for a skill, or None if not found."""
    registry = get_all_skills()
    if skill_name not in registry:
        return None
    entry = dict(registry[skill_name])
    with open(entry["path"], "r", encoding="utf-8") as f:
        post = frontmatter.load(f)
    entry["content"] = post.content
    entry["metadata"] = post.metadata
    return entry


def load_skill(skill_name: str) -> str:
    """
    Load a markdown skill file from the global registry,
    parse its YAML frontmatter, and return formatted markdown content.
    """
    registry = get_all_skills()

    if skill_name not in registry:
        return f"Warning: Skill '{skill_name}' not found globally. Proceeding without it."

    skill_path = registry[skill_name]["path"]

    try:
        with open(skill_path, "r", encoding="utf-8") as f:
            post = frontmatter.load(f)

        metadata = post.metadata
        content = post.content

        formatted_skill = f"\n--- SKILL: {metadata.get('name', skill_name)} ---\n"
        formatted_skill += f"Source: {registry[skill_name]['source']}\n"
        if "description" in metadata:
            formatted_skill += f"Description: {metadata['description']}\n\n"
        formatted_skill += f"{content}\n--- END SKILL ---\n"

        return formatted_skill
    except Exception as e:
        return f"Error loading skill '{skill_name}': {str(e)}"
