#!/bin/bash
git config user.name "paper-test"
git config user.email "paper-test@users.noreply.github.com"
git add "${2:-paper}"
git diff --cached --quiet || git commit -q -m "$1"
for k in 1 2 3 4 5; do
  git pull -q --rebase --autostash && git push -q && exit 0
  git rebase --abort 2>/dev/null
  sleep $((k * 3))
done
echo "Could not save to GitHub"
exit 1
