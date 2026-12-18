# justfile-standard: 1

# Show all commands
default:
    @just --list

# Install Python and web dependencies, and Chromium for the browser tests
setup:
    uv sync
    npm ci --prefix web
    uv run playwright install chromium

# Run the page in dev mode (Vite); /api calls go to the server of `just dev`
web:
    npm run dev --prefix web

# Run the server on a fresh git repo of the sample project with change 004 not committed, with auto-reload
dev:
    rm -rf .dev && mkdir .dev && cp -R tests/fixtures/sample_project .dev/project
    cd .dev/project && git init -q && git add -A && git -c user.name=dev -c user.email=dev@example.com -c commit.gpgsign=false commit -qm base
    cp -R tests/fixtures/sample_change/. .dev/project/
    @echo "Review page: http://127.0.0.1:8765/?token=dev"
    CHANGE_REVIEW_PROJECT=.dev/project CHANGE_REVIEW_TOKEN=dev uv run uvicorn change_review.server:dev_app --factory --reload --reload-dir src --host 127.0.0.1 --port 8765

# Run all Python tests (the browser tests need `just web-build` first)
test:
    uv run pytest

# Run the Python tests without the browser ones
test-fast:
    uv run pytest -m "not e2e"

# Report Python style and type problems, change nothing
lint:
    uv run ruff check .
    uv run ruff format --check .
    uv run pyright

# Report web style and type problems, change nothing
web-lint:
    npm run lint --prefix web
    @! grep -rn dangerouslySetInnerHTML web/src || (echo "No dangerouslySetInnerHTML: code is text (CONVENTIONS)." && exit 1)

# Run the web unit tests (vitest)
web-test:
    npm test --prefix web

# Build the page into src/change_review/web_dist (the wheel ships it)
web-build:
    npm run build --prefix web

# Build the wheel and the sdist into dist/ (page first), list what is in them, fail if the wheel has no page
build: web-build
    rm -rf dist
    uv build --out-dir dist
    tar tzf dist/*.tar.gz
    unzip -l dist/*.whl
    @unzip -l dist/*.whl | grep -q "change_review/web_dist/index.html" || (echo "The wheel has no page (web_dist/index.html)." >&2 && exit 1)

# Write packaging/homebrew/change-review.rb for the version in dist/ (after `just build` and the PyPI upload)
formula:
    uv run python packaging/homebrew/make_formula.py

# Ship a version (`just release 0.2.0`): bump, check, build, upload to PyPI, Homebrew formula, push repo + tap
[confirm("Publish change-review to PyPI and Homebrew? PyPI never takes the same version twice.")]
release version:
    #!/usr/bin/env bash
    set -euo pipefail
    v="{{version}}"
    init=src/change_review/__init__.py
    tap=https://github.com/tranphuocloc070699/homebrew-tap.git

    # 1. Stop early: a version like 0.2.0, on main, nothing uncommitted, not on PyPI yet, a token to upload with.
    [[ "$v" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Version must look like 0.2.0, got '$v'." >&2; exit 1; }
    [[ "$(git branch --show-current)" == main ]] || { echo "Release from main." >&2; exit 1; }
    [[ -z "$(git status --porcelain)" ]] || { echo "Commit or stash your changes first (git status)." >&2; exit 1; }
    if [[ "$(curl -s -o /dev/null -w '%{http_code}' "https://pypi.org/pypi/change-review/$v/json")" == 200 ]]; then
        echo "change-review $v is already on PyPI: pick the next version." >&2; exit 1
    fi
    if [[ -z "${UV_PUBLISH_TOKEN:-}" && -f .env ]]; then set -a; . ./.env; set +a; fi
    [[ -n "${UV_PUBLISH_TOKEN:-}" ]] || { echo "No UV_PUBLISH_TOKEN: put it in .env (PyPI > Account settings > API tokens)." >&2; exit 1; }

    # 2. Bump the version; if the gate or the build fails, put it back (nothing has left this computer yet).
    sed -i.bak -E "s/^__version__ = \"[^\"]+\"/__version__ = \"$v\"/" "$init" && rm "$init.bak"
    trap 'git checkout -- "$init"; echo "Stopped before the upload: version put back." >&2' ERR
    just check
    just build

    # 3. Upload. From here on the version is public: no putting back.
    trap - ERR
    uv publish "dist/change_review-$v-py3-none-any.whl" "dist/change_review-$v.tar.gz"

    # 4. The formula needs PyPI's URL of the sdist, which can take a minute to show up.
    for try in 1 2 3 4 5 6 7 8 9 10 11 12; do
        just formula && break
        [[ $try == 12 ]] && { echo "PyPI has not listed $v after 2 minutes: run \`just formula\`, then do step 5 by hand." >&2; exit 1; }
        sleep 10
    done

    # 5. Commit, tag and push this repo (main only), then put the formula in the tap.
    git add "$init" packaging/homebrew/change-review.rb
    git commit -m "Release $v"
    git tag "v$v"
    git push origin main "v$v"
    work=$(mktemp -d)
    git clone --quiet "$tap" "$work/tap"
    cp packaging/homebrew/change-review.rb "$work/tap/Formula/"
    git -C "$work/tap" commit -qam "change-review $v"
    git -C "$work/tap" push --quiet
    rm -rf "$work"
    echo "Released $v. Users: brew update && brew upgrade change-review (new: brew install tranphuocloc070699/tap/change-review)"

# Make web/src/api/schema.d.ts from the server's API (FastAPI's OpenAPI -> openapi-typescript)
gen-types:
    #!/usr/bin/env bash
    set -euo pipefail
    tmp=$(mktemp -d)
    uv run python -c "import json; from change_review.api.app import api_schema; print(json.dumps(api_schema()))" > "$tmp/openapi.json"
    npx --prefix web openapi-typescript "$tmp/openapi.json" -o web/src/api/schema.d.ts
    rm -rf "$tmp"

# Fail if web/src/api/schema.d.ts is older than the server's API
types-check:
    #!/usr/bin/env bash
    set -euo pipefail
    tmp=$(mktemp -d)
    uv run python -c "import json; from change_review.api.app import api_schema; print(json.dumps(api_schema()))" > "$tmp/openapi.json"
    npx --prefix web openapi-typescript "$tmp/openapi.json" -o "$tmp/schema.d.ts" > /dev/null
    if ! diff -q "$tmp/schema.d.ts" web/src/api/schema.d.ts > /dev/null; then
        echo "web/src/api/schema.d.ts is stale: run \`just gen-types\`." >&2
        rm -rf "$tmp"
        exit 1
    fi
    rm -rf "$tmp"

# Write docs/review.schema.json, the shape of a review.json, from the models (`change-review schema` prints the same)
schema:
    uv run change-review schema > docs/review.schema.json

# Rebuild the build tracker page: screenshots of the real page, then docs/tracker/index.html (needs `just web-build`)
tracker:
    uv run python docs/tracker/shoot.py
    uv run python docs/tracker/build.py

# What CI runs: lint, web lint, web tests, web build, types check, all tests
check: lint web-lint web-test web-build types-check test
