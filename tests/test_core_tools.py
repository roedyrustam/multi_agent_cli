import os
from unittest.mock import MagicMock, patch
from tools.core_tools import (
    read_file,
    write_file,
    edit_file,
    list_directory,
    search_files,
    execute_python,
    run_shell,
    fetch_url,
    get_tools_schema,
    CORE_TOOLS_SCHEMA,
)


def test_write_and_read_file_bare_and_nested(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    # Bare filename (previously failed on os.makedirs(""))
    res = write_file("bare.txt", "hello bare")
    assert "successfully" in res
    assert read_file("bare.txt") == "hello bare"

    # Nested path
    nested = tmp_path / "a" / "b" / "nested.txt"
    res2 = write_file(str(nested), "hello nested")
    assert "successfully" in res2
    assert read_file(str(nested)) == "hello nested"


def test_read_file_missing(tmp_path):
    res = read_file(str(tmp_path / "nope.txt"))
    assert "Error reading file" in res


def test_edit_file(tmp_path):
    target = tmp_path / "sample.py"
    target.write_text("x = 1\ny = 2\n", encoding="utf-8")

    res = edit_file(str(target), "y = 2", "y = 42")
    assert "updated successfully" in res
    assert target.read_text(encoding="utf-8") == "x = 1\ny = 42\n"

    missing_txt = edit_file(str(target), "z = 99", "z = 0")
    assert "not found" in missing_txt

    missing_file = edit_file(str(tmp_path / "missing.py"), "a", "b")
    assert "not found" in missing_file


def test_list_directory(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "file.txt").write_text("hi", encoding="utf-8")

    listing = list_directory(str(tmp_path))
    assert "[DIR]  sub" in listing
    assert "[FILE] file.txt" in listing


def test_execute_python_clean_temp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = execute_python("print(2 + 3)")
    assert "5" in out
    assert not os.path.exists(tmp_path / ".temp_script.py")


def test_run_shell():
    out = run_shell("echo hello_shell")
    assert "hello_shell" in out
    assert "Exit code: 0" in out


def test_get_tools_schema_filtering():
    all_tools = get_tools_schema(None)
    assert len(all_tools) == len(CORE_TOOLS_SCHEMA)

    filtered = get_tools_schema(["read_file", "web_search"])
    names = [t["function"]["name"] for t in filtered]
    assert names == ["read_file", "web_search"]


def test_search_files(tmp_path):
    (tmp_path / "a.py").write_text("def hello_world():\n    return 42\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("nothing here\n", encoding="utf-8")

    res = search_files("hello_world", str(tmp_path))
    assert "a.py:1:" in res
    assert "b.txt" not in res


def test_fetch_url_mocked():
    fake_html = b"<html><head><style>body{}</style></head><body><h1>Title</h1><p>Hello &amp; welcome</p><script>x=1</script></body></html>"
    fake_resp = MagicMock()
    fake_resp.read.return_value = fake_html
    fake_resp.__enter__.return_value = fake_resp

    with patch("urllib.request.urlopen", return_value=fake_resp):
        text = fetch_url("https://example.com")

    assert "Title" in text
    assert "Hello & welcome" in text
    assert "x=1" not in text
    assert "Error" in fetch_url("ftp://invalid.local")
