"""Narrate an agent's turns on stdout, so a stage that runs for minutes looks alive.

Every authoring agent and every rollout funnels its messages through `add_messages`, so that is
the only hook needed. TASKGEN_LIVE=0 silences it; TASKGEN_LIVE=full drops the block and prints
every step instead, clipped to one line each while several agents overlap.
"""

import logging
import os
import time
from contextlib import contextmanager, nullcontext

from rich.console import Group
from rich.live import Live
from rich.text import Text

WIDTH = 110
BAR = 10
QUIET = 120  # a command may block for 30 min, so a row is only worth flagging after a while
ENDED = {"Submitted": "done", "LimitsExceeded": "limit hit"}  # exit_status, in plain words

# The harness logs each container start twice at DEBUG/INFO; the stage banner already says
# what is running, so this is duplicate noise in the middle of a narrated run.
logging.getLogger("minisweagent.environment").setLevel(logging.WARNING)


# Set while several agents run at once, one entry each: burn, spend, last seen, how it ended,
# what it owns. Their prose and command output otherwise interleave into noise.
TABLE: dict[str, tuple[float, float, float, str, str]] | None = None


def _mode() -> str:
    return os.environ.get("TASKGEN_LIVE", "1")


def _head(text: str | None, width: int = WIDTH) -> str:
    """One line: model prose, commands and command output are all long and multi-line."""
    if _mode() == "full" and TABLE is None:
        return (text or "").strip()
    first, _, rest = (text or "").strip().partition("\n")
    return first[:width] + ("…" if rest.strip() or len(first) > width else "")


def _short(name: str) -> str:
    """`jibsen__blzpack.ad89acf` -> `blzpack`; the label repeats on every line."""
    return name.split("__")[-1].split(".")[0] if "__" in name else name


def _render() -> Group:
    """A bar per group: how close it is to the limit that will stop it, its spend, and its work."""
    rows = list((TABLE or {}).copy().values())  # agents update rows while rich renders
    now = time.time()
    body = []
    for burn, cost, seen, ended, owns in rows:
        # A finished group says how it ended; a running one speaks up only once it has gone quiet.
        state = ended or (f"{(now - seen) / 60:.0f}m quiet" if now - seen > QUIET else "")
        body.append(f"  {'█' * round(burn * BAR):░<{BAR}}  ${cost:>5.2f}  {state:<9}  {owns}")
    body.append(f"  {'':<{BAR}}  ${sum(r[1] for r in rows):>5.2f}  {'':<9}  {len(rows)} groups of behaviors")
    # Clipped, never wrapped: a row that wraps resizes the redrawn block on every frame.
    return Group(*(Text(line, no_wrap=True, overflow="ellipsis") for line in body))


@contextmanager
def shards(work: dict[str, str]):
    """Draw concurrent agents as one redrawn block; `work` maps each agent's label to what it owns.

    Every row is seeded here so the block keeps its height and its order from the first frame.
    """
    global TABLE
    if len(work) < 2 or _mode() == "0":
        yield
        return
    TABLE = {_short(label): (0.0, 0.0, time.time(), "", owns) for label, owns in work.items()}
    try:
        with nullcontext() if _mode() == "full" else Live(get_renderable=_render, refresh_per_second=4):
            yield
    finally:
        TABLE = None
        print(flush=True)  # rich emits its own trailing newline only on a terminal


class LiveMixin:
    """Mix in before an agent class to narrate its turns on stdout."""

    live_prefix = "agent"  # authoring stages set the stage name; rollouts use their instance id

    def _say(self, who: str, line: str, minor: bool = False, ended: str = "") -> None:
        """Refresh this agent's row, or print its line; minor lines are dropped when agents overlap."""
        if TABLE is None:
            print(f"{who} │ {line}", flush=True)
            return
        c = self.config
        # 1.0 is exactly where DefaultAgent.query gives up, whichever of its three limits gets there first.
        burn = max(
            self.n_calls / (c.step_limit or 1e9),
            self.cost / (c.cost_limit or 1e9),
            (time.time() - self._start_time) / (c.wall_time_limit_seconds or 1e9),
        )
        # An agent with no seeded row goes undrawn rather than killing the round it is running in.
        if row := TABLE.get(who):
            TABLE[who] = (min(burn, 1.0), self.cost, time.time(), ended, row[4])
        if _mode() == "full" and not minor:
            print(f"{who} │ {line}", flush=True)

    def add_messages(self, *messages: dict) -> list[dict]:
        who = _short(getattr(self, "instance_id", "") or self.live_prefix)
        for m in messages if _mode() != "0" else ():
            extra = m.get("extra") or {}
            if actions := extra.get("actions"):
                if TABLE is None and (said := _head(m.get("content"))):
                    print(f"{who} │ {said}", flush=True)
                self._say(who, f"step {self.n_calls}, ${self.cost:.2f} spent — runs: {_head(actions[0]['command'])}")
            elif "returncode" in extra:
                rc = extra["returncode"]
                verdict = "ok" if rc == 0 else f"FAILED (exit {rc})"
                self._say(who, f"  {verdict}: {_head(extra.get('raw_output')) or '(no output)'}", minor=not rc)
            elif m.get("role") == "exit" or extra.get("interrupt_type"):
                # A format-error retry produces neither an action nor a result: narrate it too.
                why = extra.get("exit_status") or extra.get("interrupt_type")
                self._say(who, f"stopped — {why}, ${self.cost:.2f} total", ended=ENDED.get(why, str(why)[:9]))
        return super().add_messages(*messages)
