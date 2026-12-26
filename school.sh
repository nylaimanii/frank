#!/bin/bash
# keeps frank training forever. waits when the next lesson isn't built, restarts if something crashes.
cd "$(dirname "$0")"; PY=.venv/bin/python; [ -x $PY ] || PY=python3
while true; do
  if $PY -m frank.ready; then $PY -u -m frank.train || sleep 20; else sleep 20; fi
  sleep 3
done
