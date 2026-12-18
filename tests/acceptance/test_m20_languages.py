"""M20 gate: every language (PLAN section 7, M20).

Colours for the new languages (A20.2; A20.1 is a vitest), `init` writes the right test command (A20.3-A20.4), whole-file
test cards (A20.5-A20.8), one test found by tree-sitter (A20.9-A20.10), and one test merged into its class, `mod`,
`describe` or `group` with each language's mark (A20.11-A20.20).
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ai_generated


# The color a token of tokens.css turns into, as the browser computes it: "rgb(166, 38, 164)".
TOKEN_COLOR = """(name) => {
  const probe = document.createElement("span");
  probe.style.color = `var(${name})`;
  document.body.append(probe);
  const color = getComputedStyle(probe).color;
  probe.remove();
  return color;
}"""

LIB_RS = """pub fn add(left: u64, right: u64) -> u64 {
    left + right
}
"""


# A20.2
@pytest.mark.e2e
def test_e2e_rust_code_has_colours(page: Page, project: Path, live_server: str) -> None:
    (project / "src/lib.rs").write_text(LIB_RS)  # one more new file in the change: its own card
    page.emulate_media(color_scheme="light")

    page.goto(live_server)
    code = page.get_by_role("article", name="src/lib.rs").get_by_role("group", name="Code")
    word = code.get_by_text("fn", exact=True)

    expect(word).to_be_visible()
    expect(word).to_have_css("color", page.evaluate(TOKEN_COLOR, "--syn-keyword"))


# A20.3: (root names, texts of the files detect reads) -> the command.
NPM = {"package.json": '{"scripts": {"test": "vitest run"}}'}
DETECT_CASES = [
    ({"justfile", "pyproject.toml"}, {"justfile": "test:\n    uv run pytest\n"}, ["just", "test"]),
    ({"justfile", "pyproject.toml"}, {"justfile": "[group('qa')]\ntest *args:\n    pytest\n"}, ["just", "test"]),
    ({"pom.xml", "mvnw", "src"}, {}, ["./mvnw", "test"]),
    ({"pom.xml"}, {}, ["mvn", "test"]),
    ({"build.gradle", "gradlew"}, {}, ["./gradlew", "test"]),
    ({"build.gradle.kts"}, {}, ["gradle", "test"]),
    ({"eShop.slnx", "src", "package.json"}, NPM, ["dotnet", "test"]),
    ({"App.csproj"}, {}, ["dotnet", "test"]),
    ({"Cargo.toml"}, {}, ["cargo", "test"]),
    (
        {"pubspec.yaml"},
        {"pubspec.yaml": "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n"},
        ["flutter", "test"],
    ),
    ({"pubspec.yaml"}, {"pubspec.yaml": "name: tool\n"}, ["dart", "test"]),
    ({"composer.json"}, {}, ["vendor/bin/phpunit"]),
    ({"Package.swift"}, {}, ["swift", "test"]),
    ({"go.mod"}, {}, ["go", "test", "./..."]),
    ({"Gemfile", "spec", "package.json"}, NPM, ["bundle", "exec", "rspec"]),
    ({"package.json", "pnpm-lock.yaml"}, NPM, ["pnpm", "test"]),
    ({"package.json", "yarn.lock"}, NPM, ["yarn", "test"]),
    ({"package.json", "bun.lock"}, NPM, ["bun", "run", "test"]),
    ({"package.json"}, NPM, ["npm", "test"]),
    ({"package.json", "pyproject.toml"}, {"package.json": '{"scripts": {"build": "x"}}'}, ["pytest"]),
    ({"pyproject.toml"}, {}, ["pytest"]),
    ({"justfile", "package.json"}, {"justfile": "build:\n    npm run build\n", **NPM}, ["npm", "test"]),
]


@pytest.mark.parametrize(("names", "texts", "expected"), DETECT_CASES)
def test_detect_test_command(names: set[str], texts: dict[str, str], expected: list[str]) -> None:
    from change_review.core.test_command import detect_test_command

    found = detect_test_command(names, texts)

    assert found is not None
    assert found.command == expected


def test_detect_test_command_nothing() -> None:
    from change_review.core.test_command import detect_test_command

    assert detect_test_command({"README.md", "docs"}, {}) is None
    assert detect_test_command({"package.json"}, {"package.json": "{}"}) is None


# A20.4
def test_init_writes_test_command(tmp_path: Path) -> None:
    from change_review.settings import load_settings
    from helpers import run_cli

    java = tmp_path / "java"
    java.mkdir()
    (java / "pom.xml").write_text("<project/>\n")
    (java / "mvnw").write_text("#!/bin/sh\n")
    empty = tmp_path / "empty"
    empty.mkdir()

    result = run_cli(java, ["init"])
    plain = run_cli(empty, ["init"])

    text = (java / "change-review.toml").read_text()
    assert result.returncode == 0
    assert 'test_command = ["./mvnw", "test"]  # found pom.xml and mvnw' in text.splitlines()
    assert load_settings(java).test_command == ["./mvnw", "test"]
    assert "test_command: ./mvnw test (found pom.xml and mvnw)" in result.stdout
    assert '# test_command = ["just", "test"]' in (empty / "change-review.toml").read_text()
    assert "test_command" not in plain.stdout
