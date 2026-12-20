# AGENTS.md — The Overlooked Reality ($0 Cloud Pipeline)

## Hard Constraints
- Budget: $0.00. NO paid APIs (no fal.ai, ElevenLabs, Runway, OpenAI, Kling).
- NO multi-agent fan-outs. Single serial execution only.
- NEVER scan `build_tmp/`, `media/`, `renders/`, `music/`, or binary assets (`.mp4`, `.mp3`, `.wav`, `.onnx`).
- `episode_01.json` is the active source of truth (or the explicit `--manifest` passed to `workflow_dispatch`). Do NOT re-read full OpenMontage `skills/` docs.

## Architecture & Stack
- **Orchestration:** GitHub Actions (`.github/workflows/render-episode.yml`) via manual `workflow_dispatch`.
- **Narration:** `piper-tts` (`en_US-lessac-medium.onnx`), syncing each shot's duration to its `.wav` length (+0.4s buffer).
- **Motion / Maps:** `manim` (CPU render); `build_episode.py` auto-generates `manim_scenes.py` if absent for `DelawareIceBlockadeMap` and `TrentonMarchMap`.
- **Assembly / Ducking:** `ffmpeg` + `ffprobe` (`sidechaincompress` ducking under narration; `-22 dB` target, swelling on pauses).
- **Storage:** Google Drive via `rclone` (`RCLONE_CONF` secret): pull `gdrive:OverlookedReality/Music` and push `renders/` to `gdrive:OverlookedReality/Renders`. If `RCLONE_CONF` is unset, skip Drive sync and keep outputs in GitHub Artifacts.

## Execution & QA Protocol
1. Read only the target manifest and the specific file being patched.
2. Edit `build_episode.py`, `manim_scenes.py`, or `.github/workflows/render-episode.yml` with minimal diffs.
3. Run `--smoke-test` (first 2 shots) before any full episode render.
4. Verify non-zero duration and both video/audio streams via `ffprobe`; report pass/fail and exact failing step only.
