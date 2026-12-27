"""M18 gate: the questions and the line notes in the file view (PLAN section 7, M18). M38 removed the file map and
moved the questions to a Questions tab of their own.

Questions are answered by picking choices or by putting a workflow's steps in order; the server checks both at once
(user, 2026-12-09: no typed answers, no checker agent).
"""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from helpers import NOTES, login, run_cli, scrollbar_flashes, watch_frames

pytestmark = pytest.mark.ai_generated

REVIEW = f"{NOTES}/004-maven-tests.review.json"
ANSWERS = ".change-review/answers/work-004.json"


def _review_data(project: Path) -> dict:
    return json.loads((project / REVIEW).read_text())


def _write_review(project: Path, data: dict) -> None:
    (project / REVIEW).write_text(json.dumps(data, indent=2))


def _pick(client: TestClient, n: int, picked: list[int]):
    return client.post(f"/api/questions/{n}/answer", json={"picked": picked})


def _order(client: TestClient, n: int, order: list[int]):
    return client.post(f"/api/questions/{n}/answer", json={"order": order})


WORKFLOW = 6  # the sample's workflow question: list_tests(folder)'s four steps


def _right_order(client: TestClient, project: Path) -> list[int]:
    """The shown steps' places, in the right order: what a person who knows the code sends."""
    shown = client.get("/api/questions").json()[WORKFLOW - 1]["workflow"]
    right = _review_data(project)["questions"][WORKFLOW - 1]["workflow"]
    return [shown.index(one) for one in right]


# A18.6
def test_old_review_without_questions(client: TestClient, project: Path) -> None:
    data = _review_data(project)
    del data["questions"]
    del data["line_notes"]
    _write_review(project, data)
    login(client)

    questions = client.get("/api/questions")
    file = client.get("/api/files/content", params={"path": "src/app/maven.py"})

    assert questions.status_code == 200
    assert questions.json() == []
    assert file.json()["line_notes"] == []


def _check_line(project: Path, change) -> tuple[int, str]:
    data = _review_data(project)
    change(data)
    _write_review(project, data)
    result = run_cli(project, ["check", "004"])
    return result.returncode, result.stdout + result.stderr


# A18.7
def test_check_question_refusals(project: Path) -> None:
    def other_file(data: dict) -> None:
        data["questions"][1]["file"] = "src/app/other.py"

    def past_end(data: dict) -> None:
        data["questions"][0]["lines"] = [11, 40]

    def eleven(data: dict) -> None:
        data["questions"] = [data["questions"][0]] * 11

    def note_past_end(data: dict) -> None:
        data["line_notes"].append({"file": "src/app/maven.py", "line": 20, "note": "x"})

    def two_notes(data: dict) -> None:
        data["line_notes"].append({"file": "src/app/maven.py", "line": 13, "note": "again"})

    def one_choice(data: dict) -> None:
        data["questions"][2]["choices"] = ["only this"]
        data["questions"][2]["correct"] = [0]

    def correct_past_choices(data: dict) -> None:
        data["questions"][2]["correct"] = [4]

    def two_right_for_one(data: dict) -> None:
        data["questions"][2]["correct"] = [0, 1]

    def correct_without_choices(data: dict) -> None:
        data["questions"][5]["correct"] = [0]

    def typed(data: dict) -> None:
        del data["questions"][0]["choices"]

    def both(data: dict) -> None:
        data["questions"][5]["choices"] = ["a", "b"]

    def short_workflow(data: dict) -> None:
        data["questions"][5]["workflow"] = ["a", "b"]

    def same_step_twice(data: dict) -> None:
        data["questions"][5]["workflow"] = ["a", "b", "a"]

    cases = [
        (other_file, "question 2: no file src/app/other.py"),
        (past_end, "question 1: lines 11-40 are past the end of src/app/maven.py (14 lines)"),
        (eleven, "11 questions, at most 10"),
        (note_past_end, "line note src/app/maven.py:20: past the end (14 lines)"),
        (two_notes, "line note src/app/maven.py:13: two notes on one line"),
        (one_choice, "question 3: 1 choices, need 2-6"),
        (correct_past_choices, "question 3: correct 4 is not a choice (they go 0-3)"),
        (two_right_for_one, 'question 3: pick "one" but 2 correct; use pick "many"'),
        (correct_without_choices, "question 6: correct is set but there are no choices"),
        (typed, "question 1: no choices and no workflow; give it one of them (typed answers are gone)"),
        (both, "question 6: both choices and workflow; give it one of them"),
        (short_workflow, "question 6: 2 workflow steps, need 3-8"),
        (same_step_twice, "question 6: two workflow steps have the same text"),
    ]
    original = (project / REVIEW).read_text()
    for change, line in cases:
        (project / REVIEW).write_text(original)

        code, output = _check_line(project, change)

        assert code == 1, output
        assert line in output.splitlines(), output


# A18.8
def test_check_with_and_without_questions(project: Path) -> None:
    sample = run_cli(project, ["check", "004"])

    code, output = _check_line(project, lambda data: data.pop("questions"))

    assert sample.returncode == 0, sample.stdout + sample.stderr
    assert "OK, 6 questions, 13 line notes" in sample.stdout
    assert "no questions" not in sample.stdout
    assert code == 0, output
    assert "warning: no questions: the Diagram tab will have none" in output
    assert "OK, 0 questions, 13 line notes" in output


# A18.9
def test_schema_and_rules_have_questions(tmp_path: Path) -> None:
    folder = tmp_path / "fresh"
    folder.mkdir()

    schema = run_cli(folder, ["schema"])
    init = run_cli(folder, ["init"])

    assert schema.returncode == 0
    assert "questions" in json.loads(schema.stdout)["properties"]
    assert "line_notes" in json.loads(schema.stdout)["properties"]
    assert init.returncode == 0, init.stderr
    for rules_file in ["CHANGE_REVIEW.md", ".claude/skills/change-review/SKILL.md"]:  # M22: moved out of AGENTS.md
        rules = (folder / rules_file).read_text()
        for kind in ["trace", "why", "what_if", "test", "language", "system_design"]:
            assert f"`{kind}`" in rules, (rules_file, kind)
        assert "at most 8 questions" in rules  # M31: at most 8 per feature's part (was "never more than 10")
        assert "line_notes" in rules


# A18.14
def test_answer_refusals(client: TestClient, project: Path) -> None:
    login(client)

    zero = _pick(client, 0, [0])
    too_far = _pick(client, 99, [0])

    assert zero.status_code == 404
    assert too_far.status_code == 404
    assert not (project / ANSWERS).exists()


# A18.16
def test_answer_dropped_when_question_changes(client: TestClient, project: Path) -> None:
    login(client)
    _pick(client, 1, [0])
    assert client.get("/api/questions").json()[0]["last"] is not None
    data = _review_data(project)
    data["questions"][0]["question"] = "A folder has only ATest.java. What does list_tests(folder) return?"
    _write_review(project, data)

    questions = client.get("/api/questions").json()

    assert questions[0]["last"] is None


# user, 2026-12-09: most questions are picked, not typed; the page checks them without the agent
def test_answer_by_picking(client: TestClient, project: Path) -> None:
    (project / "change-review.toml").write_text('[chat]\ncommand = ["no-such-agent", "{prompt}"]\n')  # never started
    login(client)

    wrong = _pick(client, 3, [0])
    right = _pick(client, 3, [1])
    many_wrong = _pick(client, 5, [0])
    many_right = _pick(client, 5, [1, 0])

    assert wrong.status_code == 200, wrong.text
    assert wrong.json()["right"] is False
    assert wrong.json()["picked"] == [0]
    assert wrong.json()["why"] == "nothing: both give the file's name"
    assert wrong.json()["answer"].startswith("The names keep .java")
    assert right.json()["right"] is True
    assert right.json()["answer"] is None
    assert right.json()["text"] == 'The names keep ".java", so test_list_tests_sorted fails'
    assert many_wrong.json()["right"] is False
    assert many_wrong.json()["correct"] == [0, 1]  # after the answer, so each choice can turn green or red
    assert many_right.json()["right"] is True
    assert many_right.json()["picked"] == [0, 1]
    questions = client.get("/api/questions").json()
    assert questions[2]["choices"][1] == 'The names keep ".java", so test_list_tests_sorted fails'
    assert questions[2]["pick"] == "one"
    assert questions[4]["pick"] == "many"
    assert questions[WORKFLOW - 1]["choices"] == []
    assert questions[2]["last"]["picked"] == [1]
    assert "correct" not in questions[2]
    saved = json.loads((project / ANSWERS).read_text())
    assert saved["5"]["answer"]["right"] is True


def test_answer_by_picking_refusals(client: TestClient, project: Path) -> None:
    login(client)

    nothing = _pick(client, 3, [])
    not_a_choice = _pick(client, 3, [7])
    two_for_one = _pick(client, 3, [0, 1])

    assert nothing.status_code == 422
    assert not_a_choice.status_code == 422
    assert not_a_choice.json()["detail"] == "No choice 7: this question has 4"
    assert two_for_one.status_code == 422
    assert two_for_one.json()["detail"] == "This question takes one choice"
    assert not (project / ANSWERS).exists()


# user, 2026-12-09: "order the steps": the page gets them shuffled, the server compares with the AI's order
def test_answer_by_order(client: TestClient, project: Path) -> None:
    (project / "change-review.toml").write_text('[chat]\ncommand = ["no-such-agent", "{prompt}"]\n')  # never started
    login(client)
    first = client.get("/api/questions").json()[WORKFLOW - 1]
    again = client.get("/api/questions").json()[WORKFLOW - 1]
    right_steps = _review_data(project)["questions"][WORKFLOW - 1]["workflow"]
    right = _right_order(client, project)

    as_shown = _order(client, WORKFLOW, [0, 1, 2, 3])
    in_order = _order(client, WORKFLOW, right)

    assert first["workflow"] == again["workflow"]  # the same shuffle every time
    assert sorted(first["workflow"]) == sorted(right_steps)
    assert first["workflow"] != right_steps  # never shown already in order
    assert first["choices"] == []
    assert as_shown.status_code == 200, as_shown.text
    assert as_shown.json()["right"] is False
    assert as_shown.json()["why"].startswith("sorting each name as it is added")
    assert as_shown.json()["answer"].startswith("Start with an empty list")
    assert in_order.json()["right"] is True
    assert in_order.json()["order"] == right
    assert in_order.json()["text"] == " → ".join(right_steps)
    assert client.get("/api/questions").json()[WORKFLOW - 1]["last"]["order"] == right


def test_answer_by_order_refusals(client: TestClient, project: Path) -> None:
    login(client)

    nothing = _order(client, WORKFLOW, [])
    missing = _order(client, WORKFLOW, [0, 1, 2])
    twice = _order(client, WORKFLOW, [0, 1, 2, 2])

    assert nothing.status_code == 422
    assert nothing.json()["detail"] == "Put the steps in order first."
    assert missing.status_code == 422
    assert missing.json()["detail"] == "Give every step once: places 0-3, got [0, 1, 2]"
    assert twice.status_code == 422
    assert not (project / ANSWERS).exists()


# A18.17
def test_file_view_has_line_notes(client: TestClient) -> None:
    login(client)

    maven = client.get("/api/files/content", params={"path": "src/app/maven.py"}).json()
    existing = client.get("/api/files/content", params={"path": "tests/test_existing.py"}).json()

    assert [note["line"] for note in maven["line_notes"]] == [6, 7, 8, 12, 13, 14]
    assert maven["line_notes"][4]["note"].startswith("**path.stem** is the file name")
    assert existing["line_notes"] == []


def _diagram(page: Page, live_server: str) -> None:
    """The questions (M38: on the Questions tab, no longer on the Diagram tab)."""
    page.goto(live_server)
    page.get_by_role("tab", name="Questions").click()


def _question(page: Page, index: int):
    return page.get_by_role("article").nth(index)


def _base_question(page: Page):
    """Question 5, the "pick many" one on src/app/base.py (M38: every question shows, no file to pick)."""
    return page.get_by_role("article", name="Question 5")


def _verdict(card, verdict: str):
    """Round 7: the picked choice (or a workflow's list) turned green ("right") or red ("wrong")."""
    return card.locator(f"[data-verdict='{verdict}']")


# A18.20
@pytest.mark.e2e
def test_e2e_answer_wrong_then_lines(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    first = _question(page, 0)
    expect(first.get_by_role("button", name="Check")).to_be_disabled()
    first.get_by_role("radio", name='["BTest", "ATest"]', exact=True).check()

    first.get_by_role("button", name="Check").click()

    expect(first.get_by_role("status")).to_have_text("Not right")
    wrong = _verdict(first, "wrong")
    expect(wrong).to_contain_text('["BTest", "ATest"]')  # the Why sits inside the picked choice (round 7)
    expect(wrong.get_by_text("Why", exact=True)).to_be_visible()
    expect(wrong).to_contain_text("the order rglob finds them in")
    expect(wrong.get_by_text("Answer", exact=True)).to_be_visible()
    first.get_by_role("link", name="maven.py:11-14").click()
    view = page.get_by_role("region", name="File")
    expect(view.get_by_role("heading", name="src/app/maven.py")).to_be_visible()
    for line in range(11, 15):
        expect(view.locator(f"[data-line='{line}']")).to_have_attribute("data-mark", "true")
    expect(view.locator("[data-line='10']")).not_to_have_attribute("data-mark", "true")
    expect(view.locator("[data-line='11']")).to_be_in_viewport()
    # user, 2026-12-09: the code opens beside the questions (M38: on the Questions tab, on their left)
    expect(first).to_be_visible()
    code_box = view.bounding_box()
    question_box = first.bounding_box()
    assert code_box is not None
    assert question_box is not None
    assert code_box["x"] + code_box["width"] <= question_box["x"]
    page.get_by_role("button", name="Close the code").click()
    expect(view).to_have_count(0)


# user, 2026-12-09: most questions are picked from choices, checked at once
@pytest.mark.e2e
def test_e2e_answer_by_picking(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    third = _question(page, 2)
    expect(third.get_by_role("button", name="Check")).to_be_disabled()

    third.get_by_role("radio", name="Nothing: path.name and path.stem give the same text").check()
    third.get_by_role("button", name="Check").click()
    expect(third.get_by_role("status")).to_have_text("Not right")
    third.get_by_role("radio", name='The names keep ".java", so test_list_tests_sorted fails').check()
    third.get_by_role("button", name="Check").click()

    expect(third.get_by_role("status")).to_have_text("Right")
    expect(_verdict(third, "right").get_by_text("Why", exact=True)).to_be_visible()
    page.reload()
    page.get_by_role("tab", name="Questions").click()
    expect(
        _question(page, 2).get_by_role("radio", name='The names keep ".java", so test_list_tests_sorted fails')
    ).to_be_checked()
    expect(page.get_by_text("Pick all that are true")).to_be_visible()
    expect(_base_question(page).get_by_role("checkbox")).to_have_count(4)


# user, 2026-12-09: "pick many" has one Why for the whole set, so it shows once, under the list, not in a choice
@pytest.mark.e2e
def test_e2e_pick_many_why_under_the_list(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    card = _base_question(page)
    card.get_by_role("checkbox", name="Its fields can't be set after it's made").check()
    card.get_by_role("checkbox", name="It can be used as a dict key or in a set").check()

    card.get_by_role("button", name="Check").click()

    expect(card.get_by_role("status")).to_have_text("Right")
    expect(_verdict(card, "right")).to_have_count(2)
    expect(card.get_by_text("Why", exact=True)).to_be_visible()
    expect(card.get_by_role("group", name="Choices").get_by_text("Why", exact=True)).to_have_count(0)


# user, 2026-12-09: each choice shows its own color: picked right green, picked wrong red, right but not picked dashed
@pytest.mark.e2e
def test_e2e_pick_many_colors_each_choice(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    card = _base_question(page)
    card.get_by_role("checkbox", name="Its fields can't be set after it's made").check()
    card.get_by_role("checkbox", name="Its fields become private").check()

    card.get_by_role("button", name="Check").click()

    expect(card.get_by_role("status")).to_have_text("Not right")
    expect(_verdict(card, "right")).to_have_text("Its fields can't be set after it's made")
    expect(_verdict(card, "wrong")).to_have_text("Its fields become private")
    expect(_verdict(card, "missed")).to_have_text("It can be used as a dict key or in a set")
    card.get_by_role("checkbox", name="Its fields become private").uncheck()
    expect(card.locator("[data-verdict]")).to_have_count(0)  # picking again: no colors until the next Check


# A18.21
@pytest.mark.e2e
def test_e2e_answer_right_counts_and_stays(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    second = _question(page, 1)
    second.get_by_role("radio", name="Every Maven project has a pom.xml").check()

    second.get_by_role("button", name="Check").click()

    expect(second.get_by_role("status")).to_have_text("Right")
    right = _verdict(second, "right")
    expect(right).to_contain_text("Every Maven project has a pom.xml")
    expect(right.get_by_text("Why", exact=True)).to_be_visible()
    page.reload()
    page.get_by_role("tab", name="Questions").click()
    expect(_question(page, 1).get_by_role("status")).to_have_text("Right")


def _place_of(steps, text: str) -> int:
    """Where the step with this text stands now, from 0."""
    items = steps.get_by_role("listitem").all()
    for place, item in enumerate(items):
        if text in item.inner_text():
            return place
    raise AssertionError(f"no step {text!r}")


# user, 2026-12-09: "order the steps": shuffled steps, moved with up/down (or dragged), checked by the server
@pytest.mark.e2e
def test_e2e_answer_by_order(page: Page, live_server: str, project: Path) -> None:
    right = _review_data(project)["questions"][WORKFLOW - 1]["workflow"]
    _diagram(page, live_server)
    card = page.get_by_role("article").filter(has=page.get_by_role("list", name="Steps"))
    steps = card.get_by_role("list", name="Steps")
    expect(steps.get_by_role("listitem")).to_have_count(4)
    expect(steps.get_by_role("listitem").first.get_by_role("button", name="Move up")).to_be_disabled()
    card.get_by_role("button", name="Check").click()  # as shown: never already right
    expect(card.get_by_role("status")).to_have_text("Not right")
    expect(steps).to_have_attribute("data-verdict", "wrong")  # round 7: a red edge on the list
    expect(card.get_by_text("Why", exact=True)).to_be_visible()  # under the list

    for place, text in enumerate(right):  # move each step up to its place, with the buttons only
        item = steps.get_by_role("listitem").filter(has_text=text)
        for _ in range(_place_of(steps, text) - place):
            item.get_by_role("button", name="Move up").click()
        expect(steps.get_by_role("listitem").nth(place)).to_contain_text(text)
    card.get_by_role("button", name="Check").click()

    expect(card.get_by_role("status")).to_have_text("Right")
    expect(steps).to_have_attribute("data-verdict", "right")
    page.reload()
    page.get_by_role("tab", name="Questions").click()
    steps = page.get_by_role("list", name="Steps")
    expect(steps.get_by_role("listitem").first).to_contain_text(right[0])
    expect(steps.get_by_role("listitem").last).to_contain_text(right[-1])


# user, 2026-12-09: the questions scroll on their own, full height; the code <-> no code switch slides
@pytest.mark.e2e
def test_e2e_questions_scroll_alone(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    questions = page.get_by_role("region", name="Questions")
    expect(questions.get_by_role("article")).to_have_count(6)
    # The tab rises in (--reveal): measure where it ends, not halfway.
    page.evaluate("() => Promise.all(document.getAnimations().map((animation) => animation.finished))")
    viewport = page.viewport_size
    box = questions.bounding_box()
    assert viewport is not None
    assert box is not None
    assert box["y"] + box["height"] <= viewport["height"]  # not cut off at the bottom
    assert questions.evaluate("(el) => el.scrollHeight > el.clientHeight")  # 6 questions: more than fits

    questions.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")

    expect(questions.get_by_role("article").last).to_be_in_viewport()
    after = questions.bounding_box()
    assert after is not None
    assert after["y"] == box["y"]
    grid = questions.locator("xpath=..")
    assert "grid-template-columns" in grid.evaluate("(el) => getComputedStyle(el).transitionProperty")


# A18.22
@pytest.mark.e2e
def test_e2e_no_questions(page: Page, live_server: str, project: Path) -> None:
    data = _review_data(project)
    del data["questions"]
    _write_review(project, data)

    _diagram(page, live_server)

    expect(page.get_by_text("No questions for this change.")).to_be_visible()


def _open_file(page: Page, path: str) -> None:
    nav = page.get_by_role("navigation", name="Project files")
    for folder in path.split("/")[:-1]:  # folders start closed
        button = nav.get_by_role("button", name=folder, exact=True)
        expect(button).to_be_visible()
        if button.get_attribute("aria-expanded") == "false":
            button.click()
    nav.get_by_role("button", name=path.split("/")[-1], exact=True).click()
    expect(page.get_by_role("region", name="File").get_by_role("heading", name=path)).to_be_visible()


# A18.23 (round 6): a line with a note gets a dot; hover, click or focus opens the note (above the dot, round 7)
@pytest.mark.e2e
def test_e2e_explain_lines(page: Page, live_server: str) -> None:
    page.goto(live_server)
    _open_file(page, "src/app/maven.py")
    view = page.get_by_role("region", name="File")
    dot = view.get_by_role("button", name="Explain line 13")
    note = page.get_by_role("tooltip").filter(has_text="path.stem")
    expect(view.get_by_role("button", name=re.compile(r"^Explain line \d+$"))).to_have_count(6)
    expect(view.get_by_role("button", name="Explain lines")).to_have_count(0)
    dot_box = dot.bounding_box()
    row_box = view.locator("[data-line='13']").bounding_box()
    assert dot_box is not None
    assert row_box is not None
    assert row_box["y"] <= dot_box["y"] <= row_box["y"] + row_box["height"]
    expect(note).to_be_hidden()

    dot.hover()
    expect(note).to_be_visible()  # after the hover delay
    note_box = note.bounding_box()
    dot_box = dot.bounding_box()
    assert note_box is not None
    assert dot_box is not None
    assert note_box["y"] + note_box["height"] <= dot_box["y"]  # round 7: above the dot, the next lines stay readable
    page.keyboard.press("Escape")
    expect(note).to_be_hidden()
    dot.click()
    page.mouse.move(0, 0)
    expect(note).to_be_visible()  # a click keeps it open
    page.keyboard.press("Escape")
    expect(note).to_be_hidden()
    view.get_by_role("button", name="Explain line 12").focus()
    expect(page.get_by_role("tooltip").filter(has_text="rglob")).to_be_visible()

    _open_file(page, "tests/test_existing.py")
    expect(
        page.get_by_role("region", name="File").get_by_role("heading", name="tests/test_existing.py")
    ).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^Explain line"))).to_have_count(0)


# A18.28 (user, 2026-12-09, round 7): Tests -> Diagram shows no scrollbar for a moment (M38: the Questions tab)
@pytest.mark.e2e
def test_e2e_diagram_tab_no_scroll_flash(page: Page, live_server: str) -> None:
    page.goto(live_server)
    expect(page.get_by_role("tab", name="Changes · 4")).to_have_attribute("aria-selected", "true")
    page.get_by_role("tab", name="Questions").click()
    expect(page.get_by_role("region", name="Questions")).to_be_visible()
    page.get_by_role("tab", name="Changes · 4").click()
    page.wait_for_timeout(400)

    frames = watch_frames(page, lambda: page.get_by_role("tab", name="Questions").click())

    assert scrollbar_flashes(frames) == []
    assert "Questions (y)" in frames[-1]["overflowing"]  # the questions scroll on their own ...
    frame = page.get_by_role("region", name="Questions").locator("xpath=../..")
    assert frame.evaluate("el => el.scrollHeight <= el.clientHeight")  # ... and nothing else scrolls the tab


# A18.29 (user, 2026-12-09, round 7): picking again after a Check hides the verdict and the Why, until the next Check
@pytest.mark.e2e
def test_e2e_change_answer_hides_why(page: Page, live_server: str) -> None:
    _diagram(page, live_server)
    first = _question(page, 0)
    first.get_by_role("radio", name='["BTest", "ATest"]', exact=True).check()
    first.get_by_role("button", name="Check").click()
    expect(_verdict(first, "wrong").get_by_text("Why", exact=True)).to_be_visible()

    first.get_by_role("radio", name='["ATest", "BTest"]', exact=True).check()

    expect(first.locator("[data-verdict]")).to_have_count(0)  # blue again, no green or red
    expect(first.get_by_text("Why", exact=True)).to_be_hidden()  # slid shut
    expect(first.get_by_role("status")).to_have_text("")
    first.get_by_role("button", name="Check").click()
    right = _verdict(first, "right")
    expect(right).to_contain_text('["ATest", "BTest"]')
    expect(right.get_by_text("Why", exact=True)).to_be_visible()  # the Why moved to the new pick
