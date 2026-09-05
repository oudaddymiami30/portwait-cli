import csv
import tempfile
import unittest
from pathlib import Path

from portwait.cli import build_parser, main, write_csv
from portwait.waiter import Attempt, Result, Target


class ParserTests(unittest.TestCase):
    def test_defaults(self):
        args = build_parser().parse_args(["127.0.0.1:5432"])
        self.assertEqual(args.timeout, 30.0)
        self.assertEqual(args.interval, 0.5)
        self.assertEqual(args.factor, 2.0)
        self.assertEqual(args.cap, 5.0)
        self.assertIsNone(args.csv)
        self.assertFalse(args.quiet)

    def test_bad_target_exits_two(self):
        self.assertEqual(main(["not-a-target"]), 2)

    def test_negative_interval_exits_two(self):
        self.assertEqual(main(["127.0.0.1:5432", "--interval", "-1"]), 2)


class CsvTests(unittest.TestCase):
    def test_rows_written_in_order(self):
        result = Result(
            target=Target("127.0.0.1", 5432),
            open=False,
            elapsed=1.5,
            attempts=[
                Attempt(1, 0.0, "refused", "errno 111"),
                Attempt(2, 1.5, "timeout", "no answer in 0.50s"),
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = write_csv(Path(tmp) / "nested" / "attempts.csv", result)
            self.assertTrue(path.exists())
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["attempt", "elapsed_s", "status", "detail", "target"])
        self.assertEqual(rows[1][2], "refused")
        self.assertEqual(rows[2][4], "127.0.0.1:5432")
        self.assertEqual(len(rows), 3)
