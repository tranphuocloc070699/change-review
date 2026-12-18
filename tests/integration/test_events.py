"""The live channel's parts: the event hub, the SSE text, the folder watcher, and the token on /api/events."""

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from change_review.actions.events import EventHub, event_stream
from change_review.adapters.watcher import watch_tree
from helpers import run_async

pytestmark = pytest.mark.ai_generated


def test_hub_sends_to_every_subscriber() -> None:
    async def scenario() -> list[str]:
        hub = EventHub()
        hub.start(asyncio.get_running_loop())
        first = hub.subscribe()
        second = hub.subscribe()

        hub.publish("review-changed")

        return [(await first.get()).name, (await second.get()).name]

    assert run_async(scenario()) == ["review-changed", "review-changed"]


def test_hub_publish_before_start_does_nothing() -> None:
    hub = EventHub()

    hub.publish("review-changed")  # no loop yet: no page can be listening, so nothing to do


def test_event_stream_text() -> None:
    async def scenario() -> list[str]:
        hub = EventHub()
        hub.start(asyncio.get_running_loop())
        stream = event_stream(hub)
        retry = await anext(stream)  # subscribes, then gives the retry line

        hub.publish("review-changed")
        event = await anext(stream)
        await stream.aclose()

        return [retry, event]

    retry, event = run_async(scenario())

    assert retry == "retry: 2000\n\n"
    assert event == "event: review-changed\ndata: review-changed\n\n"


def test_event_stream_unsubscribes_when_closed() -> None:
    async def scenario() -> int:
        hub = EventHub()
        hub.start(asyncio.get_running_loop())
        stream = event_stream(hub)
        await anext(stream)

        await stream.aclose()

        return len(hub._queues)

    assert run_async(scenario()) == 0


def test_watch_tree_calls_back_on_a_change(tmp_path: Path) -> None:
    async def scenario() -> int:
        calls: list[int] = []
        stop = asyncio.Event()

        def changed(_paths: set[Path]) -> None:
            calls.append(1)
            stop.set()

        watcher = asyncio.create_task(watch_tree(tmp_path, changed, stop))
        await asyncio.sleep(0.3)  # let watchfiles start watching
        (tmp_path / "review.json").write_text("{}")
        await asyncio.wait_for(watcher, timeout=5)
        return len(calls)

    assert run_async(scenario()) == 1


def test_watch_tree_skips_a_missing_folder(tmp_path: Path) -> None:
    async def scenario() -> None:
        stop = asyncio.Event()
        watcher = asyncio.create_task(watch_tree(tmp_path / "nope", _nothing, stop))
        stop.set()
        await asyncio.wait_for(watcher, timeout=2)

    run_async(scenario())


def test_watch_tree_skips_tool_folders(tmp_path: Path) -> None:
    async def scenario() -> list[set[Path]]:
        calls: list[set[Path]] = []
        stop = asyncio.Event()

        def changed(paths: set[Path]) -> None:
            calls.append(paths)
            if any(path.name == "app.py" for path in paths):
                stop.set()

        watcher = asyncio.create_task(watch_tree(tmp_path, changed, stop))
        await asyncio.sleep(0.3)
        for folder in ["node_modules", ".git", ".change-review", "target"]:
            (tmp_path / folder).mkdir()
            (tmp_path / folder / "x.txt").write_text("noise")
        await asyncio.sleep(0.3)
        (tmp_path / "app.py").write_text("x = 1")
        await asyncio.wait_for(watcher, timeout=5)
        return calls

    seen = {path.name for call in run_async(scenario()) for path in call}

    assert seen == {"app.py"}


def test_api_events_needs_token(client: TestClient) -> None:
    response = client.get("/api/events")

    assert response.status_code == 401


def _nothing(_paths: set[Path]) -> None:
    pass
