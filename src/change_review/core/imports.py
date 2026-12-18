"""Which file of a change imports which (M18): the arrows of the Diagram tab's map.

Pure: it gets the files' texts and reads them with `ast` (nothing runs). `actions/file_map.py` reads the AI's copies
and calls it. Only `.py` files are read; an arrow goes only between two different files of the change.
"""

import ast
from posixpath import dirname

from pydantic import BaseModel, ConfigDict, Field


class Arrow(BaseModel):
    """`from` imports `names` from `to`. In JSON the first field is `from` (a Python keyword, so `from_` here)."""

    model_config = ConfigDict(serialize_by_alias=True)

    from_: str = Field(alias="from")  # "src/app/__init__.py"
    to: str  # "src/app/maven.py"
    names: list[str]  # ["MavenAdapter"]: sorted, no duplicates; `import app.maven` gives ["app.maven"]


def find_arrows(files: dict[str, str]) -> list[Arrow]:
    """The import arrows between the files of a change, sorted by `from`, then `to`.

    Steps:
    1. Read each `.py` file's imports; a file that doesn't parse gives none (`broken_files` says where).
    2. Turn each import into a target file of the change and the names it takes from it.
    3. Join the names per (from, to), drop arrows that point at their own file.
    """
    paths = sorted(files)
    found: dict[tuple[str, str], set[str]] = {}
    for path in paths:
        # step 1
        tree = _parse(path, files[path])
        if tree is None:
            continue
        for node in ast.walk(tree):
            # step 2
            for target, name in _targets(node, path, paths):
                # step 3
                if target != path:
                    found.setdefault((path, target), set()).add(name)
    arrows: list[Arrow] = []
    for (source, target), names in sorted(found.items()):
        arrows.append(Arrow.model_validate({"from": source, "to": target, "names": sorted(names)}))
    return arrows


def broken_files(files: dict[str, str]) -> dict[str, int]:
    """The `.py` files that don't parse, with the line of the first problem: {"src/app/__init__.py": 3}."""
    broken: dict[str, int] = {}
    for path, text in files.items():
        if not path.endswith(".py"):
            continue
        try:
            ast.parse(text)
        except SyntaxError as error:
            broken[path] = error.lineno or 1
    return broken


def _parse(path: str, text: str) -> ast.Module | None:
    if not path.endswith(".py"):
        return None
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def _targets(node: ast.AST, path: str, paths: list[str]) -> list[tuple[str, str]]:
    """(target file, name) for one import statement; [] for any other node or an import of something outside."""
    if isinstance(node, ast.Import):
        return _plain_import(node, paths)
    if isinstance(node, ast.ImportFrom):
        return _from_import(node, path, paths)
    return []


def _plain_import(node: ast.Import, paths: list[str]) -> list[tuple[str, str]]:
    """`import app.maven` -> (src/app/maven.py, "app.maven")."""
    found: list[tuple[str, str]] = []
    for alias in node.names:
        target = _module_file(alias.name.replace(".", "/"), paths, exact=False)
        if target is not None:
            found.append((target, alias.name))
    return found


def _from_import(node: ast.ImportFrom, path: str, paths: list[str]) -> list[tuple[str, str]]:
    """`from a import b`: the file a/b.py when there is one (b is a module), else the module a.

    Steps:
    1. Where the module is: a dotted path ("app/maven"), or for a relative import, a path from the file's own folder.
    2. For each name: the module `<module>/<name>` first, then the module itself.
    """
    # step 1
    exact = node.level > 0  # a relative import names one exact place, not a path's ending
    module = _relative_base(path, node.level) if exact else ""
    if node.module is not None:
        module = _join(module, node.module.replace(".", "/"))  # "src/app" + "maven" -> "src/app/maven"
    # step 2
    found: list[tuple[str, str]] = []
    for alias in node.names:
        as_module = _module_file(_join(module, alias.name), paths, exact) if alias.name != "*" else None
        target = as_module or _module_file(module, paths, exact)
        if target is not None:
            found.append((target, alias.name))
    return found


def _relative_base(path: str, level: int) -> str:
    """The folder a relative import starts from: level 1 = the file's folder, level 2 = its parent."""
    folder = dirname(path)  # "src/app/__init__.py" -> "src/app"
    for _ in range(level - 1):
        folder = dirname(folder)
    return folder


def _join(folder: str, name: str) -> str:
    if not folder:
        return name
    return f"{folder}/{name}"


def _module_file(module: str, paths: list[str], exact: bool) -> str | None:
    """The change file that is module `module` ("app/maven"): app/maven.py, or the package app/maven/__init__.py.

    `exact`: the path must be that file; else it may sit in any folder ("src/app/maven.py" for "app/maven").
    """
    if not module:
        return None
    for candidate in [f"{module}.py", f"{module}/__init__.py"]:
        for path in paths:
            if path == candidate or (not exact and path.endswith(f"/{candidate}")):
                return path
    return None
