# portwait-cli

Poll a TCP endpoint until it accepts connections, then exit. Built for deploy
scripts and test harnesses that need to wait on a database or queue without a
fixed `sleep`. Retries use capped exponential backoff and every attempt can be
exported as CSV for later inspection.

## Quick start

python -m portwait.cli 127.0.0.1:5432 --timeout 30 --interval 0.5

The command exits 0 as soon as a connection is accepted.

## Flags

| Flag | Default | Meaning |
| --- | --- | --- |
| `target` | required | `host:port`, or `[::1]:port` for IPv6 |
| `--timeout` | `30` | total seconds before giving up |
| `--interval` | `0.5` | first delay between probes |
| `--factor` | `2` | multiplier applied to each delay |
| `--cap` | `5` | upper bound for any single delay |
| `--csv PATH` | off | write the attempt log to a CSV file |
| `--quiet` | off | suppress per-attempt lines on stderr |

## Sample run

$ python -m portwait.cli db.internal:5432 --timeout 6 --interval 0.5 --csv attempts.csv
[  0.000s] refused db.internal:5432 (Connection refused)
[  0.501s] refused db.internal:5432 (Connection refused)
[  1.503s] open    db.internal:5432 (connected)
db.internal:5432 open after 3 attempt(s) in 1.503s

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | port accepted a connection |
| `1` | timeout expired before the port opened |
| `2` | bad arguments or an unparsable target |

## CSV output

`--csv` writes one row per probe with the columns `attempt`, `elapsed_s`,
`status`, `detail`, and `target`. Parent directories are created on demand.
Useful when a flaky wait needs to be reviewed after the fact.

## Tests

python -m unittest discover -s tests -v
