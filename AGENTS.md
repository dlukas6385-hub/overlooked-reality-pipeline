# AGENTS.md — The Overlooked Reality ($0 Cloud Pipeline)

## Hard Constraints
- Budget: $0.00. NO paid APIs (no fal.ai, ElevenLabs, Runway, OpenAI, Kling).
- NO multi-agent fan-outs. Single serial execution only.
- NEVER scan `build_tmp/`, `media/`, `renders/`, `music/`, `audio_overrides/`, `models/`, or binary assets (`.mp4`, `.mp3`, `.wav`, `.m4a`, `.ogg`, `.onnx`).
- `episode_01.json` is the active source of truth (or the explicit `--manifest` passed to `workflow_dispatch`). Do NOT re-read full OpenMontage `skills/` docs.

## Architecture & Stack
- **Orchestration:** GitHub Actions (`.github/workflows/render-episode.yml`) via manual `workflow_dispatch`.
- **Audio-First Voice Ladder:** Checks `audio_overrides/shot_XX.{wav,mp3,m4a,ogg}` first (Tier 1 phone recordings or Tier 2 Colab stems). Falls back to `piper-tts` using `models/{speaker}.onnx` if present, else `en_US-lessac-medium.onnx` (`length_scale`: `1.12` archivist / `1.03` clerk, with `--sentence-silence`).
- **Role Rules:** `clerk` reacts, questions, and misguesses only (≤14 words). `archivist` delivers all facts, twists, quotes, and closers. Keep `caption` (display numbers) separate from `spoken` (fully spelled out, no raw digits).
- **Motion / Maps:** `manim_scenes.py` in repo root (`DelawareIceBlockadeMap`, `TrentonMarchMap`), held on final frame via `tpad=stop_mode=clone` inside the `2.39:1` letterbox safe zone.
- **Cinematic Assembly / Mix:** `ffmpeg` + `ffprobe` — ASS subtitles and act labels inside the `2.39:1` letterbox bars (speaker-tinted), `pause_before` sub-bass boom clearance, variable `pause_after` reveals, procedural pink-noise winter wind bed (`-25 dB`), and `sidechaincompress` ducking with `asplit=2` and `normalize=0`.
- **Storage:** Google Drive via `rclone` (`RCLONE_CONF` secret): pull `Music/`, `Audio/ep01/`, and `Models/`; push `renders/` to `Renders/`. Skip cleanly and use GitHub Artifacts when `RCLONE_CONF` is unset.

## Execution & QA Protocol
1. Read only the target manifest and the specific file being patched.
2. Edit `build_episode.py`, `manim_scenes.py`, or `.github/workflows/render-episode.yml` with minimal diffs.
3. Run `--smoke-test` (first 2 shots) before any full episode render.
4. Confirm `MANIFEST QA PASS`, non-zero duration, and both video/audio streams via `ffprobe`; report pass/fail and exact failing step only.
