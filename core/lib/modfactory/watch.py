"""`mfactory watch`: wait until the queue has work, such as a comment on a waiting job, then stop.

The orchestrator runs it in the background between runs. The loop is plain Python, so waiting for a
person costs no model calls. When it stops, the orchestrator runs `/mfactory run`.
"""

import time
from collections.abc import Callable
from typing import Any

from .util import FactoryError

WORK = ("new", "resume")
MIN_EVERY = 15


def watch(make: Callable[[], Any], every: float, say: Callable[[str], None] = print,
          sleep: Callable[[float], None] = time.sleep) -> list[tuple[Any, ...]]:
    """Check the queue every `every` seconds until it has a `new` or `resume` row, and return its rows.

    `make` builds a fresh Factory for each check, so a tracker that failed once is asked again and an
    edited factory.toml takes effect. A failed check is reported and the next one tried.
    """
    said: str = ""
    while True:
        try:
            rows: list[tuple[Any, ...]] = make().queue()
        except FactoryError as error:
            line = f"watch: {error}. Trying again in {every:g}s"
        else:
            if any(row[0] in WORK for row in rows):
                return rows
            waiting: int = sum(1 for row in rows if row[0] == "wait")
            line = f"watching: {waiting} job(s) waiting for a person. Checking every {every:g}s"
        if line != said:  # one line per change, not one per check
            say(line)
            said = line
        sleep(every)
