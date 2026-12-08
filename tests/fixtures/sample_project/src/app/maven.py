"""Finds the tests of a Maven project."""

from pathlib import Path


class MavenAdapter:
    def detect(self, folder: Path) -> bool:
        return (folder / "pom.xml").is_file()

    def list_tests(self, folder: Path) -> list[str]:
        found = []
        for path in (folder / "src/test/java").rglob("*Test.java"):
            found.append(path.stem)
        return sorted(found)
