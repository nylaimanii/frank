"""Exit 0 if there's a lesson Frank can practise right now, 1 if he's waiting on one to be built."""
import json, sys
from pathlib import Path
from .lessons import BY_ID
try: n = json.loads((Path(__file__).resolve().parent.parent / "runs" / "status.json").read_text())["lesson"]
except (OSError, ValueError, KeyError): n = 1
sys.exit(0 if n in BY_ID and BY_ID[n]["ready"] else 1)
