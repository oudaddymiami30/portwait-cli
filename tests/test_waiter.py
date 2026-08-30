import unittest

from portwait.waiter import (
    AddressError,
    Target,
    backoff_delay,
    parse_target,
    wait_for_port,
)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class ScriptedProbe:
    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.calls = []

    def __call__(self, target, timeout):
        self.calls.append((target, timeout))
        if len(self.calls) <= len(self.statuses):
            return self.statuses[len(self.calls) - 1]
        return "open", "connected"


class ParseTargetTests(unittest.TestCase):
    def test_host_and_port(self):
        self.assertEqual(parse_target("db.local:5432"), Target("db.local", 5432))

    def test_bracketed_ipv6(self):
        self.assertEqual(parse_target("[::1]:80"), Target("::1", 80))

    def test_missing_port(self):
        with self.assertRaises(AddressError):
            parse_target("db.local")

    def test_port_out_of_range(self):
        with self.assertRaises(AddressError):
            parse_target("db.local:70000")

    def test_blank(self):
        with self.assertRaises(AddressError):
            parse_target("   ")


class BackoffTests(unittest.TestCase):
    def test_doubles_until_cap(self):
        delays = [backoff_delay(0.5, 2.0, 3.0, step) for step in range(5)]
        self.assertEqual(delays, [0.5, 1.0, 2.0, 3.0, 3.0])

    def test_zero_interval_stays_zero(self):
        self.assertEqual(backoff_delay(0.0, 2.0, 5.0, 4), 0.0)


class WaitTests(unittest.TestCase):
    def test_returns_open_after_refusals(self):
        clock = FakeClock()
        probe = ScriptedProbe([("refused", "errno 111"), ("timeout", "no answer")])
        result = wait_for_port(
            Target("127.0.0.1", 5432),
            timeout=10.0,
            interval=0.5,
            probe=probe,
            clock=clock,
            sleep=clock.sleep,
        )
        self.assertTrue(result.open)
        self.assertEqual([a.status for a in result.attempts], ["refused", "timeout", "open"])
        self.assertEqual(result.attempts[-1].number, 3)

    def test_timeout_stops_polling(self):
        clock = FakeClock()
        probe = ScriptedProbe([("refused", "errno 111")] * 50)
        result = wait_for_port(
            Target("127.0.0.1", 5432),
            timeout=2.0,
            interval=0.5,
            probe=probe,
            clock=clock,
            sleep=clock.sleep,
        )
        self.assertFalse(result.open)
        self.assertGreaterEqual(result.elapsed, 2.0)
        self.assertLess(len(result.attempts), 10)

    def test_zero_timeout_probes_once(self):
        clock = FakeClock()
        probe = ScriptedProbe([("refused", "errno 111")] * 5)
        result = wait_for_port(
            Target("127.0.0.1", 5432),
            timeout=0.0,
            interval=0.5,
            probe=probe,
            clock=clock,
            sleep=clock.sleep,
        )
        self.assertFalse(result.open)
        self.assertEqual(len(result.attempts), 1)

    def test_negative_timeout_rejected(self):
        with self.assertRaises(ValueError):
            wait_for_port(Target("127.0.0.1", 5432), timeout=-1.0)
