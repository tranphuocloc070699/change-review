"""A fake test command for the sample project. Prints a pytest-like summary.

`fake_tests.py pass` -> "2 passed in 0.01s", exit 0.
`fake_tests.py fail` -> "1 failed, 1 passed in 0.02s", exit 1.
`fake_tests.py sleep 2` -> sleeps 2 seconds, exit 0.
"""

import sys
import time

mode = sys.argv[1]
if mode == "pass":
    print("..")
    print("2 passed in 0.01s")
    sys.exit(0)
if mode == "fail":
    print(".F")
    print("1 failed, 1 passed in 0.02s")
    sys.exit(1)
if mode == "sleep":
    time.sleep(float(sys.argv[2]))
    sys.exit(0)
print(f"unknown mode: {mode}", file=sys.stderr)
sys.exit(2)
