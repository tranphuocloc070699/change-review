"""The test command: how `init` and Run tests find it from the project's files (M20, M33), and how it is run, a `just`
command pinned to one justfile and one folder (M17). Since M33 also the words Run tests shows when it can't run: the
tool to install, or how to set up tests. Used by actions/init_project.py, actions/test_setups.py, actions/run_tests.py.

Why: `just` looks for a justfile in its folder, then in each parent, and runs the recipe where it found one. With no
justfile in docs/project-files it used the project's, so the tests ran in the project root.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

JUSTFILE_NAMES = ("justfile", "Justfile", ".justfile")  # the names `just` looks for
_PINNED = ("--justfile", "-f", "--working-directory", "-d")  # the person chose these already: leave them


def is_just(command: list[str]) -> bool:
    """["just", "test"] or ["/opt/homebrew/bin/just", "test"] -> True."""
    return len(command) > 0 and Path(command[0]).name == "just"


def pin_just(command: list[str], justfile: Path, folder: Path) -> list[str]:
    """["just", "test"] -> ["just", "--justfile", "/p/justfile", "--working-directory", "/p/docs/project-files",
    "test"]. Not `just`, or it names a justfile or a folder already -> the command as it is."""
    if not is_just(command) or any(_is_pinned(arg) for arg in command[1:]):
        return command
    return [command[0], "--justfile", str(justfile), "--working-directory", str(folder), *command[1:]]


def _is_pinned(arg: str) -> bool:
    """True for "-f", "--justfile" or "--justfile=x"."""
    return arg in _PINNED or arg.split("=", 1)[0] in _PINNED


@dataclass(frozen=True)
class FoundCommand:
    command: list[str]  # ["./mvnw", "test"]
    because: str  # "pom.xml and mvnw": the files that decided it, for init's output


# The text detect_test_command reads, besides names: init reads these files when they are at the root.
DETECT_READS = ("justfile", "Justfile", "pubspec.yaml", "package.json")


def detect_test_command(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    """The project's test command, from the names at its root (M20). None when nothing says how its tests run.

    `texts` holds the text of the DETECT_READS files that are there: {"package.json": '{"scripts": ...}'}.
    The first rule that matches wins, so a justfile with a `test` recipe beats everything (the user's own habit), and a
    build file beats package.json (a Java or Ruby repo often has one for its page only).
    """
    for rule in _RULES:
        found = rule(names, texts)
        if found is not None:
            return found
    return None


def _just(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    for name in JUSTFILE_NAMES:
        text = texts.get(name)
        if text is not None and _TEST_RECIPE.search(text):
            return FoundCommand(["just", "test"], f"a test recipe in {name}")
    return None


def _maven(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    if "pom.xml" not in names:
        return None
    if "mvnw" in names:
        return FoundCommand(["./mvnw", "test"], "pom.xml and mvnw")
    return FoundCommand(["mvn", "test"], "pom.xml")


def _gradle(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    build = _first({"build.gradle", "build.gradle.kts"}, names)
    if build is None:
        return None
    if "gradlew" in names:
        return FoundCommand(["./gradlew", "test"], f"{build} and gradlew")
    return FoundCommand(["gradle", "test"], build)


def _dotnet(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    for name in sorted(names):
        if name.endswith((".sln", ".slnx", ".csproj")):
            return FoundCommand(["dotnet", "test"], name)
    return None


def _cargo(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    return FoundCommand(["cargo", "test"], "Cargo.toml") if "Cargo.toml" in names else None


def _dart(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    if "pubspec.yaml" not in names:
        return None
    if re.search(r"(?m)^\s+flutter:", texts.get("pubspec.yaml", "")):
        return FoundCommand(["flutter", "test"], "pubspec.yaml with flutter")
    return FoundCommand(["dart", "test"], "pubspec.yaml")


def _php(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    return FoundCommand(["vendor/bin/phpunit"], "composer.json") if "composer.json" in names else None


def _swift(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    return FoundCommand(["swift", "test"], "Package.swift") if "Package.swift" in names else None


def _go(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    return FoundCommand(["go", "test", "./..."], "go.mod") if "go.mod" in names else None


def _rspec(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    if "Gemfile" in names and "spec" in names:
        return FoundCommand(["bundle", "exec", "rspec"], "Gemfile and spec/")
    return None


def _node(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    """package.json with a `test` script, run by the package manager its lock file names."""
    if not _has_test_script(texts.get("package.json")):
        return None
    for lock, command in _NODE_LOCKS:
        if lock in names:
            return FoundCommand(command, f"package.json and {lock}")
    return FoundCommand(["npm", "test"], "package.json")


def _pytest(names: set[str], texts: dict[str, str]) -> FoundCommand | None:
    marker = _first({"pyproject.toml", "pytest.ini", "setup.cfg"}, names)
    return FoundCommand(["pytest"], marker) if marker is not None else None


def _has_test_script(text: str | None) -> bool:
    if text is None:
        return False
    try:
        data = json.loads(text)  # {"scripts": {"test": "vitest run"}}
    except json.JSONDecodeError:
        return False
    scripts = data.get("scripts") if isinstance(data, dict) else None
    return isinstance(scripts, dict) and "test" in scripts


def _first(wanted: set[str], names: set[str]) -> str | None:
    for name in sorted(wanted):
        if name in names:
            return name
    return None


# "test:" or "test *args:" at the start of a line, not "test := 1" (a variable).
_TEST_RECIPE = re.compile(r"(?m)^@?test(\s[^:\n]*)?:(?!=)")
_NODE_LOCKS = [
    ("pnpm-lock.yaml", ["pnpm", "test"]),
    ("yarn.lock", ["yarn", "test"]),
    ("bun.lock", ["bun", "run", "test"]),  # `bun test` is bun's own runner, not the script
    ("bun.lockb", ["bun", "run", "test"]),
]
_RULES = [_just, _maven, _gradle, _dotnet, _cargo, _dart, _php, _swift, _go, _rspec, _node, _pytest]


# M33: when Run tests finds a command but its tool is not installed, the panel names the tool and where to get it.
# {tool: (the language whose tests need it, its install page)}. One place for every link.
INSTALL: dict[str, tuple[str, str]] = {
    "cargo": ("Rust", "https://rustup.rs"),
    "npm": ("JavaScript", "https://nodejs.org/en/download"),
    "pnpm": ("JavaScript", "https://pnpm.io/installation"),
    "yarn": ("JavaScript", "https://yarnpkg.com/getting-started/install"),
    "bun": ("JavaScript", "https://bun.sh"),
    "mvn": ("Java", "https://maven.apache.org/install.html"),
    "gradle": ("Java", "https://gradle.org/install/"),
    "dotnet": (".NET", "https://dotnet.microsoft.com/download"),
    "flutter": ("Flutter", "https://docs.flutter.dev/get-started/install"),
    "dart": ("Dart", "https://dart.dev/get-dart"),
    "swift": ("Swift", "https://www.swift.org/install/"),
    "go": ("Go", "https://go.dev/dl/"),
    "bundle": ("Ruby", "https://bundler.io"),
    "vendor/bin/phpunit": ("PHP", "https://getcomposer.org (then run composer install)"),
    "pytest": ("Python", "https://docs.pytest.org/en/stable/getting-started.html"),
    "just": ("The", "https://just.systems/man/en/packages.html"),  # "The tests need just. ..."
}

# M33: nothing found -> one line per language seen in the project: {".py": "Python → pytest"}.
SETUP_LINES: dict[str, str] = {
    ".py": "Python → pytest",
    ".js": "JavaScript → vitest",
    ".jsx": "JavaScript → vitest",
    ".ts": "TypeScript → vitest",
    ".tsx": "TypeScript → vitest",
    ".rs": "Rust → cargo test is built in",
    ".go": "Go → go test is built in",
    ".java": "Java → JUnit with Maven or Gradle",
    ".kt": "Kotlin → JUnit with Gradle",
    ".rb": "Ruby → RSpec",
    ".php": "PHP → PHPUnit",
    ".cs": ".NET → dotnet test",
    ".swift": "Swift → swift test is built in",
    ".dart": "Dart → dart test",
}
NOTHING_FOUND = "No test setup found. Add test_command to change-review.toml, or set up tests:"
TWO_FOUND = "Two test setups found: pick the one to run."


def install_hint(tool: str) -> str:
    """`install_hint("cargo")` -> "Rust tests need cargo. Install it: https://rustup.rs". A tool not in INSTALL gets
    the general line."""
    known = INSTALL.get(tool)
    if known is None:
        return f"{tool} not found. Install it, or set test_command in change-review.toml."
    language, link = known
    return f"{language} tests need {tool}. Install it: {link}"


def setup_hint(suffixes: set[str]) -> str:
    """The text when nothing says how the tests run: NOTHING_FOUND, then one line per language whose files are there
    ({".py", ".md"} -> "Python → pytest"). No known language -> NOTHING_FOUND and the Python line, as an example."""
    lines: list[str] = []
    for suffix, line in SETUP_LINES.items():
        if suffix in suffixes and line not in lines:
            lines.append(line)
    if not lines:
        lines.append(SETUP_LINES[".py"])
    return "\n".join([NOTHING_FOUND, *lines])
