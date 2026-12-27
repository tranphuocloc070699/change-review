"""M31 gate: questions that teach the change, one part per feature (PLAN section 7, M31).

A review file's questions may name a `feature`: the page shows one part per feature, with a takeaway (`So: …`) after
each answer and a summary when a part is done. `check` limits a part to 8 questions and warns about a missing goal
question, a changed file with no question, and too many features. A31.1-A31.3 and A31.6 run without a browser.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from change_review.actions.notes import _prompt
from change_review.actions.sources import open_work
from helpers import NOTES, login, run_cli

pytestmark = pytest.mark.ai_generated
e2e = pytest.mark.e2e

REVIEW = f"{NOTES}/004-maven-tests.review.json"
FIND = "Find a Maven project's tests"
CHECK = "Check the adapter"
GOAL = {
    "kind": "goal",
    "file": "src/app/maven.py",
    "lines": [11, 14],
    "question": "What can the app do now that it couldn't before?",
    "answer": "List the tests of a Maven project.",
    "common_mistake": "Run the tests: this change only finds them.",
    "choices": ["List the tests of a Maven project", "Run the tests of a Maven project", "Build a Maven project"],
    "correct": [0],
    "takeaway": "So: the app can now list a Maven project's tests.",
}
GOAL_CHECK = {
    **GOAL,
    "file": "tests/test_maven.py",
    "lines": [1, 1],
    "question": "What do the new tests make sure of?",
    "answer": "That the adapter finds a Maven project's tests, sorted.",
    "common_mistake": "That Maven runs: the tests never call it.",
    "choices": ["The adapter finds the tests, sorted", "Maven runs", "The tests run in parallel"],
    "takeaway": "So: the new tests guard the sorted list.",
}


def _data(project: Path) -> dict:
    return json.loads((project / REVIEW).read_text())


def _write(project: Path, data: dict) -> None:
    (project / REVIEW).write_text(json.dumps(data, indent=2))


def _with_parts(project: Path) -> dict:
    """The sample's 6 questions in two parts, each led by a goal question: 1, 2, 3, 6 find tests; 4, 5 check them."""
    data = _data(project)
    questions = data["questions"]
    find = [dict(GOAL), questions[0], questions[1], questions[2], questions[5]]
    check = [dict(GOAL_CHECK), questions[3], questions[4]]
    for question in find:
        question["feature"] = FIND
    for question in check:
        question["feature"] = CHECK
    for n, question in enumerate(find + check, start=1):
        question.setdefault("takeaway", f"So: takeaway {n}.")
    data["questions"] = find + check
    return data


def _check(project: Path, data: dict) -> tuple[int, list[str]]:
    _write(project, data)
    result = run_cli(project, ["check", "004"])
    return result.returncode, (result.stdout + result.stderr).splitlines()


# A31.1
def test_feature_and_takeaway_are_optional(client: TestClient, project: Path) -> None:
    login(client)
    plain = client.get("/api/questions").json()

    _write(project, _with_parts(project))
    parts = client.get("/api/questions").json()
    answer = client.post("/api/questions/1/answer", json={"picked": [0]}).json()
    again = client.get("/api/questions").json()

    assert [question["feature"] for question in plain] == [None] * 6
    assert len(parts) == 8
    assert parts[0]["feature"] == FIND
    assert parts[6]["feature"] == CHECK
    assert "takeaway" not in parts[0]  # it would give the answer away before you answer
    assert answer["takeaway"] == "So: the app can now list a Maven project's tests."
    assert again[0]["last"]["takeaway"] == "So: the app can now list a Maven project's tests."


# A31.2
def test_check_part_limits(project: Path) -> None:
    nine = _data(project)
    first = nine["questions"][0]
    nine["questions"] = [{**first, "feature": "A"}] * 9
    twelve = _data(project)
    twelve["questions"] = [{**first, "feature": "A"}] * 6 + [{**first, "feature": "B"}] * 6

    nine_code, nine_lines = _check(project, nine)
    twelve_code, twelve_lines = _check(project, twelve)

    assert nine_code == 1, nine_lines
    assert 'part "A": 9 questions, at most 8' in nine_lines
    assert twelve_code == 0, twelve_lines


# A31.3
def test_check_warns_goal_coverage_features(project: Path) -> None:
    good = _with_parts(project)
    no_goal = _with_parts(project)
    no_goal["questions"] = no_goal["questions"][1:]
    four = _with_parts(project)
    for n, question in enumerate(four["questions"]):
        question["feature"] = f"F{n % 4}"
    half = _with_parts(project)
    del half["questions"][6]["feature"]

    good_code, good_lines = _check(project, good)
    no_goal_code, no_goal_lines = _check(project, no_goal)
    four_code, four_lines = _check(project, four)
    half_code, half_lines = _check(project, half)

    assert good_code == 0, good_lines
    assert "warning: src/app/__init__.py has no question" in good_lines  # it has `ADAPTERS = [...]`: logic
    assert not any("goal question" in line for line in good_lines), good_lines
    assert no_goal_code == 0, no_goal_lines
    assert f'warning: part "{FIND}": put the goal question first' in no_goal_lines
    assert four_code == 0, four_lines
    assert "warning: 4 features in one photo: consider splitting it" in four_lines
    assert half_code == 0, half_lines
    assert 'warning: question 7 has no feature: it goes in a part "Other"' in half_lines


# A31.4
@e2e
def test_e2e_parts_and_takeaways(page: Page, live_server: str, project: Path) -> None:
    data = _with_parts(project)
    _write(project, data)
    page.goto(live_server)
    page.get_by_role("tab", name="Questions").click()
    questions = page.get_by_role("region", name="Questions")
    expect(questions.get_by_role("heading", name=f"Part 1 of 2 · {FIND}")).to_be_visible()
    expect(questions.get_by_text("0 of 5 answered")).to_be_visible()
    expect(questions.get_by_role("article")).to_have_count(5)

    rights = _right_picks(data)
    for index, picks in enumerate(rights[:5]):
        _answer(questions.get_by_role("article").nth(index), picks)
        if index == 0:
            card = questions.get_by_role("article").nth(0)
            expect(card.get_by_text("So: the app can now list a Maven project's tests.")).to_be_visible()

    expect(questions.get_by_text("5 of 5 answered")).to_be_visible()
    summary = questions.get_by_role("region", name="What this feature does")
    expect(summary.get_by_role("listitem")).to_have_text(
        [
            "So: the app can now list a Maven project's tests.",
            "So: takeaway 2.",
            "So: takeaway 3.",
            "So: takeaway 4.",
            "So: takeaway 5.",
        ]
    )
    questions.get_by_role("button", name="Next part").click()
    expect(questions.get_by_role("heading", name=f"Part 2 of 2 · {CHECK}")).to_be_visible()
    expect(questions.get_by_role("article")).to_have_count(3)


def _right_picks(data: dict) -> list[list[int] | None]:
    """Per question, the right choices; None for a workflow question (checked in the order shown)."""
    picks: list[list[int] | None] = []
    for question in data["questions"]:
        picks.append(None if question.get("workflow") else question["correct"])
    return picks


def _answer(card, picks: list[int] | None) -> None:
    """Pick the right choices and Check; a workflow question is checked in the order shown (right or not)."""
    if picks is not None:
        for place in picks:
            card.locator("input").nth(place).check()
    card.get_by_role("button", name="Check").click()
    expect(card.get_by_role("status")).not_to_have_text("")


# A31.5
@e2e
def test_e2e_show_code_and_back(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.get_by_role("tab", name="Questions").click()
    second = page.get_by_role("article", name="Question 2")
    second.get_by_role("radio").nth(1).check()

    second.get_by_role("link", name="Show the code").click()

    view = page.get_by_role("region", name="File")
    expect(view.get_by_role("heading", name="src/app/maven.py")).to_be_visible()
    expect(view.locator("[data-line='7']")).to_have_attribute("data-mark", "true")
    page.get_by_role("button", name="Back to question 2").click()
    expect(second).to_be_focused()
    expect(second).to_be_in_viewport()
    expect(second.get_by_role("radio").nth(1)).to_be_checked()


# A31.6
def test_notes_prompt_asks_for_parts(project: Path) -> None:
    (project / REVIEW).unlink()
    context = open_work(project).context

    prompt = _prompt(context, ["src/app/maven.py"], "")
    fake = (Path(__file__).parent.parent / "fixtures/fake_agent.py").read_text()

    for word in ["`feature`", "`takeaway`", "`goal`", "at most 8"]:
        assert word in prompt, word
    assert '"feature"' in fake
    assert '"takeaway"' in fake
