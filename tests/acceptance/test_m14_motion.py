"""M14 gate: motion on every action of the page (PLAN section 7, M14).

An init script (`RECORDER`) records what moves: CSS keyframes by name, CSS transitions by property, `Element.animate`
calls (motion's exits), inline styles that set a transform (motion's layout moves) and View Transitions. Each record
says where it ran as "role:name" of the nearest element a user would point at ("article:TestCase and Adapter").
"""

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.ai_generated, pytest.mark.e2e]

ACCEPT = "Accept: copy into the project"
REJECT = "Reject this change"
STEPS = ["TestCase and Adapter", "MavenAdapter", "Register the adapter"]
TESTS = ["test_detect_maven_project", "test_list_tests_sorted", "test_no_pom_is_not_maven"]

RECORDER = """
(() => {
  const records = [];
  window.__motion = records;
  // "article:TestCase and Adapter": the nearest button, link, role, article, section or heading around the node.
  function hostOf(node) {
    const element = node instanceof Element ? node : node.parentElement;
    const host = element ? element.closest("button,a,[role],article,section,h2") : null;
    if (host === null) {
      return "";
    }
    const role = host.getAttribute("role") || host.tagName.toLowerCase();
    const name = (host.getAttribute("aria-label") || host.textContent || "").trim().slice(0, 80);
    return role + ":" + name;
  }
  function push(kind, animation, target, delay) {
    const text = (target.textContent || "").trim().slice(0, 80);
    records.push({ kind, animation, host: hostOf(target), text, delay: delay || "0s" });
  }
  document.addEventListener(
    "animationstart",
    (event) => push("keyframes", event.animationName, event.target, getComputedStyle(event.target).animationDelay),
    true,
  );
  document.addEventListener("transitionrun", (event) => push("transition", event.propertyName, event.target), true);
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (keyframes, options) {
    const first = Array.isArray(keyframes) ? keyframes[0] || {} : keyframes || {};
    push("animate", Object.keys(first).join(","), this);
    return animate.call(this, keyframes, options);
  };
  new MutationObserver((changes) => {
    for (const change of changes) {
      const transform = change.target.style ? change.target.style.transform : "";
      if (transform && transform !== "none") {
        push("transform", transform, change.target);
      }
    }
  }).observe(document, { subtree: true, attributes: true, attributeFilter: ["style"] });
  const start = document.startViewTransition;
  if (start) {
    document.startViewTransition = function (...args) {
      push("view-transition", "root", document.documentElement);
      return start.apply(this, args);
    };
  }
})();
"""

MATCH = """([kind, animation, host, text]) => window.__motion.filter((r) =>
  r.kind === kind && r.animation.includes(animation) && r.host.includes(host) && r.text.includes(text))"""


def _open(page: Page, live_server: str) -> None:
    page.add_init_script(RECORDER)
    page.goto(live_server)
    expect(page.get_by_role("article", name="TestCase and Adapter")).to_be_visible()


def _clear(page: Page) -> None:
    page.evaluate("window.__motion.length = 0")


def _records(page: Page) -> list[dict[str, str]]:
    return page.evaluate("window.__motion")


def _moved(page: Page, kind: str, *, animation: str = "", host: str = "", text: str = "") -> list[dict[str, str]]:
    """Wait up to 3 s for a matching record ("" matches anything), then return all the matching ones."""
    page.wait_for_function(f"(args) => ({MATCH})(args).length > 0", arg=[kind, animation, host, text], timeout=3000)
    return page.evaluate(MATCH, [kind, animation, host, text])


def _delay_ms(record: dict[str, str]) -> float:
    delay = record["delay"]  # "0.04s" or "40ms"
    if delay.endswith("ms"):
        return float(delay.removesuffix("ms"))
    return float(delay.removesuffix("s")) * 1000


def _first_per_host(records: list[dict[str, str]], hosts: list[str]) -> list[dict[str, str]]:
    firsts = []
    for host in hosts:
        for record in records:
            if host in record["host"]:
                firsts.append(record)
                break
    return firsts


# A14.1
def test_e2e_accept_and_undo_move(page: Page, live_server: str) -> None:
    _open(page, live_server)
    card = page.get_by_role("article", name="TestCase and Adapter")

    card.get_by_role("button", name=ACCEPT).click()

    _moved(page, "keyframes", animation="pop-up", host="article:TestCase and Adapter", text="Copied to project")
    _moved(page, "transition", animation="border", host="article:TestCase and Adapter")
    _moved(page, "keyframes", animation="pop-up", host="button:Undo")
    _clear(page)
    card.get_by_role("button", name="Undo").click()
    exits = page.evaluate(MATCH, ["animate", "", "TestCase and Adapter", "Copied to project"])
    if not exits:
        exits = _moved(page, "transform", host="article:TestCase and Adapter", text="Copied to project")
    assert exits
    expect(card.get_by_text("Copied to project", exact=True)).to_have_count(0)


# A14.2
def test_e2e_reject_box_moves_cards_below(page: Page, live_server: str) -> None:
    _open(page, live_server)

    page.get_by_role("article", name="TestCase and Adapter").get_by_role("button", name=REJECT).click()

    _moved(page, "keyframes", animation="pop-up", host="article:TestCase and Adapter", text="Why? (optional)")
    _moved(page, "transform", host="article:MavenAdapter")


# A14.3
def test_e2e_tab_switch_moves(page: Page, live_server: str) -> None:
    _open(page, live_server)
    _clear(page)

    page.get_by_role("tab", name="Tests · 3").click()

    _moved(page, "transform", host="tab:Tests · 3")
    for name in TESTS:
        _moved(page, "keyframes", animation="rise", host=f"article:{name}")
    rises = _first_per_host(page.evaluate(MATCH, ["keyframes", "rise", "article:", ""]), TESTS)
    delays = [_delay_ms(record) for record in rises]
    assert delays == sorted(delays)
    assert delays[0] < delays[-1]


# A14.4
def test_e2e_open_file_moves(page: Page, live_server: str) -> None:
    _open(page, live_server)
    nav = page.get_by_role("navigation", name="Project files")
    nav.get_by_label("Changed only").check()
    _clear(page)

    nav.get_by_role("button", name="__init__.py").click()

    _moved(page, "keyframes", animation="pop-up", host="tab:__init__.py")
    _moved(page, "keyframes", animation="rise", host=":File")
    _clear(page)
    nav.get_by_role("button", name="base.py").click()
    _moved(page, "transform", host="button:base.py")


# A14.5
def test_e2e_folder_opens_moves(page: Page, live_server: str) -> None:
    _open(page, live_server)
    nav = page.get_by_role("navigation", name="Project files")
    _clear(page)

    nav.get_by_role("button", name="tests", exact=True).click()

    _moved(page, "transition", animation="transform", host="button:tests")
    names = ["test_existing.py", "test_maven.py"]
    for name in names:
        _moved(page, "keyframes", animation="drop", host=f"button:{name}")
    drops = _first_per_host(page.evaluate(MATCH, ["keyframes", "drop", "button:", ""]), names)
    delays = [_delay_ms(record) for record in drops]
    assert delays[0] < delays[1]


# A14.6
def test_e2e_theme_switch_crossfades(page: Page, live_server: str) -> None:
    page.emulate_media(color_scheme="light")
    _open(page, live_server)
    assert page.evaluate(MATCH, ["view-transition", "", "", ""]) == []

    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitemradio", name="Theme: dark").click()

    assert len(_moved(page, "view-transition")) == 1
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.get_by_role("article", name="TestCase and Adapter")).to_be_visible()
    assert page.evaluate(MATCH, ["view-transition", "", "", ""]) == []


# A14.7
def test_e2e_done_and_reopen_move(page: Page, live_server: str) -> None:
    _open(page, live_server)
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Accept all changes (3)").click()
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitem", name="Accept all tests (3)").click()
    _clear(page)

    page.get_by_role("button", name="Done, send to agent").click()

    _moved(page, "keyframes", animation="rise", host="region:Report")
    _clear(page)
    page.get_by_role("button", name="Reopen").click()
    for title in STEPS:
        _moved(page, "keyframes", animation="rise", host=f"article:{title}")


# A14.8
def test_e2e_chat_answer_moves(page: Page, live_server: str) -> None:
    _open(page, live_server)
    log = page.get_by_role("log", name="Chat messages")
    # The most times the answer was on screen at once, checked after every change to the log.
    page.evaluate(
        """() => {
          window.__mostAnswers = 0;
          const log = document.querySelector('[role="log"]');
          new MutationObserver(() => {
            const count = log.innerText.split("woke up").length - 1;
            window.__mostAnswers = Math.max(window.__mostAnswers, count);
          }).observe(log, { subtree: true, childList: true, characterData: true });
        }"""
    )
    box = page.get_by_role("textbox", name="Message")

    box.fill("sleep 1")  # the fake agent waits 1 s, then says "woke up"
    box.press("Enter")

    _moved(page, "keyframes", animation="slide-in", host="log:", text="sleep 1")
    _moved(page, "keyframes", animation="breathe", text="Thinking")
    _moved(page, "keyframes", animation="pop-up", host="log:", text="woke up")
    expect(log.get_by_text("woke up")).to_have_count(1)
    page.wait_for_timeout(500)  # the history refetch after the stream
    assert page.evaluate("window.__mostAnswers") == 1


# A14.9
def test_e2e_terminal_swap_moves(page: Page, live_server: str) -> None:
    _open(page, live_server)
    box = page.get_by_role("textbox", name="Message")

    box.fill("/terminal")
    page.get_by_role("menuitem", name="/terminal").click()

    _moved(page, "keyframes", animation="slide-in", host="section:Terminal")
    _moved(page, "keyframes", animation="fade-in", host="h2:Terminal")
    _moved(page, "keyframes", animation="pop-up", host="button:Back to chat")
    page.get_by_role("button", name="Back to chat").click()
    _moved(page, "keyframes", animation="slide-back", host="log:Chat messages")
    _clear(page)
    box.fill("/terminal")
    page.get_by_role("menuitem", name="/terminal").click()
    _moved(page, "keyframes", animation="slide-in", host="section:Terminal")


# A14.10
def test_e2e_reduced_motion_still(page: Page, live_server: str) -> None:
    page.emulate_media(reduced_motion="reduce", color_scheme="light")
    _open(page, live_server)
    nav = page.get_by_role("navigation", name="Project files")

    page.get_by_role("article", name="TestCase and Adapter").get_by_role("button", name=ACCEPT).click()
    expect(page.get_by_text("Copied to project", exact=True)).to_be_visible()
    page.get_by_role("tab", name="Tests · 3").click()
    nav.get_by_role("button", name="tests", exact=True).click()
    nav.get_by_role("button", name="test_existing.py").click()
    expect(page.get_by_role("region", name="File")).to_be_visible()
    page.get_by_role("button", name="More actions").click()
    page.get_by_role("menuitemradio", name="Theme: dark").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.wait_for_timeout(400)

    moves = []
    for record in _records(page):
        if record["kind"] in ("keyframes", "transition", "transform", "view-transition"):
            moves.append(record)
    assert moves == []
