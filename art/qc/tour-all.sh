#!/bin/zsh
cd "$(dirname "$0")"
run() { echo "=== $*"; ./tour-run.sh "$@" > "out/_tour-${1}${2:+-phone}.txt" 2>&1; tail -n 40 "out/_tour-${1}${2:+-phone}.txt" | grep -E "STATUS|FRAMES"; }
for sc in chrome desert core-a core-b core-c; do run $sc; done
run landing --phone
for sc in green chrome hive-a hive-b desert core-a core-b core-c; do run $sc --phone; done
echo ALLDONE
