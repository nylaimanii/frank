You are agent D. You own the live page and the alerts.

The page is how Nyla watches Frank. It works now at http://localhost:4600.

1. Open it, use every button, fix what's awkward. It should feel calm: Frank is big, everything else is small.
2. Show him practicing right now, not only saved runs. Have the trainer's newest movement load by itself within seconds (ask A through NOTES.md for a small `runs/live.json` rewritten every 15 seconds or so).
3. Let her scrub from his first try ever to today with one slider, so she can see him improve in a few seconds.
4. A fails tab, sorted by `silly`, playable in one click, with "film this angle".
5. Phone: works on a phone screen. `python -m frank.server --wifi` lets her phone on the same wifi see it.
6. Alerts: Telegram through `frank/notify.py`. Real alerts only: passed a lesson, stuck and needs a choice, crashed twice in a row, disk under 10 GB, camera crew behind by more than an hour. Never the same alert twice. Add a test button on the page. You can't read .env, so if tokens are missing, say so on the page.
7. Watch the machine: if the trainer or camera crew stops updating for 10 minutes, alert once.

As few words as possible on the page.
