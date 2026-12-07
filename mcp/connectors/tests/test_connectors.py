from __future__ import annotations

import pytest

from fungo_mcp import fetch as fetch_mod


@pytest.fixture
def notes(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTES_DIR", str(tmp_path))
    import importlib

    from fungo_mcp import notes as n
    importlib.reload(n)
    (tmp_path / "idea.md").write_text("buy milk")
    return n, tmp_path


def test_notes_write_only_in_fungo_folder(notes):
    n, root = notes
    assert n.write_note("a.md", "hi") == {"written": "Fungo/a.md"}
    assert (root / "Fungo" / "a.md").exists()
    with pytest.raises(ValueError):
        n._safe("idea.md", write=True)
    with pytest.raises(ValueError):
        n._safe("../escape.md")
    with pytest.raises(ValueError):
        n.write_note("Fungo/../idea.md", "overwrite")
    assert (root / "idea.md").read_text() == "buy milk"


def test_notes_search(notes):
    n, _ = notes
    assert n.search_notes("milk")[0]["path"] == "idea.md"


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://10.0.0.5/", "http://192.168.1.1/",
    "http://169.254.169.254/latest/meta-data", "http://100.97.139.83/", "http://[::1]/",
    "http://gatekeeper:8100/", "http://core:8200/", "file:///etc/passwd", "ftp://example.com/",
])
def test_fetch_blocks_internal_targets(url):
    with pytest.raises(ValueError):
        fetch_mod.check_url(url)


def test_fetch_html_to_text_drops_scripts_and_hidden_head():
    html = "<html><head><title>t</title></head><body><p>Hello</p><script>evil()</script></body></html>"
    out = fetch_mod.html_to_text(html)
    assert "Hello" in out and "evil" not in out


def test_http_client_does_not_log_urls():
    import logging

    from fungo_mcp import common  # noqa: F401

    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
