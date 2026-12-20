# AGENTS.md — The Overlooked Reality ($0 Cloud Pipeline)

## Hard Constraints
- Budget: $0.00. NO paid APIs (no fal.ai, ElevenLabs, Runway, OpenAI, Kling).
- NO multi-agent fan-outs. Single serial execution only.
- NEVER scan `build_tmp/`, `media/`, `renders/`, `music/`, `audio_overrides/`, or binary assets (`.mp4`, `.mp3`, `.wav`, `.onnx`).
- `episode_01.json` is the active source of truth (or the explicit `--manifest` passed to `workflow_dispatch`). Do NOT re-read full OpenMontage `skills/` docs.

## Architecture & Stack
- **Orchestration:** GitHub Actions (`.github/workflows/render-episode.yml`) via manual `workflow_dispatch`.
- **Narration:** `piper-tts` (`en_US-lessac-medium.onnx`) with dual `archivist` / `clerk` pacing profiles, `normalize_narration()` (years/times/dates), `0.25s` tail pad (`apad`) at `22050` Hz mono PCM, and optional `audio_overrides/shot_XX.{wav,mp3}` stem overrides.
- **Motion / Maps:** `manim_scenes.py` in repo root (`DelawareIceBlockadeMap`, `TrentonMarchMap`), held on final frame via `tpad=stop_mode=clone` inside the `2.39:1` letterbox safe zone.
- **Cinematic Assembly / Mix:** `ffmpeg` + `ffprobe` — manifest `motion` presets, white flash + sub-bass boom on `hard_punch_in` / Manim reveals, film grain, vignette, continuous `2.39:1` letterbox, and `sidechaincompress` ducking with `normalize=0`.
- **Storage:** Google Drive via `rclone` (`RCLONE_CONF` secret): pull `gdrive:OverlookedReality/Music` and optional `gdrive:OverlookedReality/Audio/ep01`; push `renders/` to `gdrive:OverlookedReality/Renders`. When `RCLONE_CONF` is unset, skip Drive sync and output to GitHub Artifacts.

## Execution & QA Protocol
1. Read only the target manifest and the specific file being patched.
2. Edit `build_episode.py`, `manim_scenes.py`, or `.github/workflows/render-episode.yml` with minimal diffs.
3. Run `--smoke-test` (first 2 shots) before any full episode render.
4. Verify non-zero duration and both video/audio streams via `ffprobe`; report pass/fail and exact failing step only.
