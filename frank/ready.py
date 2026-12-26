"""Exit 0 if there's a lesson Frank can practise right now, 1 if he's waiting on one to be built.
While he waits, this keeps his log fresh, since the trainer isn't running to do it."""
import json, sys
from pathlib import Path
from .lessons import BY_ID
try: n = json.loads((Path(__file__).resolve().parent.parent / "runs" / "status.json").read_text())["lesson"]
except (OSError, ValueError, KeyError): n = 1
go = n in BY_ID and BY_ID[n]["ready"]
if not go:
    try: from . import logbook; logbook.write()
    except Exception as x: print("the log didn't update:", type(x).__name__, flush=True)
sys.exit(0 if go else 1)
