"""Re-run every source check and print counts. Exit 1 if any check fails.

    python scripts/check_sources.py            # all checks
    python scripts/check_sources.py osm census # just some
"""

import json
import sys
import traceback
from datetime import UTC, datetime

from dcfa.sources import CHECKS


def main(argv: list[str]) -> int:
    names = argv or list(CHECKS)
    failed = []
    print(f"# source check {datetime.now(UTC):%Y-%m-%d %H:%M} UTC")
    for name in names:
        try:
            result = CHECKS[name]()
            print(f"\n## {name}\n{json.dumps(result, indent=2, default=str)}")
        except Exception:  # noqa: BLE001 - report every failing source, keep going
            failed.append(name)
            print(f"\n## {name}: FAILED\n{traceback.format_exc(limit=2)}")
    print(f"\n{len(names) - len(failed)}/{len(names)} checks ok" + (f"; failed: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
