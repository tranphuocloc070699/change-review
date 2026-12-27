"""M39 gate: the Diagram tab shows the purpose of the change (PLAN section 7, M39).

The sample change 004's flow has a before / after and a purpose on each new or changed box.
"""

import json
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from helpers import NOTES, run_cli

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


def _diagram(page: Page, live_server: str):
    page.goto(live_server)
    page.get_by_role("tab", name="Diagram").click()
    return page.get_by_role("region", name="How it flows")


# A39.1
def test_check_purpose(project: Path) -> None:
    data = _data(project)
    flow = data["flows"][0]
    flow["boxes"][1]["purpose"] = "x" * 41
    _write(project, data)
    long_code, long_output = _check(project)
    flow["boxes"][1]["purpose"] = None
    del flow["before"]
    _write(project, data)

    code, output = _check(project)

    assert long_code == 1, long_output
    assert 'flow 1: box "adapters": purpose over 40 characters' in long_output
    assert code == 0, output
    assert "warning: flow 1: no before / after: the diagram won't say why the change is made" in output
    assert 'warning: flow 1: box "adapters" is changed but has no purpose' in output


# A39.2
def test_sample_has_no_purpose_warnings(project: Path) -> None:
    code, output = _check(project)

    assert code == 0, output
    assert "before / after" not in output
    assert "no purpose" not in output


# A39.3
@e2e
def test_e2e_why_this_change(page: Page, live_server: str) -> None:
    flow = _diagram(page, live_server)

    why = flow.get_by_role("definition").filter(has_text="Maven project showed no tests")
    adapters = flow.get_by_role("button", name="2. ADAPTERS lists MavenAdapter")
    folder = flow.get_by_role("button", name="1. The app gets a project folder")

    expect(why).to_have_count(1)
    expect(flow.get_by_text("Now", exact=True)).to_be_visible()
    expect(adapters).to_contain_text("plugs Maven in")
    expect(adapters).to_have_accessible_description("plugs Maven in")
    expect(folder).not_to_contain_text("↳")
