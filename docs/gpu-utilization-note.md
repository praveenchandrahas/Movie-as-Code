# GPU Utilization Note (OptiX on Lean Procedural Scenes)

Observed on 2026-12-05 while rendering `films/horizon` (`finale`, `396` frames at `1920x1080`) on a rented 24 GB NVIDIA GPU (`OptiX`, `$0.269/hr`).

## 1. Cost-Test Sample Scaling

Even increasing sample count 4x barely changed frame time (`4.3 -> 4.4–4.7 s/frame`), showing that almost all wall-clock time was CPU overhead rather than GPU ray-tracing:

```text
-- hard frames of finale at 1920x1080, 128 samples
    finale frame 90 (film 47.21 s): 4.4 s
    finale frame 169 (film 50.50 s): 4.2 s
    finale frame 253 (film 54.00 s): 4.2 s

-- the slowest frames at 64 and 256 samples (how time grows with samples)
    finale frame 90 (film 47.21 s): 4.3 s   (64 samples)
    finale frame 90 (film 47.21 s): 4.7 s   (256 samples)
    finale frame 169 (film 50.50 s): 4.3 s  (64 samples)
    finale frame 169 (film 50.50 s): 4.4 s  (256 samples)

RESULT: {"device": "optix", "s_per_frame": {"finale": 4.3}, "ratio": {"64": 1.0, "128": 1.0, "192": 1.41, "256": 1.06}}
```

## 2. Live Render Log Excerpt

Polling `nvidia-smi` every 15 s in `cloud/gpu.py` showed VRAM repeatedly dropping to `0.0 / 24 GB` and GPU utilization hitting `0%` between short bursts of `94–99%`:

```text
  [0:05:30 | machine $0.052 | film $0.07 of $5.00 | GPU 99%, VRAM 2.7/24 GB | finale 70/396 | last frame 4.4s]
  [0:05:45 | machine $0.053 | film $0.07 of $5.00 | GPU 0%, VRAM 2.7/24 GB | finale 73/396 | last frame 4.4s]
  [0:06:00 | machine $0.054 | film $0.07 of $5.00 | GPU 10%, VRAM 0.0/24 GB | finale 77/396 | last frame 4.4s]
  [0:07:45 | machine $0.062 | film $0.08 of $5.00 | GPU 98%, VRAM 2.7/24 GB | finale 100/396 | last frame 4.5s]
  [0:08:15 | machine $0.064 | film $0.08 of $5.00 | GPU 8%, VRAM 0.4/24 GB | finale 107/396 | last frame 4.5s]
  [0:15:31 | machine $0.097 | film $0.12 of $5.00 | GPU 98%, VRAM 2.7/24 GB | finale 204/396 | last frame 4.5s]
  [0:16:01 | machine $0.099 | film $0.12 of $5.00 | GPU 0%, VRAM 1.7/24 GB | finale 210/396 | last frame 4.5s]
  [0:19:32 | machine $0.114 | film $0.13 of $5.00 | GPU 0%, VRAM 2.7/24 GB | finale 257/396 | last frame 4.5s]
```

## 3. Root Cause (Three Specific Blockers)

1. **No `sc.render.use_persistent_data = True`** (`movie_as_code/blender/common.py` / `movie_as_code/render.py`): Blender tears down and rebuilds the Cycles scene and OptiX BVH (`2.7 GB`) on the CPU between every frame, leaving the GPU idle while reloading.
2. **Synchronous CPU EXR `ZIP` compression & post-render I/O**: `bpy.ops.render.render(write_still=True)` blocks the next frame on the CPU while denoising/compressing and writing the `ZIP` OpenEXR.
3. **Single Blender worker per GPU** (`cloud/gpu.py`): `finale` uses only `2.7 / 24 GB` VRAM (`~11%`). About `3.5 s/frame` of the `4.4 s/frame` cadence is single-process CPU setup/write stalls rather than GPU ray-tracing (`~0.5–1.0 s/frame`).

## 4. Planned v0.2 Optimizations

1. Enable `sc.render.use_persistent_data = True` in `movie_as_code/blender/common.py` (verifying animated transforms and shaders still update cleanly frame to frame).
2. Add multi-worker frame-range sharding (`--workers N`, e.g., 3–4 parallel Blender processes on a 24 GB GPU when per-worker VRAM is under `6 GB`) in `cloud/gpu.py` so CPU prep/EXR-writing overlaps with GPU ray-tracing (~3x speedup and cost reduction on lean procedural scenes).
3. Benchmark `ZIP` vs `DWAA`/`PIZ` compression or async EXR output where lossless ZIP is unnecessary.
