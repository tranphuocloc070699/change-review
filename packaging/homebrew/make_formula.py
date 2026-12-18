"""Write the Homebrew formula, packaging/homebrew/change-review.rb, for the version in dist/.

Run from the repo root: `just formula` (after `just build`, and after the same files are on PyPI).
Copy the .rb file into the tap repo (github.com/tranphuocloc070699/homebrew-tap, folder Formula/).

The formula installs from PyPI's sdist into its own venv, with Homebrew's Python. The other packages are pinned to
uv.lock, with hashes, and installed by uv as wheels: no Rust or C compiler on the user's computer, and the
same versions as our tests ran with.

Steps:
1. Read the version from src/change_review/__init__.py and find its sdist in dist/.
2. Take the sdist's sha256, and find PyPI's URL for that same file (`brew audit` wants that URL, not /source/).
3. Export uv.lock without dev packages, as a requirements list with hashes.
4. Put both into the formula template and write the .rb file.
"""

import hashlib
import json
import re
import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
REPO = HERE.parents[1]
FORMULA = HERE / "change-review.rb"
PYPI_RELEASE = "https://pypi.org/pypi/change-review/{version}/json"  # the release's files, with their own URLs

TEMPLATE = """\
# Made by `just formula` in the change-review repo: change packaging/homebrew/make_formula.py there, not this file.
class ChangeReview < Formula
  include Language::Python::Virtualenv

  desc "Local page to understand and test what changed in your project, from git diff"
  homepage "https://github.com/tranphuocloc070699/change-review"
  url "{url}"
  sha256 "{sha256}"
  license "MIT"

  depends_on "uv" => :build
  depends_on "python@3.13"

  def install
    # Every package change-review needs, pinned to its uv.lock with hashes: uv refuses any other file.
    (buildpath/"requirements.txt").write <<~'EOS'
{requirements}
    EOS

    ENV["UV_PYTHON_DOWNLOADS"] = "never" # Homebrew's Python only
    ENV["UV_CACHE_DIR"] = buildpath/".uv-cache"
    venv = virtualenv_create(libexec, "python3.13", system_site_packages: false)
    python = venv.root/"bin/python"
    system "uv", "pip", "install", "--python", python, "--no-deps", "--require-hashes",
           "--requirement", buildpath/"requirements.txt"
    system "uv", "pip", "install", "--python", python, "--no-deps", buildpath
    bin.install_symlink libexec/"bin/change-review"
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/change-review --version")
    assert_match "LineNote", shell_output("#{{bin}}/change-review schema")
  end
end
"""


def main() -> None:
    version = read_version()
    sdist = REPO / "dist" / f"change_review-{version}.tar.gz"
    if not sdist.exists():
        raise SystemExit(f"{sdist.relative_to(REPO)} is missing: run `just build` first.")
    sha256 = hashlib.sha256(sdist.read_bytes()).hexdigest()
    requirements = locked_requirements()
    FORMULA.write_text(
        TEMPLATE.format(
            url=pypi_sdist_url(version, sha256),
            sha256=sha256,
            requirements=indent(requirements, "      "),
        )
    )
    print(f"wrote {FORMULA.relative_to(REPO)}: change-review {version}, sdist sha256 {sha256}")


def pypi_sdist_url(version: str, sha256: str) -> str:
    """PyPI's URL of the sdist: "https://files.pythonhosted.org/packages/ab/cd/.../change_review-0.1.0.tar.gz".

    Not on PyPI, or PyPI has a different file -> stop: the formula would fail its checksum.
    """
    with urllib.request.urlopen(PYPI_RELEASE.format(version=version), timeout=30) as answer:
        files = json.load(answer)["urls"]  # [{"packagetype": "sdist", "url": ..., "digests": {"sha256": ...}}]
    for file in files:
        if file["packagetype"] == "sdist":
            if file["digests"]["sha256"] != sha256:
                raise SystemExit(f"PyPI's sdist of {version} is not the one in dist/: different sha256.")
            return str(file["url"])
    raise SystemExit(f"change-review {version} has no sdist on PyPI: upload it first (uv publish).")


def read_version() -> str:
    """'0.1.0', from `__version__ = "0.1.0"`."""
    text = (REPO / "src" / "change_review" / "__init__.py").read_text()
    found = re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)
    if found is None:
        raise SystemExit("No __version__ in src/change_review/__init__.py.")
    return found.group(1)


def locked_requirements() -> str:
    """uv.lock's runtime packages, one `name==version \\ --hash=...` block each, as pip reads them."""
    export = subprocess.run(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--no-header",
            "--no-annotate",
            "--format",
            "requirements-txt",
        ],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    return export.stdout.strip()


def indent(text: str, prefix: str) -> str:
    return "\n".join(prefix + line if line else line for line in text.splitlines())


if __name__ == "__main__":
    main()
