"""TCP port readiness polling with capped exponential backoff."""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import Callable, List, Tuple

Probe = Callable[["Target", float], Tuple[str, str]]


class AddressError(ValueError):
    """Raised when a host:port target cannot be parsed."""


@dataclass(frozen=True)
class Target:
    """A host and port pair to poll."""

    host: str
    port: int

    def __str__(self) -> str:
        return f"{self.host}:{self.port}"


@dataclass(frozen=True)
class Attempt:
    """One probe of the target socket."""

    number: int
    elapsed: float
    status: str
    detail: str


@dataclass
class Result:
    """Outcome of a wait call, including every attempt made."""

    target: Target
    open: bool
    elapsed: float = 0.0
    attempts: List[Attempt] = field(default_factory=list)

    @property
    def last_status(self) -> str:
        return self.attempts[-1].status if self.attempts else "none"


def parse_target(raw: str) -> Target:
    """Parse ``host:port`` or ``[v6]:port`` into a Target."""
    text = raw.strip()
    if not text:
        raise AddressError("target is empty")
    if text.startswith("["):
        end = text.find("]")
        if end == -1 or not text[end + 1:].startswith(":"):
            raise AddressError(f"malformed bracketed target: {raw!r}")
        host = text[1:end]
        port_text = text[end + 2:]
    else:
        host, sep, port_text = text.rpartition(":")
        if not sep:
            raise AddressError(f"missing port in target: {raw!r}")
    if not host:
        raise AddressError(f"missing host in target: {raw!r}")
    try:
        port = int(port_text, 10)
    except ValueError as exc:
        raise AddressError(f"port is not an integer: {port_text!r}") from exc
    if not 1 <= port <= 65535:
        raise AddressError(f"port out of range: {port}")
    return Target(host, port)


def backoff_delay(interval: float, factor: float, cap: float, step: int) -> float:
    """Delay before the next probe, never above ``cap`` seconds."""
    if interval <= 0:
        return 0.0
    try:
        delay = interval * (factor ** step)
    except OverflowError:
        return cap
    return min(delay, cap)


def probe_socket(target: Target, timeout: float) -> Tuple[str, str]:
    """Attempt a single TCP connection. Network errors become status text."""
    try:
        with socket.create_connection((target.host, target.port), timeout=timeout):
            return "open", "connected"
    except socket.timeout:
        return "timeout", f"no answer in {timeout:.2f}s"
    except OSError as exc:
        return "refused", exc.strerror or exc.__class__.__name__


def wait_for_port(
    target: Target,
    timeout: float = 30.0,
    interval: float = 0.5,
    factor: float = 2.0,
    cap: float = 5.0,
    probe: Probe = probe_socket,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> Result:
    """Poll ``target`` until it accepts a connection or ``timeout`` expires."""
    if timeout < 0:
        raise ValueError("timeout must not be negative")
    if interval < 0:
        raise ValueError("interval must not be negative")
    if factor < 1:
        raise ValueError("factor must be at least 1")
    if cap <= 0:
        raise ValueError("cap must be positive")

    started = clock()
    deadline = started + timeout
    probe_timeout = max(0.05, min(interval if interval > 0 else 0.5, 2.0))
    attempts: List[Attempt] = []
    step = 0
    while True:
        status, detail = probe(target, probe_timeout)
        elapsed = clock() - started
        attempts.append(Attempt(len(attempts) + 1, round(elapsed, 3), status, detail))
        if status == "open":
            return Result(target, True, round(elapsed, 3), attempts)
        remaining = deadline - clock()
        if remaining <= 0:
            return Result(target, False, round(clock() - started, 3), attempts)
        delay = backoff_delay(interval, factor, cap, step)
        sleep(min(max(delay, 0.01), remaining))
        step += 1
