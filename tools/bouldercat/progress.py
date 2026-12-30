"""What is being done now: how far it is, and a way to stop it. The MCP server does several things at the same time, and each has
a Job of its own. Whatever runs in it finds that job by itself, also in the threads of a Pool."""

from __future__ import annotations

import contextvars
import subprocess
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from typing import Any

Tell = Callable[[float, float, str], None]  # So much is done, of how much (0: not known), and what it is doing.


class Cancelled(BaseException):
    """Whoever asked doesn't want it any more. Not an Exception, so that nothing takes it for a mistake of a game."""


class Job:
    def __init__(self, tell: Tell | None = None):
        self.tell, self.cancelled = tell, False
        # A signal can come while the lock is held, and cancels from the same thread.
        self._lock, self._running = threading.RLock(), dict[int, Callable[[], None]]()

    def check(self) -> None:
        if self.cancelled:
            raise Cancelled

    def holds(self, one: object, kill: Callable[[], None]) -> None:
        """A program that has to end when the job is cancelled."""
        with self._lock:
            if not self.cancelled:
                self._running[id(one)] = kill
                return
        kill()

    def lets_go(self, one: object) -> None:
        with self._lock:
            self._running.pop(id(one), None)

    def cancel(self) -> None:
        with self._lock:
            self.cancelled, running = True, list(self._running.values())
        for kill in running:
            kill()


_JOB: contextvars.ContextVar[Job] = contextvars.ContextVar("job", default=Job())
_QUIET: contextvars.ContextVar[bool] = contextvars.ContextVar("quiet", default=False)


def now() -> Job:
    return _JOB.get()


def tell(done: float, of: float, what: str) -> None:
    job = now()
    if job.tell and not _QUIET.get():
        job.tell(done, of, what)


@contextmanager
def doing(job: Job) -> Iterator[Job]:
    before = _JOB.set(job)
    try:
        yield job
    finally:
        _JOB.reset(before)


@contextmanager
def quiet() -> Iterator[None]:
    """For a part of something larger, which tells itself how far it is."""
    before = _QUIET.set(True)
    try:
        yield
    finally:
        _QUIET.reset(before)


class Pool(ThreadPoolExecutor):
    """Threads that work for the job that started them."""

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Future[Any]:
        return super().submit(contextvars.copy_context().run, fn, *args, **kwargs)

    def __exit__(self, kind: type[BaseException] | None, *about: Any) -> bool | None:
        if kind and issubclass(kind, (KeyboardInterrupt, SystemExit)):
            now().cancel()  # Else it would wait here until every game is done.
        return super().__exit__(kind, *about)


def run(command: list[str], *, timeout: float, **options: Any) -> subprocess.CompletedProcess[bytes]:
    """Like subprocess.run() without input, and it ends when the job is cancelled."""
    job = now()
    job.check()
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options) as process:
        job.holds(process, process.kill)
        try:
            out, wrong = process.communicate(timeout=timeout)
        except BaseException:
            process.kill()
            raise
        finally:
            job.lets_go(process)
    job.check()
    return subprocess.CompletedProcess(command, process.returncode, out, wrong)
