"""M12 gate: the files panel and the diff view (PLAN section 7, M12; M27: from git).

`GET /api/files` lists the project's files and marks the ones this change touches (A12.1, A12.2);
`GET /api/files/content` gives one file as a diff against HEAD or as a whole file (A12.3, A12.4), never one outside
the project (A12.5). The page shows the tree and the file (A12.6-A12.8, A12.11).
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from helpers import git, login

pytestmark = pytest.mark.ai_generated


def _files(client: TestClient) -> dict[str, dict]:
    login(client)
    answer = client.get("/api/files")
    assert answer.status_code == 200, answer.text
    return {entry["path"]: entry for entry in answer.json()["files"]}


def _lines_text(lines: list[dict], signs: str) -> str:
    kept = [line["text"] for line in lines if line["sign"] in signs]
    return "\n".join(kept)


# A12.1
def test_files_list_marks_change(client: TestClient, project: Path) -> None:
    (project / "tests/test_existing.py").unlink()

    files = _files(client)

    assert files["src/app/base.py"]["kind"] == "new"
    assert files["src/app/maven.py"]["kind"] == "new"
    assert files["src/app/__init__.py"]["kind"] == "changed"
    assert files["tests/test_maven.py"]["kind"] == "new"
    assert files["tests/test_existing.py"]["kind"] == "deleted"  # listed, so you can open its diff
    assert files["docs/pieces/README.md"]["kind"] is None
    assert client.get("/api/files").json()["touched_count"] == 5


# A12.2
def test_files_git_ignored_left_out(client: TestClient, project: Path) -> None:
    (project / "build").mkdir()
    (project / "build/out.txt").write_text("made by a tool\n")
    (project / ".gitignore").write_text((project / ".gitignore").read_text() + "build/\n")

    files = _files(client)

    assert "build/out.txt" not in files
    assert ".gitignore" in files
    assert [path for path in files if path.startswith((".git/", ".change-review"))] == []


# A12.3
def test_file_diff_changed(client: TestClient, project: Path) -> None:
    login(client)

    answer = client.get("/api/files/content", params={"path": "src/app/__init__.py"})

    assert answer.status_code == 200, answer.text
    view = answer.json()
    lines = view["lines"]
    assert view["kind"] == "changed"
    assert _lines_text(lines, " -") == git(project, "show", "HEAD:src/app/__init__.py").rstrip("\n")
    assert _lines_text(lines, " +") == (project / "src/app/__init__.py").read_text().rstrip("\n")
    assert view["added"] == len([line for line in lines if line["sign"] == "+"])
    assert view["removed"] == len([line for line in lines if line["sign"] == "-"])
    assert view["added"] > 0


# A12.4
def test_file_whole_untouched(client: TestClient, project: Path) -> None:
    login(client)

    view = client.get("/api/files/content", params={"path": "tests/test_existing.py"}).json()

    assert view["kind"] is None
    assert {line["sign"] for line in view["lines"]} == {" "}
    assert _lines_text(view["lines"], " ") == (project / "tests/test_existing.py").read_text().rstrip("\n")


# A12.5
@pytest.mark.parametrize("path", ["../secret.txt", "/etc/hosts", ".git/config", ".change-review/.gitignore"])
def test_file_outside_refused(client: TestClient, project: Path, path: str) -> None:
    (project.parent / "secret.txt").write_text("TOP-SECRET-TEXT\n")
    login(client)

    answer = client.get("/api/files/content", params={"path": path})

    assert answer.status_code == 404
    assert answer.headers["content-type"].startswith("application/problem+json")
    assert "TOP-SECRET-TEXT" not in answer.text


# A12.6
@pytest.mark.e2e
def test_e2e_files_tree_and_diff(page: Page, live_server: str) -> None:
    page.goto(live_server)
    nav = page.get_by_role("navigation", name="Project files")
    expect(nav).to_contain_text("4 files in this change")

    nav.get_by_label("Changed only").check()
    nav.get_by_role("button", name="__init__.py").click()

    expect(page.get_by_role("tab", name="__init__.py")).to_have_attribute("aria-selected", "true")
    view = page.get_by_role("region", name="File")
    expect(view.get_by_role("heading", name="src/app/__init__.py")).to_be_visible()
    expect(view.get_by_text("Changed", exact=True)).to_be_visible()
    expect(view.locator("[data-sign='+']").first).to_be_visible()
    expect(view.locator("[data-sign='-']").first).to_be_visible()
    expect(view.get_by_role("button", name="Accept: copy into the project")).to_have_count(0)


# A12.7
@pytest.mark.e2e
def test_e2e_tab_closes_file(page: Page, live_server: str) -> None:
    page.goto(live_server)
    nav = page.get_by_role("navigation", name="Project files")
    nav.get_by_label("Changed only").check()
    nav.get_by_role("button", name="base.py").click()
    expect(page.get_by_role("region", name="File")).to_be_visible()

    page.get_by_role("tab", name="Changes · 4").click()

    expect(page.get_by_role("region", name="File")).to_have_count(0)
    expect(page.get_by_role("article", name="src/app/base.py")).to_be_visible()


# A12.8
@pytest.mark.e2e
def test_e2e_resize_files(page: Page, live_server: str) -> None:
    page.goto(live_server)
    edge = page.get_by_role("separator", name="Resize the files panel")
    edge.focus()

    for _ in range(50):
        edge.press("ArrowRight")
    widest = edge.get_attribute("aria-valuenow")
    for _ in range(60):
        edge.press("ArrowLeft")
    narrowest = edge.get_attribute("aria-valuenow")

    assert widest == "640"
    assert narrowest == "200"


# A12.11 (user, 2026-12-09, round 7): the + / ~ / minus legend sits behind an icon, in a popover
@pytest.mark.e2e
def test_e2e_files_legend_popover(page: Page, live_server: str) -> None:
    page.goto(live_server)
    nav = page.get_by_role("navigation", name="Project files")
    tip = page.get_by_role("tooltip").filter(has_text="new file")
    legend = nav.get_by_role("button", name="What +, ~ and \u2212 mean")
    expect(legend).to_be_visible()
    expect(tip).to_be_hidden()

    legend.hover()
    expect(tip).to_be_visible()
    expect(tip).to_contain_text("changed file")
    expect(tip).to_contain_text("deleted file")
    page.keyboard.press("Escape")
    expect(tip).to_be_hidden()
