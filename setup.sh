#!/bin/bash
# one time setup. safe to run again.
set -e
cd "$(dirname "$0")"
command -v brew >/dev/null || { echo "homebrew isn't installed, tell claude"; exit 1; }
for t in tmux ffmpeg node; do command -v $t >/dev/null || brew install $t; done
PY=$(command -v python3.12 || command -v python3.13 || true)
[ -n "$PY" ] || { brew install python@3.12; PY="$(brew --prefix python@3.12)/bin/python3.12"; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r requirements.txt
npm install --silent --no-fund --no-audit
[ -d "/Applications/Google Chrome.app" ] || npx playwright-core install chromium
[ -f .env ] || printf 'TELEGRAM_BOT_TOKEN=\nTELEGRAM_CHAT_ID=\n' > .env
if [ ! -d .git ]; then
  git init -q -b main; git add -A; git commit -q -m "frank is born"
  git remote add origin https://github.com/nylaimanii/frank.git
  git push -q -u origin main || echo "github push didn't work. everything else is fine, send claude a screenshot"
fi
.venv/bin/python -c "from frank.env import FrankEnv; import numpy as np; e=FrankEnv(4); e.step(np.zeros((4,12))); print('frank is alive')"
echo "SETUP DONE"
