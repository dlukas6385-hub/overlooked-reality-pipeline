# AGENTS.md — The Overlooked Reality ($0 Phone-First + Manim Factory)

## Hard Constraints
- Budget: $0.00. NO paid APIs (no fal.ai, ElevenLabs, Runway, OpenAI, Kling).
- NO multi-agent fan-outs. Single serial execution only.
- NEVER scan `build_tmp/`, `media/`, `renders/`, `music/`, `audio_overrides/`, `video_overrides/`, `models/`, or binary assets (`.mp4`, `.mp3`, `.wav`, `.m4a`, `.ogg`, `.onnx`).
- NO `rclone`, NO Termux, NO Piper TTS, and NO Ken Burns slideshow rendering in CI.
- **Naming Standard:** Never use bare `ep01`, `episode_01.json`, `final.mp4`, or `shot_01.mp4`.
  - Human title: `Ep ## — <Episode Title>`
  - Manifest / Drive folder / master export slug: `ep##_<episode_title_slug>` (e.g., `ep01_washingtons_christmas_gamble.json`)
  - Inner asset prefix: `ep##_<short_name>_<beat>` (e.g., `ep01_washington_gamble_s01_clerk.m4a`, `ep01_washington_gamble_map_delaware_ice.mp4`)
  - Shared reusable host loops (no episode #): `host_<role>_<mood>_loop.mp4`
- Active default manifest: `ep01_washingtons_christmas_gamble.json` (or the explicit `manifest` input passed to `workflow_dispatch`). Do NOT re-read full OpenMontage `skills/` docs.

## Architecture & Stack
- **Phone-First Production:** Final assembly, voice cutting, music ducking, wind ambience, and captions happen on mobile in VN Video Editor or CapCut.
- **Voice & Dialogue:** Audio-first. Record reactive `clerk` turns on phone mic (`.m4a`), pair with a contrasting calm `archivist` voice (human or external cloud-GPU TTS).
- **Visuals (Clip Economy):**
  - `hero_clip`: Animated 1st-person, 3rd-person, and wide-pullback beats created from saved style/character reference images.
  - `host_loop`: Reusable `host_clerk_skeptical_loop.mp4` / `host_archivist_neutral_loop.mp4` clips stored in Drive `SharedLoops/`.
  - `manim`: Rendered free and watermark-free in GitHub Actions from `manim_scenes.py`.
- **Role Rules:** `clerk` reacts, questions, and misguesses only (≤14 words). `archivist` delivers all facts, twists, quotes, and closers. Keep `caption` (display numbers) separate from `spoken` (fully spelled out, no raw digits).
- **GitHub Actions (`.github/workflows/render-episode.yml`):** Maps-Only Manim Factory triggered via manual `workflow_dispatch`. Outputs clean 1920×1080 / 30 fps H.264 `.mp4` map clips (no burned-in captions or audio) to GitHub Artifacts named `<episode_id>-maps`.
- **Google Drive Storage (Manual Mobile Upload):**
  - `OverlookedReality/Music/`
  - `OverlookedReality/Renders/`
  - `OverlookedReality/Inbox/`
  - `OverlookedReality/SharedLoops/`
  - `OverlookedReality/Episodes/ep##_<episode_title_slug>/{Refs,Audio,Clips,Maps}/`

## Execution & QA Protocol
1. Read only the target `ep##_<episode_title_slug>.json` manifest and the specific file being patched.
2. Edit `manim_scenes.py` or `.github/workflows/render-episode.yml` with minimal diffs.
3. Keep all Manim text and badges inside the center safe zone (`y` between `-2.6` and `+2.6`) for optional `2.39:1` letterbox framing.
4. Confirm every Manim map exports as `<export_name>` (1920×1080, 30 fps, valid video stream) into the `<episode_id>-maps` Artifact; report pass/fail and exact failing step only.
