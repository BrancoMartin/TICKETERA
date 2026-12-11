"""Helpers for tests that need several real connections at once."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


def run_in_threads(count: int, target: Callable[..., Any], *, indexed: bool = False) -> list[Any]:
    """Run ``target`` in ``count`` threads released together; return every result.

    An exception inside a thread is returned as its result, so no failure goes unseen.
    """
    barrier = threading.Barrier(count)
    results: list[Any] = [None] * count

    def worker(index: int) -> None:
        barrier.wait()
        try:
            results[index] = target(index) if indexed else target()
        except Exception as exc:  # noqa: BLE001 - reported to the test through its result
            results[index] = exc

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert not any(thread.is_alive() for thread in threads), "a thread did not finish"
    return results
