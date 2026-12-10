#!/bin/zsh
# usage: tour-run.sh SCENE [--phone] ... : waits until no other browser bot runs, then records one scene.
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
cd "$(dirname "$0")"
while pgrep -f "art/qc/play.py|play.py --name|tour.py" >/dev/null; do echo "waiting for another bot..."; sleep 20; done
$PY tour.py "$@"
