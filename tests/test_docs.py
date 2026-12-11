"""The lessons must rebuild the real files: same code, same order."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
LESSONS = {
    "01-ingesta.md": ["pipeline/ingest.py"],
    "02-duckdb.md": ["pipeline/database.py", "pipeline/query.py"],
    "03-web.md": ["web/theme.py", "web/charts.py", "web/dashboard.py"],
    "04-agente.md": ["agent/tools.py", "agent/agent.py"],
    "05-chat.md": ["web/chat.py", "app.py"],
}
# Code after a "provisional" mark is thrown away later, so only its syntax is checked.
FENCE = re.compile(r"^(<!-- provisional -->\n)?```python\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def code_lines(text):
    return [line for line in text.splitlines() if line.strip()]


@pytest.mark.parametrize("lesson, files", LESSONS.items())
def test_lesson_rebuilds_the_files(lesson, files):
    text = (ROOT / "docs" / lesson).read_text(encoding="utf-8")
    final = [code for mark, code in FENCE.findall(text) if not mark]
    source = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in files)
    assert code_lines("\n".join(final)) == code_lines(source)
    for mark, code in FENCE.findall(text):
        if mark:
            compile(code, lesson, "exec")


def test_links_point_to_existing_files():
    for page in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        for link in re.findall(r"\]\((?!http)([^)#]+)\)", page.read_text(encoding="utf-8")):
            assert (page.parent / link).exists(), f"{page.name}: {link}"
