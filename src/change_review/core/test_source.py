"""Cut one test function out of a test file, with its decorators, so the page can show it alone (piece 1 step 1).

The one place that knows where a test starts and ends (CONVENTIONS, DRY table). Used by the review view now, and later
by test Accept (M5) and `change-review check` (M7). Pure: it gets the file's text, never the file.
"""

import ast
import re
from dataclasses import dataclass

from change_review.core.errors import ActionRefused


def find_test_function(source: str, name: str) -> str | None:
    """The source of the top-level function `name`, decorators included, or None when the file has no such function.

    Steps:
    1. Parse the text into a tree (the code is not run).
    2. Find the top-level `def name(...)` (or `async def`).
    3. Cut its lines: from the first decorator to the last line of its body.
    """
    # step 1
    tree = ast.parse(source)
    # step 2
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
            # step 3
            return _lines_of(source, node)
    return None


def _lines_of(source: str, node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    # `node.lineno` is the `def` line; a decorator sits above it, so start at the first decorator's line.
    start = node.lineno  # 12, the "def test_a(n):" line
    for decorator in node.decorator_list:
        start = min(start, decorator.lineno)  # 10, the "@pytest.mark.ai_generated" line
    end = node.end_lineno or node.lineno  # 13, the last line of the body
    lines = source.splitlines(keepends=True)
    return "".join(lines[start - 1 : end])  # line numbers count from 1, list indexes from 0


@dataclass(frozen=True)
class AddResult:
    text: str  # the project's test file after the add
    notes: list[str]  # things the user must do by hand: "make_pom is not in tests/test_maven.py: ..."


def add_test(
    ai_source: str,
    project_source: str | None,
    name: str,
    mark: str = "ai_generated",
    file: str = "the test file",
) -> AddResult:
    """Add one test from the AI's test file to the project's test file, with the mark (piece 3 step 1).

    Steps:
    1. Cut the test out of the AI's file (decorators included); not there -> ActionRefused.
    2. Put `@pytest.mark.<mark>` above its `def` when it has no such mark.
    3. No project file yet: the AI's file without its other tests.
    4. The project file has a function with this name: unchanged, with a note.
    5. Else: the AI's imports the project file lacks go after its last import; the test goes at the end.
    6. Note each helper of the AI's file the test uses that the project file lacks. A note, not an edit: adding code you
       didn't see is what this tool tries to stop.
    """
    # step 1
    cut = find_test_function(ai_source, name)
    if cut is None:
        raise ActionRefused(f"No function {name} in the AI's copy of {file}.")
    # step 2
    marked = _with_mark(cut, mark)
    # step 3
    if project_source is None:
        return AddResult(text=_new_file(ai_source, name, marked), notes=[])
    # step 4
    project_tree = ast.parse(project_source)
    if name in _top_level_names(project_tree):
        return AddResult(text=project_source, notes=[f"{name} is already there in {file}: nothing written."])
    # step 5
    text = _with_imports(project_source, _missing_imports(ai_source, project_tree, marked))
    text = text.rstrip("\n") + "\n\n\n" + marked
    # step 6
    notes = _missing_helpers(ai_source, project_tree, marked, file)
    return AddResult(text=text, notes=notes)


def _with_mark(cut: str, mark: str) -> str:
    """Add the mark line above `def`: "def test_c():" -> "@pytest.mark.ai_generated" + "def test_c():".

    A cut that has the mark already stays as it is."""
    if f"pytest.mark.{mark}" in cut:
        return cut
    lines = cut.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(("def ", "async def ")):
            lines.insert(index, f"@pytest.mark.{mark}\n")
            break
    return "".join(lines)


def _new_file(ai_source: str, name: str, marked: str) -> str:
    """The AI's file with only this test: the other top-level tests are cut out, from the bottom up so line numbers
    stay right."""
    tree = ast.parse(ai_source)
    lines = ai_source.splitlines(keepends=True)
    functions = _test_functions(tree)
    functions.sort(key=_start_line, reverse=True)
    for node in functions:
        start = _start_line(node)  # 12, the first decorator's line
        end = node.end_lineno or node.lineno
        replacement = [marked] if node.name == name else []
        lines[start - 1 : end] = replacement
    text = "".join(lines)
    text = re.sub(r"\n{4,}", "\n\n\n", text)  # cutting leaves runs of blank lines: keep at most two (PEP 8)
    text = text.rstrip("\n") + "\n"
    if "@pytest.mark." in marked and not _imports_pytest(tree):
        text = "import pytest\n\n" + text
    return text


def _test_functions(tree: ast.Module) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    found: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test_"):
            found.append(node)
    return found


def _start_line(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    start = node.lineno
    for decorator in node.decorator_list:
        start = min(start, decorator.lineno)
    return start


def _missing_imports(ai_source: str, project_tree: ast.Module, marked: str) -> list[str]:
    """The AI file's imports that the test uses and the project file lacks: ["from app.maven import MavenAdapter"].

    Only the ones the test uses: an unused import would be new code nobody asked for (and a lint error).
    """
    have = set(_import_lines(ast.unparse(project_tree)))
    used = _used_names(marked)
    missing: list[str] = []
    if "@pytest.mark." in marked and not _imports_pytest(project_tree):
        missing.append("import pytest")
    for node in ast.parse(ai_source).body:
        if not isinstance(node, ast.Import | ast.ImportFrom):
            continue
        line = ast.unparse(node)  # "from app.maven import MavenAdapter"
        if line in have or line in missing:
            continue
        if _binds_any(node, used):
            missing.append(line)
    return missing


def _binds_any(node: ast.Import | ast.ImportFrom, names: set[str]) -> bool:
    """Does this import give one of `names`? "import os.path" gives "os"; "from a import b as c" gives "c"."""
    for alias in node.names:
        bound = alias.asname or alias.name.split(".")[0]
        if bound in names:
            return True
    return False


def _import_lines(source: str) -> list[str]:
    lines: list[str] = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            lines.append(ast.unparse(node))  # one normal form, so "import  pytest" equals "import pytest"
    return lines


def _with_imports(project_source: str, imports: list[str]) -> str:
    """Put `imports` right after the project file's last top-level import, or at the top when it has none."""
    if not imports:
        return project_source
    lines = project_source.splitlines(keepends=True)
    last_import = 0  # the line number after which they go; 0 = the top
    for node in ast.parse(project_source).body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            last_import = node.end_lineno or node.lineno
    block = "".join(f"{line}\n" for line in imports)
    if last_import == 0:
        return block + "\n\n" + project_source
    lines.insert(last_import, block)
    return "".join(lines)


def _imports_pytest(tree: ast.Module) -> bool:
    for line in _import_lines(ast.unparse(tree)):
        if line == "import pytest":
            return True
    return False


def _missing_helpers(ai_source: str, project_tree: ast.Module, marked: str, file: str) -> list[str]:
    helpers = _top_level_names(ast.parse(ai_source))
    have = _top_level_names(project_tree)
    used = _used_names(marked)
    notes: list[str] = []
    for helper in sorted(helpers):
        if helper in used and helper not in have and not helper.startswith("test_"):
            notes.append(f"{helper} is not in {file}: add it by hand (it is in the AI's copy).")
    return notes


def _top_level_names(tree: ast.Module) -> set[str]:
    """Functions, classes and variables a file defines at the top: {"make_pom", "test_a", "ROOT"}."""
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.add(node.name)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
    return names


def _used_names(source: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name):
            names.add(node.id)
    return names
