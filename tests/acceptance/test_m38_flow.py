"""M38 gate: the Diagram tab draws how the change flows; the questions get a tab of their own (PLAN section 7, M38).

The sample change 004's review file has one flow with no feature: 6 boxes, a pom.xml decision with yes / no arrows.
"""

import importlib
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from helpers import NOTES, login, run_cli

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

REVIEW = f"{NOTES}/004-maven-tests.review.json"


def _data(project: Path) -> dict:
    return json.loads((project / REVIEW).read_text())


def _write(project: Path, data: dict) -> None:
    (project / REVIEW).write_text(json.dumps(data, indent=2))


def _check(project: Path) -> tuple[int, str]:
    result = run_cli(project, ["check", "004"])
    return result.returncode, result.stdout + result.stderr


def _box(id_: str, kind: str = "step", **more: object) -> dict:
    return {"id": id_, "kind": kind, "text": f"Box {id_}", "why": "Because.", **more}


# A38.1
def test_flows_optional_and_api(client: TestClient, project: Path) -> None:
    login(client)
    sample = client.get("/api/flows").json()
    data = _data(project)
    del data["flows"]
    _write(project, data)

    none = client.get("/api/flows")

    assert len(sample) == 1
    assert len(sample[0]["boxes"]) == 6
    labels = sorted(arrow["label"] for arrow in sample[0]["arrows"] if arrow["label"] in ("yes", "no"))
    assert labels == ["no", "yes"]
    assert sample[0]["arrows"][0]["from"] == "folder"
    assert none.status_code == 200
    assert none.json() == []


# A38.2
def test_check_flow_errors(project: Path) -> None:
    data = _data(project)
    flow = data["flows"][0]
    flow["boxes"].append(_box("walk"))
    flow["boxes"].append(_box("far", file="src/app/maven.py", lines=[40, 44]))
    flow["boxes"].append(_box("long", text="x" * 61))
    flow["arrows"].append({"from": "walk", "to": "nope"})
    big = {"boxes": [_box(f"b{i}") for i in range(16)], "arrows": []}
    data["flows"].append(big)
    _write(project, data)

    code, output = _check(project)

    assert code == 1, output
    assert 'flow 1: two boxes with the id "walk"' in output
    assert 'flow 1: box "far": lines 40-44 are past the end of src/app/maven.py (14 lines)' in output
    assert 'flow 1: box "long": text over 60 characters' in output
    assert 'flow 1: arrow 6: no box "nope"' in output
    assert "flow 2: 16 boxes, at most 15" in output


# A38.3
def test_check_flow_warnings(project: Path) -> None:
    data = _data(project)
    data["flows"][0]["feature"] = "Nobody asks"
    _write(project, data)
    named_code, named = _check(project)
    del data["flows"]
    _write(project, data)

    code, output = _check(project)

    assert named_code == 0, named
    assert 'warning: flow 1: feature "Nobody asks" has no questions' in named
    assert code == 0, output
    assert "warning: no flows: the Diagram tab will have none" in output


# A38.4
def test_map_is_gone(client: TestClient) -> None:
    login(client)

    response = client.get("/api/map")

    assert response.status_code == 404
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("change_review.core.imports")


# A38.5
def test_rules_and_schema_have_flows(tmp_path: Path) -> None:
    folder = tmp_path / "fresh"
    folder.mkdir()

    schema = run_cli(folder, ["schema"])
    init = run_cli(folder, ["init"])

    assert schema.returncode == 0
    shape = json.loads(schema.stdout)
    assert "flows" in shape["properties"]
    assert "FlowBox" in shape["$defs"]
    assert init.returncode == 0, init.stderr
    rules = (folder / "CHANGE_REVIEW.md").read_text()
    for word in ["`flows`", "`decision`", "`why`", "`change`"]:
        assert word in rules, word


def _diagram(page: Page, live_server: str):
    page.goto(live_server)
    page.get_by_role("tab", name="Diagram").click()
    return page.get_by_role("region", name="How it flows")


# A38.6
@e2e
def test_e2e_flow_drawn_top_to_bottom(page: Page, live_server: str) -> None:
    flow = _diagram(page, live_server)

    first = flow.get_by_role("button", name="1. The app gets a project folder")
    decision = flow.get_by_role("button", name="3. Is there a pom.xml?")
    walk = flow.get_by_role("button", name="5. list_tests walks src/test/java")

    expect(flow.get_by_role("button", name=re.compile(r"^\d+\. "))).to_have_count(6)
    top = first.bounding_box()
    middle = decision.bounding_box()
    low = walk.bounding_box()
    assert top is not None and middle is not None and low is not None
    assert top["y"] + top["height"] <= middle["y"]
    assert middle["y"] + middle["height"] <= low["y"]
    arrows = page.get_by_role("list", name="Arrows")
    expect(
        arrows.get_by_role("listitem").filter(has_text="Is there a pom.xml? → list_tests walks src/test/java (yes)")
    ).to_have_count(1)
    expect(page.get_by_role("region", name="Questions")).to_have_count(0)


# A38.7
@e2e
def test_e2e_box_card_and_code(page: Page, live_server: str) -> None:
    flow = _diagram(page, live_server)
    decision = flow.get_by_role("button", name="3. Is there a pom.xml?")

    decision.click()

    expect(decision).to_have_attribute("aria-pressed", "true")
    card = page.get_by_role("region", name="Box 3")
    expect(card).to_contain_text("every Maven project has one")
    expect(card).to_contain_text("src/app/maven.py:7-8")
    card.get_by_role("button", name="Show the code").click()
    view = page.get_by_role("region", name="File")
    expect(view.get_by_role("heading", name="src/app/maven.py")).to_be_visible()
    for line in (7, 8):
        expect(view.locator(f"[data-line='{line}']")).to_have_attribute("data-mark", "true")
    page.get_by_role("button", name="Back to flow").click()
    expect(page.get_by_role("region", name="How it flows")).to_be_visible()


# A38.8
@e2e
def test_e2e_flow_per_feature(page: Page, live_server: str, project: Path) -> None:
    data = _data(project)
    data["flows"][0]["feature"] = "Find Maven tests"
    second = {
        "feature": "Check the folder",
        "boxes": [_box("ask", "start"), _box("look", "decision"), _box("done", "end")],
        "arrows": [{"from": "ask", "to": "look"}, {"from": "look", "to": "done", "label": "yes"}],
    }
    data["flows"].append(second)
    _write(project, data)
    flow = _diagram(page, live_server)
    expect(flow.get_by_role("button", name="1. The app gets a project folder")).to_be_visible()

    page.get_by_role("button", name="Check the folder").click()

    expect(page.get_by_role("button", name="Check the folder")).to_have_attribute("aria-pressed", "true")
    expect(flow.get_by_role("button", name="2. Box look")).to_be_visible()
    expect(flow.get_by_role("button", name="1. The app gets a project folder")).to_have_count(0)


# A38.9
@e2e
def test_e2e_questions_tab(page: Page, live_server: str) -> None:
    page.goto(live_server)

    expect(page.get_by_role("tab")).to_have_text(["Changes · 4", "Diagram", "Questions"])
    page.get_by_role("tab", name="Questions").click()

    expect(page.get_by_role("region", name="Questions").get_by_role("article")).to_have_count(6)
    expect(page.get_by_role("region", name="How it flows")).to_have_count(0)
