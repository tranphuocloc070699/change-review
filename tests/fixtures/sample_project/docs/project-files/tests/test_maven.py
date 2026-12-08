import pytest

from app.maven import MavenAdapter


def make_pom(folder):
    (folder / "pom.xml").write_text("<project/>")
    return folder


@pytest.mark.ai_generated
def test_detect_maven_project(tmp_path):
    make_pom(tmp_path)

    assert MavenAdapter().detect(tmp_path)


@pytest.mark.ai_generated
def test_list_tests_sorted(tmp_path):
    make_pom(tmp_path)
    tests = tmp_path / "src/test/java"
    tests.mkdir(parents=True)
    (tests / "BTest.java").write_text("")
    (tests / "ATest.java").write_text("")

    assert MavenAdapter().list_tests(tmp_path) == ["ATest", "BTest"]


def test_no_pom_is_not_maven(tmp_path):
    assert not MavenAdapter().detect(tmp_path)
