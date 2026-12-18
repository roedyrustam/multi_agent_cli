import html
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from typing import List, Optional

_SKIP_DIRS = {".git", "venv", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
MUTATING_TOOLS = {"write_file", "edit_file", "execute_python", "run_shell"}


def read_file(filepath: str) -> str:
    """Read and return the contents of a local file."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"


def write_file(filepath: str, content: str) -> str:
    """Write text content to a local file, creating parent directories if needed."""
    try:
        parent = os.path.dirname(filepath)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return f"File successfully written to {filepath}"
    except Exception as e:
        return f"Error writing file: {e}"


def edit_file(filepath: str, old_text: str, new_text: str) -> str:
    """Replace an exact text occurrence in a local file."""
    try:
        if not os.path.exists(filepath):
            return f"Error: File '{filepath}' not found."
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        if old_text not in content:
            return f"Error: Target text not found in '{filepath}'."
        occurrences = content.count(old_text)
        updated = content.replace(old_text, new_text, 1)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(updated)
        note = f" (replaced first of {occurrences} occurrences)" if occurrences > 1 else ""
        return f"File '{filepath}' updated successfully{note}."
    except Exception as e:
        return f"Error editing file: {e}"


def list_directory(dirpath: str = ".") -> str:
    """List files and subdirectories in the specified directory."""
    try:
        if not os.path.exists(dirpath):
            return f"Error: Directory '{dirpath}' not found."
        entries = sorted(os.listdir(dirpath))
        if not entries:
            return f"Directory '{dirpath}' is empty."
        lines = []
        for entry in entries:
            full = os.path.join(dirpath, entry)
            kind = "[DIR] " if os.path.isdir(full) else "[FILE]"
            lines.append(f"{kind} {entry}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing directory: {e}"


def search_files(pattern: str, dirpath: str = ".") -> str:
    """Search for a regex or text pattern across files in a directory."""
    try:
        if not os.path.exists(dirpath):
            return f"Error: Directory '{dirpath}' not found."
        regex = re.compile(pattern, re.IGNORECASE)
        matches = []
        for root, dirs, files in os.walk(dirpath):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
            for fname in files:
                fpath = os.path.join(root, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        for lineno, line in enumerate(f, 1):
                            if regex.search(line):
                                matches.append(f"{fpath}:{lineno}: {line.strip()[:160]}")
                                if len(matches) >= 50:
                                    matches.append("... (truncated at 50 matches)")
                                    return "\n".join(matches)
                except OSError:
                    continue
        return "\n".join(matches) if matches else f"No matches found for '{pattern}'."
    except re.error as e:
        return f"Invalid regex pattern: {e}"
    except Exception as e:
        return f"Search error: {e}"


def execute_python(code: str) -> str:
    """Execute a block of Python code in an isolated temporary file."""
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = result.stdout
        if result.stderr:
            output += f"\nErrors:\n{result.stderr}"
        return output if output.strip() else "Execution finished with no output."
    except subprocess.TimeoutExpired:
        return "Execution error: Python script timed out after 15 seconds."
    except Exception as e:
        return f"Execution error: {e}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def run_shell(command: str) -> str:
    """Execute a shell command locally with a 30-second timeout."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        parts = []
        if result.stdout:
            parts.append(result.stdout.rstrip())
        if result.stderr:
            parts.append(f"STDERR:\n{result.stderr.rstrip()}")
        parts.append(f"Exit code: {result.returncode}")
        return "\n".join(parts)
    except subprocess.TimeoutExpired:
        return "Shell error: Command timed out after 30 seconds."
    except Exception as e:
        return f"Shell error: {e}"


def web_search(query: str) -> str:
    """Search the web using DuckDuckGo and return top 5 results."""
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
            if not results:
                return "No results found."
            return "\n\n".join(
                [
                    f"Title: {r['title']}\nLink: {r['href']}\nSnippet: {r['body']}"
                    for r in results
                ]
            )
    except ImportError:
        return "duckduckgo-search package is not installed. Run 'pip install duckduckgo-search'"
    except Exception as e:
        return f"Search error: {e}"


def fetch_url(url: str, max_chars: int = 12000) -> str:
    """Fetch a web page via HTTP(S) and return clean, readable text."""
    if not url.startswith(("http://", "https://")):
        return "Error: URL must start with http:// or https://"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; MultiAgentCLI/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")

        cleaned = re.sub(
            r"<(script|style|noscript)[^>]*>[\s\S]*?</\1>",
            " ",
            raw,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = html.unescape(cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) > max_chars:
            return cleaned[:max_chars] + "\n... (content truncated)"
        return cleaned if cleaned else "Page returned empty text."
    except Exception as e:
        return f"Error fetching URL '{url}': {e}"


AVAILABLE_TOOLS_MAP = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_directory": list_directory,
    "search_files": search_files,
    "execute_python": execute_python,
    "run_shell": run_shell,
    "web_search": web_search,
    "fetch_url": fetch_url,
}

CORE_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a local file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Path to the file."}
                },
                "required": ["filepath"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text content to a local file. Creates parent directories if they don't exist.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Path to the file to write."},
                    "content": {"type": "string", "description": "Content to write into the file."},
                },
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace an exact text snippet inside an existing local file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Path to the file to edit."},
                    "old_text": {"type": "string", "description": "Exact existing text to replace."},
                    "new_text": {"type": "string", "description": "Replacement text."},
                },
                "required": ["filepath", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List files and subdirectories in a local directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "dirpath": {
                        "type": "string",
                        "description": "Directory path to list (defaults to '.').",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for a regex or text pattern across files in a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Text or regex pattern to search for."},
                    "dirpath": {"type": "string", "description": "Root directory to search (defaults to '.')."},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_python",
            "description": "Execute a block of Python code locally and return the standard output and errors.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Valid Python code to execute."}
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Execute a shell command locally and return stdout, stderr, and exit code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute."}
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet using DuckDuckGo to get real-time information.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "Fetch a web page by URL and extract readable text content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The HTTP/HTTPS URL to fetch."}
                },
                "required": ["url"],
            },
        },
    },
]


def get_tools_schema(allowed_tools: Optional[List[str]] = None) -> list:
    """Return tool schemas filtered by allowed_tools, or all schemas if None."""
    if allowed_tools is None:
        return CORE_TOOLS_SCHEMA
    allowed = set(allowed_tools)
    return [
        schema
        for schema in CORE_TOOLS_SCHEMA
        if schema["function"]["name"] in allowed
    ]
