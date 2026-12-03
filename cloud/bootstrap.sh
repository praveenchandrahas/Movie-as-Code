#!/bin/bash
# Set up a rented NVIDIA GPU machine (tested target: Vast.ai, Ubuntu image) and run the cost test or the final render.
# It checks the GPU and the disk first (a bad host fails in seconds), prints progress every 5 seconds, and the render
# stops itself at the spending cap.
#
# usage, in the instance's terminal (PRICE = the $/hour the provider shows for this instance):
#   curl -fsSL https://raw.githubusercontent.com/praveenchandrahas/Movie-as-Code/main/cloud/bootstrap.sh \
#     | bash -s -- test --price PRICE --film films/example
# options:
#   test | render        the 15-minute cost test (in the foreground), or the final render (in the background, under
#                        nohup, so it carries on if your connection drops; follow it with: tail -f WORK/render.log)
#   --price 0.35         US$ per hour for this instance (required)
#   --film PATH          the film folder inside the repository (default films/example)
#   --repo URL           the repository holding the film (default: Movie-as-Code itself)
#   --ref main           branch or commit
#   --cap 7              the most the whole film may cost, US$ (the scripts stop before it)
#   --spent 0            US$ already spent on this film (earlier tests or renders)
#   --booted-min 3       minutes the instance ran before you started this
#   --minutes 15         test only: time limit, setup included
#   --samples 128        Cycles samples (render: use what the test recommended)
#   --scenes a,b         render only these scenes
#   --drive REMOTE:PATH  render: back up to this rclone destination while rendering, then stop the instance itself
#                        (needs that rclone remote in /root/.config/rclone/rclone.conf, copied over before this runs)
#   --no-stop            render: never stop the instance (destroy it yourself)
# Nothing is uploaded unless you give --drive. When it ends: download the frames, then DESTROY the instance
# ("stop" keeps billing for the disk).
set -uo pipefail

MODE="${1:-}"; shift || true
PRICE="" FILM=films/example REPO=https://github.com/praveenchandrahas/Movie-as-Code.git REF=main
CAP=7 SPENT=0 BOOTED=3 MINUTES=15 SAMPLES=128 DRIVE="" EXTRA=()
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
    --scenes) EXTRA+=(--scenes "$2"); shift 2 ;;
    --drive) DRIVE="$2"; EXTRA+=(--drive "$2"); shift 2 ;;
    --no-stop) EXTRA+=(--no-stop); shift ;;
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
if [ "$MODE" = render ] && pgrep -f "cloud/gpu.py render" >/dev/null; then
  echo "a render is already running here; not starting a second one. Log: $WORK/render.log"; exit 0
fi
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

step "checking the GPU: can a program actually use it? (a bad host fails here, in seconds)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader \
  || { echo "!!! no NVIDIA GPU visible: destroy this instance and pick one with an NVIDIA GPU"; exit 1; }
cat > "$WORK/cudacheck.py" <<'EOF'
import ctypes, sys
try:
    cu = ctypes.CDLL("libcuda.so.1")
except OSError as e:
    sys.exit("!!! libcuda.so.1 not loadable: %s" % e)
def ok(r, what):
    if r != 0:
        sys.exit("!!! CUDA %s failed (error %d): this host's GPU is not usable. Destroy it and pick another." % (what, r))
ok(cu.cuInit(0), "init")
dev = ctypes.c_int(); ok(cu.cuDeviceGet(ctypes.byref(dev), 0), "device")
ctx = ctypes.c_void_p(); ok(cu.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev), "context")
ok(cu.cuCtxSetCurrent(ctx), "make context current")
mem = ctypes.c_void_p(); ok(cu.cuMemAlloc_v2(ctypes.byref(mem), ctypes.c_size_t(1 << 30)), "1 GB allocation")
cu.cuMemFree_v2(mem); cu.cuDevicePrimaryCtxRelease(dev)
print("   GPU ok: a CUDA context and a 1 GB allocation work")
EOF
if command -v python3 >/dev/null; then
  python3 "$WORK/cudacheck.py" || exit 1
else
  echo "   (no system python3; the GPU will be checked when Blender first renders)"
fi

step "checking the disk"
FREE=$(df -BG --output=avail /root | tail -1 | tr -dc 0-9)
echo "   ${FREE} GB free"
[ "$FREE" -lt 20 ] && { echo "!!! under 20 GB free: Blender, frames and logs may not fit. Pick an instance with 40 GB or more."; exit 1; }

step "system packages (libraries Blender needs, ffmpeg)"
$SUDO apt-get update -q >"$WORK/apt.log" 2>&1
$SUDO apt-get install -y -q --no-install-recommends git curl ca-certificates ffmpeg libegl1 libgl1 libxi6 \
  libxkbcommon0 libxxf86vm1 libxfixes3 libxrender1 libsm6 >>"$WORK/apt.log" 2>&1 \
  || echo "   (some packages failed; see $WORK/apt.log; carrying on)"

if [ -n "$DRIVE" ]; then
  step "backup: rclone, and a test write to $DRIVE"
  command -v rclone >/dev/null || curl -fsSL https://rclone.org/install.sh | $SUDO bash >"$WORK/rclone.log" 2>&1
  rclone version | head -1 || { echo "!!! rclone did not install; see $WORK/rclone.log"; exit 1; }
  # shellcheck disable=SC2015  # any failure in the chain means the backup is not usable
  rclone mkdir "$DRIVE" && echo "write test $(date -u)" | rclone rcat "$DRIVE/.write-test" \
    && rclone deletefile "$DRIVE/.write-test" \
    || { echo "!!! cannot write to $DRIVE: is the rclone remote in /root/.config/rclone/rclone.conf?"; exit 1; }
  echo "   backup ok: wrote and deleted a test file"
  if tr '\0' '\n' < /proc/1/environ 2>/dev/null | grep -q '^CONTAINER_API_KEY=' || [ -n "${CONTAINER_API_KEY:-}" ]; then
    echo "   this instance can stop itself at the end (CONTAINER_API_KEY present)"
  else
    echo "   !!! no CONTAINER_API_KEY: the instance will NOT stop itself; stop it in the console when done"
  fi
fi

step "uv (Python package manager)"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh >"$WORK/uv.log" 2>&1
export PATH="$HOME/.local/bin:$PATH"
uv --version || { echo "!!! uv did not install; see $WORK/uv.log"; exit 1; }

step "fetching the film ($REPO @ $REF)"
cd "$WORK" || exit 1
[ -d repo ] || git clone -q "$REPO" repo || { echo "!!! git clone failed"; exit 1; }
cd repo || exit 1
# shellcheck disable=SC2015
git fetch -q origin "$REF" && git checkout -q FETCH_HEAD || { echo "!!! no such branch or commit: $REF"; exit 1; }
git log -1 --format='   commit %h  %s'
if [ ! -d movie_as_code ]; then        # a film in its own repository: fetch the kit next to it
  [ -d kit ] || git clone -q --depth 1 https://github.com/praveenchandrahas/Movie-as-Code.git kit
  export PYTHONPATH="$PWD/kit"
  GPU_PY=kit/cloud/gpu.py
else
  GPU_PY=cloud/gpu.py
fi

# Blender is one 402 MB wheel. Fetch it with curl, so a slow host is caught in about 30 s (it gives up below 3 MB/s,
# where the download alone would take over 2 minutes); film II lost 8 minutes of a test to a slow host.
BPY_WHL=bpy-5.2.5-cp313-cp313-manylinux_2_28_x86_64.whl
BPY_URL=https://files.pythonhosted.org/packages/25/17/4ec66bb06c5d072cf4c516eaf04826209f704cf5f5b968480ee401ce1e2d/$BPY_WHL
BPY_SHA=bdfd52f74bcf828b5f22186a93cd0a050300f1c8109b6d768b493b152ce51106
step "downloading Blender 5.2.5 (402 MB)"
if [ ! -f "$WORK/$BPY_WHL" ]; then
  ( while [ -f "$STATUS" ]; do
      sz=$(stat -c %s "$WORK/$BPY_WHL.part" 2>/dev/null || echo 0)
      echo "downloading Blender: $(( sz / 1000000 )) of 402 MB" > "$STATUS"; sleep 5
    done ) &
  DL=$!
  if ! curl -fsSL --speed-limit 3000000 --speed-time 30 -o "$WORK/$BPY_WHL.part" "$BPY_URL"; then
    echo "!!! The Blender download failed or ran under 3 MB/s for 30 s: this host's internet is too slow."
    echo "!!! Destroy the instance and pick one with 500 Mbps or more download."
    kill $DL 2>/dev/null; exit 1
  fi
  kill $DL 2>/dev/null; wait $DL 2>/dev/null
  mv "$WORK/$BPY_WHL.part" "$WORK/$BPY_WHL"
fi
echo "$BPY_SHA  $WORK/$BPY_WHL" | sha256sum -c --quiet || { echo "!!! the Blender download is corrupt"; rm -f "$WORK/$BPY_WHL"; exit 1; }
echo "   download ok, checksum ok"

step "Python 3.13 with Blender, numpy, OpenEXR, OpenCV"
[ -d .venv ] || uv venv -q -p 3.13 .venv >"$WORK/venv.log" 2>&1 || { echo "!!! no Python 3.13 environment; see $WORK/venv.log"; exit 1; }
uv pip install -q --python .venv/bin/python "$WORK/$BPY_WHL" numpy scipy OpenEXR opencv-python-headless Pillow \
  >>"$WORK/venv.log" 2>&1 || { echo "!!! bpy did not install; see $WORK/venv.log"; exit 1; }
.venv/bin/python -c "import bpy; print('   Blender', bpy.app.version_string)"

SETUP=$(( $(date +%s) - T0 ))
rm -f "$STATUS"; kill $HB 2>/dev/null; wait $HB 2>/dev/null
ARGS=("$MODE" "$FILM" --price "$PRICE" --booted-min "$BOOTED" --spent "$SPENT" --cap "$CAP" --minutes "$MINUTES"
      --samples "$SAMPLES" --setup-sec "$SETUP" --out "$WORK/frames" "${EXTRA[@]}")
if [ "$MODE" = test ]; then
  echo; echo "-- setup took $(elapsed) (\$$(money)). Starting the test."
  .venv/bin/python "$GPU_PY" "${ARGS[@]}"
  code=$?
  echo; echo "finished at $(elapsed), about \$$(money) on this machine. Logs: $WORK/frames"
  echo ">>> When you have the result, DESTROY THE INSTANCE (stop is not enough: the disk still bills)."
  exit $code
fi
echo; echo "-- setup took $(elapsed) (\$$(money)). Starting the render in the background."
nohup .venv/bin/python "$GPU_PY" "${ARGS[@]}" >>"$WORK/render.log" 2>&1 &
sleep 5
pgrep -f "cloud/gpu.py render" >/dev/null || { echo "!!! the render did not start:"; tail -20 "$WORK/render.log"; exit 1; }
echo "   running. Follow it:  tail -f $WORK/render.log     Status: $WORK/frames/status.json"
echo "   Finished scenes have a DONE file in $WORK/frames/SCENE/ and can be downloaded while the rest render."
