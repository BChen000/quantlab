#!/bin/bash
python3 -u paper/day_trader.py "--$1" & BOT=$!
while kill -0 $BOT 2>/dev/null; do
  sleep 30
  [ -z "$(git status --porcelain paper/day/days)" ] || bash paper/save.sh "Day trades so far" paper/day/days || true
done
wait $BOT
CODE=$?
[ -z "$(git status --porcelain paper/day/days)" ] || bash paper/save.sh "Day trades so far" paper/day/days || true
exit $CODE
