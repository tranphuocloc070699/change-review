"""Does a changed file hold logic, so a question should ask about it (M31)? `check` warns about one with no question.

Pure: it gets the path and the text. A file has logic when it is code (by its suffix) and has one line that is not
blank, a comment or an import: `ADAPTERS = [MavenAdapter]` counts, `from app.maven import MavenAdapter` alone doesn't.
"""

from posixpath import splitext

CODE_SUFFIXES = {
    ".py", ".pyi", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte",
    ".rs", ".go", ".java", ".kt", ".kts", ".scala", ".groovy", ".rb", ".php", ".cs", ".fs", ".swift",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".mm", ".dart", ".ex", ".exs", ".erl", ".clj", ".lua",
    ".sh", ".bash", ".zsh", ".pl", ".r", ".jl", ".zig", ".nim", ".hs", ".ml",
}  # fmt: skip
COMMENT_STARTS = ("#", "//", "/*", "*", "--", ";", '"""', "'''")
IMPORT_STARTS = ("import ", "from ", "export * from", "export {", "#include", "@import", "require(", ")", "}", "]")
# Words that start an import in one language and may be a variable in another (`use = True` in Python): an import
# only without `=`. "use app::maven;" (Rust), "package main" (Go), "using System;" (C#), "part 'a.dart';" (Dart).
IMPORT_WORDS = {"use", "mod", "extern", "package", "using", "library", "part", "require"}


def has_logic(path: str, text: str) -> bool:
    """`has_logic("src/app/__init__.py", "from .maven import MavenAdapter\\n")` -> False.

    Steps:
    1. Not code (a .json, a .md, a .toml) -> False.
    2. True at the first line that is not blank, a comment or an import.
    """
    # step 1
    suffix = splitext(path)[1]  # ".py"
    if suffix.lower() not in CODE_SUFFIXES:
        return False
    # step 2
    for line in text.splitlines():
        stripped = line.strip()  # "ADAPTERS = [MavenAdapter]"
        if not stripped:
            continue
        if stripped.startswith(COMMENT_STARTS):
            continue
        if stripped.startswith(IMPORT_STARTS):
            continue
        if _import_word(stripped) or _inside_import(stripped):
            continue
        return True
    return False


def _import_word(stripped: str) -> bool:
    first = stripped.split()[0]  # "use"
    return first in IMPORT_WORDS and "=" not in stripped


def _inside_import(stripped: str) -> bool:
    """A name on its own line of a long import: `MavenAdapter,` inside `from app import (` ... `)`."""
    name = stripped.rstrip(",")  # "MavenAdapter"
    return stripped.endswith(",") and name.replace("_", "").replace(" as ", "").isalnum()
