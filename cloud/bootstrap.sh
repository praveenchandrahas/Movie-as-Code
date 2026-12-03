#!/bin/bash
# Set up a rented NVIDIA GPU machine (tested target: Vast.ai, Ubuntu image) and run the cost test or the final render.
# It prints the time and the money spent every 5 seconds and stops itself at the spending cap.
#
# usage, in the instance's terminal (PRICE = the $/hour the provider shows for this instance):
#   curl -fsSL https://raw.githubusercontent.com/praveenchandrahas/Movie-as-Code/main/cloud/bootstrap.sh \
#     | bash -s -- test --price PRICE --film films/example
# options:
#   test | render        the 15-minute cost test, or the final render (run the test first)
#   --price 0.35         US$ per hour for this instance (required)
#   --film PATH          the film folder inside the repository (default films/example)
#   --repo URL           the repository holding the film (default: Movie-as-Code itself)
#   --ref main           branch or commit
#   --cap 7              the most the whole film may cost, US$ (the script stops before it)
#   --spent 0            US$ already spent on this film (earlier tests or renders)
#   --booted-min 3       minutes the instance ran before you started this
#   --minutes 15         test only: time limit, setup included
#   --samples 128        Cycles samples (render: use what the test recommended)
# Nothing is uploaded. When it ends: download the frames or the film, then DESTROY the instance ("stop" still bills).
set -uo pipefail

MODE="${1:-}"; shift || true
PRICE="" FILM=films/example REPO=https://github.com/praveenchandrahas/Movie-as-Code.git REF=main
CAP=7 SPENT=0 BOOTED=3 MINUTES=15 SAMPLES=128
while [ $# -gt 0 ]; do
  case "$1" in
    --price) PRICE="$2"; shift 2 ;;
    --film) FILM="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    --ref) REF="$2"; shift 2 ;;
    --cap) CAP="$2"; shift 2 ;;
    --spent) SPENT="$2"; shift 2 ;;
    --booted-min) BOOTED="$2"; shift 2 ;;
    --minutes) MINUTES="$2"; shift 2 ;;
    --samples) SAMPLES="$2"; shift 2 ;;
    *) echo "unknown option: $1"; exit 2 ;;
  esac
done
if [ "$MODE" != test ] && [ "$MODE" != render ]; then
  echo "first argument: test or render"; exit 2
fi
if [ -z "$PRICE" ]; then
  echo "give the instance's price: ... | bash -s -- $MODE --price 0.35"; exit 2
fi

T0=$(date +%s)
WORK=/root/movie-as-code-run
mkdir -p "$WORK"
STATUS="$WORK/status"
echo starting > "$STATUS"
money() { awk -v p="$PRICE" -v b="$BOOTED" -v s="$(( $(date +%s) - T0 ))" 'BEGIN { printf "%.3f", p * (b / 60 + s / 3600) }'; }
elapsed() { local s=$(( $(date +%s) - T0 )); printf "%02d:%02d" $(( s / 60 )) $(( s % 60 )); }
heartbeat() {
  while [ -f "$STATUS" ]; do
    echo "  [$(elapsed) | this machine \$$(money) | setup: $(cat "$STATUS" 2>/dev/null)]"
    if [ $(( $(date +%s) - T0 )) -gt 600 ]; then
      echo "!!! setup has taken over 10 minutes; stopping. Destroy the instance and look at the last lines."
      kill -TERM $$ 2>/dev/null; exit 1
    fi
    sleep 5
  done
}
step() { echo "$1" > "$STATUS"; echo; echo "-- $1"; }

echo "=========================================================================="
echo " Movie as Code: $MODE of $FILM   \$$PRICE/h   film spent so far \$$SPENT   cap \$$CAP"
echo " started $(date -u '+%Y-%m-%d %H:%M:%S') UTC"
echo "=========================================================================="
heartbeat &
HB=$!
trap 'rm -f "$STATUS"; kill $HB 2>/dev/null' EXIT
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
export DEBIAN_FRONTEND=noninteractive

step "checking the GPU"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader \
  || { echo "!!! no NVIDIA GPU visible: destroy this instance and pick one with an NVIDIA GPU"; exit 1; }

step "system packages (libraries Blender needs, ffmpeg)"
$SUDO apt-get update -q >"$WORK/apt.log" 2>&1
$SUDO apt-get install -y -q --no-install-recommends git curl ca-certificates ffmpeg libegl1 libgl1 libxi6 \
  libxkbcommon0 libxxf86vm1 libxfixes3 libxrender1 libsm6 >>"$WORK/apt.log" 2>&1 \
  || echo "   (some packages failed; see $WORK/apt.log; carrying on)"

step "uv (Python package manager)"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh >"$WORK/uv.log" 2>&1
export PATH="$HOME/.local/bin:$PATH"
uv --version || { echo "!!! uv did not install; see $WORK/uv.log"; exit 1; }

step "fetching the film ($REPO @ $REF)"
cd "$WORK" || exit 1
[ -d repo ] || git clone -q "$REPO" repo || { echo "!!! git clone failed"; exit 1; }
cd repo || exit 1
git fetch -q origin "$REF" 2>/dev/null; git checkout -q "$REF" || { echo "!!! no such branch or commit: $REF"; exit 1; }
git log -1 --format='   commit %h  %s'
if [ ! -d movie_as_code ]; then        # a film in its own repository: fetch the kit next to it
  git clone -q --depth 1 https://github.com/praveenchandrahas/Movie-as-Code.git kit && export PYTHONPATH="$PWD/kit"
  GPU_PY=kit/cloud/gpu.py
else
  GPU_PY=cloud/gpu.py
fi

step "Blender 5.2 as a Python module (about 400 MB)"
uv venv -q -p 3.13 .venv >"$WORK/venv.log" 2>&1 || { echo "!!! no Python 3.13 environment; see $WORK/venv.log"; exit 1; }
uv pip install -q --python .venv/bin/python bpy==5.2.5 numpy scipy OpenEXR opencv-python-headless Pillow >>"$WORK/venv.log" 2>&1 \
  || { echo "!!! bpy did not install; see $WORK/venv.log"; exit 1; }
.venv/bin/python -c "import bpy; print('   Blender', bpy.app.version_string)"

SETUP=$(( $(date +%s) - T0 ))
rm -f "$STATUS"; kill $HB 2>/dev/null; wait $HB 2>/dev/null
echo; echo "-- setup took $(elapsed) (\$$(money)). Starting the $MODE."
.venv/bin/python "$GPU_PY" "$MODE" "$FILM" --price "$PRICE" --booted-min "$BOOTED" --spent "$SPENT" --cap "$CAP" \
  --minutes "$MINUTES" --samples "$SAMPLES" --setup-sec "$SETUP" --out "$WORK/frames"
code=$?
echo; echo "finished at $(elapsed), about \$$(money) on this machine. Frames and logs: $WORK/frames"
echo ">>> When you have what you need, DESTROY THE INSTANCE (stop is not enough: the disk still bills)."
exit $code
