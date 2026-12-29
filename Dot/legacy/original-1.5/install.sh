#!/bin/bash
set -eu
cd "$(dirname "$0")"

history=""
while [ $# -gt 0 ]; do
  case "$1" in
    --history-from)
      [ $# -ge 2 ] || { echo "Give the old folder after --history-from."; exit 1; }
      history="$2"
      shift 2
      ;;
    *)
      echo "Usage: bash install.sh [--history-from OLD_FOLDER]"
      exit 1
      ;;
  esac
done

if [ -n "$history" ] && [ ! -f "$history/quantlab.db" ]; then
  echo "There is no quantlab.db in $history, so there is no history to bring over."
  exit 1
fi

check='import platform, sys
good = (3, 11) <= sys.version_info[:2] <= (3, 14)
native = platform.system() != "Darwin" or platform.machine() == "arm64"
sys.exit(0 if good and native else 1)'

python=""
for candidate in python3.13 python3.12 python3.14 python3.11 python3 \
  /opt/homebrew/bin/python3 \
  /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
  "$HOME/anaconda3/bin/python3" "$HOME/miniconda3/bin/python3" /opt/anaconda3/bin/python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "$check" >/dev/null 2>&1; then
    python="$candidate"
    break
  fi
done

if [ -z "$python" ]; then
  echo "QuantLab needs Python 3.11 to 3.14 for Apple Silicon, and none was found."
  echo "Download it from https://www.python.org/downloads/macos/ , install it, then run this again."
  exit 1
fi

echo "1 of 4: making a private Python environment with $("$python" --version)"
"$python" -m venv --clear .venv
env_python=".venv/bin/python"

echo "2 of 4: installing packages (a minute or two)"
"$env_python" -m pip install --quiet --disable-pip-version-check --only-binary :all: -r requirements.lock
"$env_python" -m pip install --quiet --disable-pip-version-check --no-deps -e .

echo "3 of 4: checking the research history"
if [ -n "$history" ]; then
  "$env_python" -m quantlab.cli use-history "$history"
elif [ ! -f quantlab.db ]; then
  "$env_python" -m quantlab.cli restore
fi
"$env_python" -m quantlab.cli verify
has_git=no
if [ "$(uname)" != "Darwin" ] || [ "$(command -v git)" != "/usr/bin/git" ] || xcode-select -p >/dev/null 2>&1; then
  git --version >/dev/null 2>&1 && has_git=yes
fi
if [ -d .git ] && [ "$has_git" = yes ]; then
  for missing in $(git ls-files --deleted -- 'reports/*/fills.csv.gz' 2>/dev/null); do
    git checkout -q -- "$missing"
  done
fi

echo "4 of 4: running the quick tests (a few minutes)"
"$env_python" -m pytest -q -m "not slow"

cat > QuantLab.command <<'START'
#!/bin/bash
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -m quantlab.cli dashboard
START
chmod +x QuantLab.command

echo
echo "Done. Double-click QuantLab.command in this folder to open the dashboard."
echo "To type commands, run this first:  source \"$PWD/.venv/bin/activate\""
