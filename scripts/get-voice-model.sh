#!/bin/bash
# Downloads the Kokoro-82M text-to-speech model (about 355 MB, Apache-2.0) into ./models and checks it.
# Only needed for the optional voice-over (python -m movie_as_code.voice).
set -euo pipefail
cd "$(dirname "$0")/.."   # the repository root: models/ lives there
mkdir -p models
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ -f "models/$f" ]; then
    echo "models/$f already here"
  else
    echo "downloading $f ..."
    curl -fL --progress-bar -o "models/$f" "$base/$f"
  fi
done
(cd models && sha256sum -c ../scripts/voice-model.sha256)
