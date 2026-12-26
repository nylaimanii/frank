#!/bin/bash
#   bash start.sh          frank trains, records and shows up in your browser
#   bash start.sh agents   opens the 5 agents
#   bash start.sh stop     stops all of it (nothing is lost)
cd "$(dirname "$0")"; D="$PWD"; PY=.venv/bin/python; [ -x $PY ] || PY=python3
go() { if [ -n "$TMUX" ]; then tmux switch-client -t "$1"; elif [ -t 1 ]; then tmux attach -t "$1"; fi; }
case "${1:-frank}" in
stop) tmux kill-session -t frank 2>/dev/null; tmux kill-session -t frank-agents 2>/dev/null; echo "stopped. he picks up where he left off next time." ;;
agents)
  if ! tmux has-session -t frank-agents 2>/dev/null; then
    tmux new-session -d -s frank-agents -x 230 -y 65 -c "$D"
    for _ in 1 2 3 4; do tmux split-window -t frank-agents -c "$D"; tmux select-layout -t frank-agents tiled >/dev/null; done
    tmux set -t frank-agents mouse on; tmux set -t frank-agents pane-border-status top; tmux set -t frank-agents pane-border-format " #{@who} "
    i=0; for p in $(tmux list-panes -t frank-agents -F '#{pane_id}'); do
      L=$(echo A B C D E | cut -d' ' -f$((i+1))); N=$(echo "frank-body-and-lessons kitchen-and-cooking how-it-looks live-page-and-alerts camera-crew" | cut -d' ' -f$((i+1)))
      tmux set -p -t "$p" @who "$L $N"
      tmux send-keys -t "$p" "claude --permission-mode acceptEdits \"read PLAN.md, then prompts/$L.md, and start. you are agent $L.\"" Enter; i=$((i+1)); sleep 1
    done
  fi; go frank-agents ;;
*)
  if ! tmux has-session -t frank 2>/dev/null; then
    tmux new-session -d -s frank -x 200 -y 50 -c "$D" "bash school.sh"
    tmux split-window -h -t frank -c "$D" "$PY -u -m frank.server"
    tmux split-window -v -t frank -c "$D" "sleep 4; while true; do node film.mjs --watch; sleep 10; done"
    tmux set -t frank mouse on
    command -v caffeinate >/dev/null && tmux new-window -d -t frank -n awake "caffeinate -dis"
    sleep 4; command -v open >/dev/null && open http://localhost:4600
  fi; go frank ;;
esac
