import argparse
import json
import re
import subprocess
import urllib.request
from pathlib import Path

WORKDIR = Path("build_tmp")
ASSETS_DIR = WORKDIR / "assets"
AUDIO_DIR = WORKDIR / "audio"
SUBS_DIR = WORKDIR / "subs"
CLIPS_DIR = WORKDIR / "clips"
OUT_DIR = Path("renders")

FPS = 30
LETTERBOX_RATIO = 0.11  # ~2.39:1 cinemascope bars
OVERRIDE_EXTS = (".wav", ".mp3", ".m4a", ".ogg")

COLOR_GRADES = {
    "warm_gold": "eq=contrast=1.08:saturation=1.18:brightness=0.02,colorbalance=rs=.08:gs=.04:bs=-.06",
    "chiaroscuro_night": "eq=contrast=1.35:saturation=0.55:brightness=-0.12,colorbalance=rs=-.05:gs=-.02:bs=.08",
    "chiaroscuro_blue": "eq=contrast=1.28:saturation=0.65:brightness=-0.08,colorbalance=rs=-.08:gs=.00:bs=.14",
    "predawn_steel": "eq=contrast=1.20:saturation=0.40:brightness=-0.05,colorbalance=rs=-.04:gs=.02:bs=.10",
}

# In Piper, length_scale > 1.0 slows speech for natural documentary pacing
SPEAKER_PROFILES = {
    "archivist": {
        "length_scale": "1.12",
        "noise_scale": "0.62",
        "noise_w": "0.78",
        "sentence_silence": "0.42",
    },
    "clerk": {
        "length_scale": "1.03",
        "noise_scale": "0.70",
        "noise_w": "0.86",
        "sentence_silence": "0.28",
    },
}


def run(cmd):
    print(">>", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)


def get_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ]).decode().strip()
    return float(out)


def validate_manifest(manifest: dict):
    warnings = []
    for shot in manifest.get("shots", []):
        sid = shot.get("id")
        speaker = shot.get("speaker", "archivist")
        spoken = shot.get("spoken") or shot.get("narration", "")
        words = spoken.split()
        if not spoken:
            warnings.append(f"Shot {sid}: missing 'spoken' text")
        if re.search(r"\d", spoken):
            warnings.append(f"Shot {sid}: raw digits found in 'spoken' ({spoken!r})")
        if len(words) > 22:
            warnings.append(f"Shot {sid}: 'spoken' exceeds 22 words ({len(words)})")
        if speaker == "clerk" and len(words) > 14:
            warnings.append(f"Shot {sid}: clerk turn exceeds 14 words ({len(words)})")
    if warnings:
        for w in warnings:
            print(f"MANIFEST QA WARN: {w}")
    else:
        print("MANIFEST QA PASS: role pacing and spoken-text checks clean.")


def find_audio_override(sid: int, episode_id: str) -> Path | None:
    search_dirs = [Path("audio_overrides")]
    if episode_id:
        search_dirs.append(Path("audio_overrides") / episode_id)
    for folder in search_dirs:
        if not folder.exists():
            continue
        for ext in OVERRIDE_EXTS:
            candidate = folder / f"shot_{sid:02d}{ext}"
            if candidate.exists() and candidate.stat().st_size > 1000:
                return candidate
    return None


def pick_piper_model(speaker: str, default_model: str) -> str:
    custom = Path("models") / f"{speaker}.onnx"
    custom_cfg = Path("models") / f"{speaker}.onnx.json"
    if custom.exists() and custom_cfg.exists() and custom.stat().st_size > 10000:
        return str(custom)
    return default_model


def ensure_boom_wav() -> Path:
    boom_path = AUDIO_DIR / "sfx_boom.wav"
    if not boom_path.exists():
        run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=56:duration=0.52",
            "-af", "afade=t=in:st=0:d=0.015,afade=t=out:st=0.08:d=0.44,volume=0.55",
            "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", str(boom_path)
        ])
    return boom_path


def ensure_wind_wav() -> Path:
    wind_path = AUDIO_DIR / "sfx_wind.wav"
    if not wind_path.exists():
        run([
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "anoisesrc=color=pink:sample_rate=22050:duration=30:amplitude=0.35",
            "-af", "highpass=f=180,lowpass=f=850,tremolo=f=0.16:d=0.60,volume=0.45",
            "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", str(wind_path)
        ])
    return wind_path


def finalize_shot_audio(
    raw_audio: Path,
    out_wav: Path,
    pause_before: float,
    pause_after: float,
    impact: bool = False,
):
    pre_ms = int(round(max(0.0, pause_before) * 1000))
    delay_part = f"adelay=delays={pre_ms}:all=1," if pre_ms > 0 else ""
    vox_chain = (
        f"aresample=22050,aformat=channel_layouts=mono,highpass=f=75,"
        f"{delay_part}apad=pad_dur={max(0.0, pause_after):.3f}"
    )

    if impact and pre_ms >= 300:
        boom_wav = ensure_boom_wav()
        run([
            "ffmpeg", "-y", "-i", str(raw_audio), "-i", str(boom_wav),
            "-filter_complex",
            f"[0:a]{vox_chain}[vox];"
            f"[1:a]aresample=22050,aformat=channel_layouts=mono[sfx];"
            f"[vox][sfx]amix=inputs=2:duration=first:normalize=0[aout]",
            "-map", "[aout]", "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)
        ])
    else:
        run([
            "ffmpeg", "-y", "-i", str(raw_audio),
            "-af", vox_chain,
            "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)
        ])


def synth_shot_audio(
    shot: dict,
    out_wav: Path,
    default_model: str,
    episode_id: str,
) -> tuple[str, float, float, float]:
    sid = shot["id"]
    speaker = shot.get("speaker", "archivist")
    speaker_id = shot.get("speaker_id")
    spoken = shot.get("spoken") or shot.get("narration", "")
    pause_before = float(shot.get("pause_before", 0.0))
    pause_after = float(shot.get("pause_after", 0.65))
    impact = bool(shot.get("impact", False)) or (shot.get("motion") == "hard_punch_in") or (shot.get("source_type") == "manim")

    if impact and pause_before < 0.45:
        pause_before = 0.50

    override = find_audio_override(sid, episode_id)
    if override is not None:
        raw_audio = override
        source_label = f"override:{override.name}"
    else:
        raw_audio = out_wav.with_name(f"{out_wav.stem}_raw.wav")
        model_path = pick_piper_model(speaker, default_model)
        profile = SPEAKER_PROFILES.get(speaker, SPEAKER_PROFILES["archivist"])
        cmd = [
            "piper",
            "--model", model_path,
            "--output_file", str(raw_audio),
            "--length-scale", profile["length_scale"],
            "--noise-scale", profile["noise_scale"],
            "--noise-w", profile["noise_w"],
            "--sentence-silence", profile["sentence_silence"],
        ]
        if speaker_id is not None:
            cmd.extend(["--speaker", str(speaker_id)])

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        proc.communicate(input=spoken.replace("—", ", ").encode("utf-8"))
        if proc.returncode != 0:
            raise RuntimeError(f"Piper TTS failed for shot {sid}")
        source_label = f"piper:{Path(model_path).name}"

    raw_dur = get_duration(raw_audio)
    finalize_shot_audio(raw_audio, out_wav, pause_before, pause_after, impact=impact)
    total_dur = get_duration(out_wav)
    return source_label, raw_dur, pause_before, total_dur


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    cs_total = int(round(sec * 100))
    h, rem = divmod(cs_total, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _clean_ass_text(text: str) -> str:
    return text.replace("{", "").replace("}", "").replace("\n", " ").strip()


def _chunk_caption(text: str, max_words: int = 6) -> list[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text]
    chunks = [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]
    # Rebalance a 1-word trailing orphan
    if len(chunks) > 1 and len(chunks[-1].split()) == 1:
        prev_words = chunks[-2].split()
        chunks[-1] = f"{prev_words.pop()} {chunks[-1]}"
        chunks[-2] = " ".join(prev_words)
    return chunks


def write_shot_ass(
    ass_path: Path,
    res: list[int],
    speaker: str,
    caption: str,
    chapter_label: str | None,
    speech_start: float,
    speech_end: float,
    total_dur: float,
):
    w, h = res
    style_name = "Clerk" if speaker == "clerk" else "Archivist"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Archivist,DejaVu Sans,42,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,120,120,38,1
Style: Clerk,DejaVu Sans,42,&H008AE6FD,&H008AE6FD,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,120,120,38,1
Style: Chapter,DejaVu Sans,26,&H00E1D5CB,&H00E1D5CB,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,1,1,7,96,96,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    if chapter_label:
        ch_end = min(max(0.5, total_dur - 0.15), 4.5)
        events.append(
            f"Dialogue: 1,{_fmt_ass_time(0.15)},{_fmt_ass_time(ch_end)},Chapter,,0,0,0,,{_clean_ass_text(chapter_label.upper())}"
        )

    chunks = _chunk_caption(_clean_ass_text(caption), max_words=6)
    span = max(0.4, speech_end - speech_start)
    total_chars = max(1, sum(len(c) for c in chunks))
    cursor = speech_start
    for idx, chunk in enumerate(chunks):
        seg = span * (len(chunk) / total_chars)
        end = speech_end if idx == len(chunks) - 1 else min(speech_end, cursor + seg)
        events.append(
            f"Dialogue: 0,{_fmt_ass_time(cursor)},{_fmt_ass_time(end)},{style_name},,0,0,0,,{chunk}"
        )
        cursor = end

    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def download_image(url: str, dest: Path, fallback: Path | None = None):
    if dest.exists() and dest.stat().st_size > 1000:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "OverlookedRealityBot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
            f.write(resp.read())
    except Exception as exc:
        print(f"WARN: failed to fetch {url} ({exc})")
        if fallback and fallback.exists() and fallback.stat().st_size > 1000:
            dest.write_bytes(fallback.read_bytes())
            print(f"WARN: using fallback image {fallback} for {dest}")
        else:
            raise


def render_manim_scene(scene_name: str, duration: float, dest: Path, ass_path: Path, res: list[int]):
    manim_file = Path("manim_scenes.py")
    if not manim_file.exists():
        raise FileNotFoundError("manim_scenes.py not found in repository root.")

    w, h = res
    bar_h = int(h * LETTERBOX_RATIO)
    run(["manim", "-qm", "--format=mp4", str(manim_file), scene_name, "-o", dest.name])
    rendered = next(Path("media/videos").rglob(dest.name), None)
    if rendered is None:
        raise FileNotFoundError(f"Rendered Manim clip {dest.name} not found under media/videos.")

    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase:out_range=tv,crop={w}:{h},"
        f"fps={FPS},setsar=1,tpad=stop_mode=clone:stop_duration=60,"
        f"noise=alls=5:allf=t+u,"
        f"drawbox=x=0:y=0:w={w}:h={bar_h}:color=black@0.98:t=fill,"
        f"drawbox=x=0:y={h-bar_h}:w={w}:h={bar_h}:color=black@0.98:t=fill,"
        f"fade=t=in:st=0:d=0.18:color=black,"
        f"ass={ass_path.as_posix()},setsar=1,format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-i", str(rendered),
        "-vf", vf, "-t", f"{duration:.3f}",
        "-r", str(FPS), "-video_track_timescale", "15360",
        "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-level", "4.0",
        "-an", str(dest)
    ])


def build_image_clip(
    img_path: Path,
    duration: float,
    grade_key: str,
    motion: str,
    out_clip: Path,
    ass_path: Path,
    res: list[int],
):
    w, h = res
    grade = COLOR_GRADES.get(grade_key, COLOR_GRADES["chiaroscuro_blue"])
    bar_h = int(h * LETTERBOX_RATIO)
    frames = max(1, int(round(duration * FPS)))

    if motion == "hard_punch_in":
        zp = "z='if(lte(on,10),1.0+0.022*on,min(1.22+0.0004*(on-10),1.28))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        fade = "fade=t=in:st=0:d=0.14:color=white"
    elif motion == "slow_zoom_out":
        zp = "z='if(eq(on,1),1.18,max(1.0,zoom-0.0009))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        fade = "fade=t=in:st=0:d=0.18:color=black"
    elif motion == "slow_pan_left":
        zp = f"z='1.14':x='(iw-iw/zoom)*(1-min(on/{frames},1))':y='ih/2-(ih/zoom/2)'"
        fade = "fade=t=in:st=0:d=0.18:color=black"
    elif motion == "slow_pan_right":
        zp = f"z='1.14':x='(iw-iw/zoom)*min(on/{frames},1)':y='ih/2-(ih/zoom/2)'"
        fade = "fade=t=in:st=0:d=0.18:color=black"
    else:
        zp = "z='min(zoom+0.0009,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        fade = "fade=t=in:st=0:d=0.18:color=black"

    vf = (
        f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase:out_range=tv,crop={w*2}:{h*2},"
        f"zoompan={zp}:d={frames}:s={w}x{h}:fps={FPS},"
        f"{grade},noise=alls=6:allf=t+u,vignette=PI/5,"
        f"drawbox=x=0:y=0:w={w}:h={bar_h}:color=black@0.98:t=fill,"
        f"drawbox=x=0:y={h-bar_h}:w={w}:h={bar_h}:color=black@0.98:t=fill,"
        f"{fade},ass={ass_path.as_posix()},setsar=1,format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(img_path),
        "-vf", vf, "-t", f"{duration:.3f}",
        "-r", str(FPS), "-video_track_timescale", "15360",
        "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-level", "4.0",
        "-an", str(out_clip)
    ])


def verify_output(out_path: Path) -> float:
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(out_path)
    ]).decode()
    data = json.loads(probe)
    codec_types = {s.get("codec_type") for s in data.get("streams", [])}
    if "video" not in codec_types or "audio" not in codec_types:
        raise RuntimeError(f"QA FAIL: missing video/audio stream in {out_path} ({sorted(codec_types)})")
    duration = float(data.get("format", {}).get("duration", 0.0))
    if duration <= 0.0:
        raise RuntimeError(f"QA FAIL: invalid duration {duration}s in {out_path}")
    return duration


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="episode_01.json")
    parser.add_argument("--piper-model", default="en_US-lessac-medium.onnx")
    parser.add_argument("--music", default="music/tense_winter_strings.mp3")
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()

    for d in (ASSETS_DIR, AUDIO_DIR, SUBS_DIR, CLIPS_DIR, OUT_DIR):
        d.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    validate_manifest(manifest)

    episode_id = manifest.get("episode_id", "")
    shots = manifest["shots"][:2] if args.smoke_test else manifest["shots"]
    res = manifest.get("resolution", [1920, 1080])

    clip_list = []
    wav_list = []
    first_img = ASSETS_DIR / "shot_01.jpg"

    for shot in shots:
        sid = shot["id"]
        speaker = shot.get("speaker", "archivist")
        wav_path = AUDIO_DIR / f"shot_{sid:02d}.wav"
        ass_path = SUBS_DIR / f"shot_{sid:02d}.ass"
        clip_path = CLIPS_DIR / f"shot_{sid:02d}.mp4"

        source_label, raw_dur, speech_start, total_dur = synth_shot_audio(
            shot, wav_path, args.piper_model, episode_id
        )
        speech_end = min(total_dur, speech_start + raw_dur)
        print(
            f"SHOT {sid:02d} [{speaker}] source={source_label} "
            f"pre={speech_start:.2f}s speech={raw_dur:.2f}s total={total_dur:.2f}s"
        )

        caption = shot.get("caption") or shot.get("narration", "")
        write_shot_ass(
            ass_path, res, speaker, caption, shot.get("chapter_label"),
            speech_start, speech_end, total_dur
        )

        if shot["source_type"] == "manim":
            render_manim_scene(shot["scene"], total_dur, clip_path, ass_path, res)
        else:
            img_path = ASSETS_DIR / f"shot_{sid:02d}.jpg"
            fallback_path = first_img if img_path != first_img and first_img.exists() else None
            download_image(shot["url"], img_path, fallback=fallback_path)
            build_image_clip(
                img_path, total_dur, shot.get("grade", "chiaroscuro_blue"),
                shot.get("motion", "slow_zoom_in"), clip_path, ass_path, res
            )

        clip_list.append(clip_path)
        wav_list.append(wav_path)

    v_txt = WORKDIR / "videos.txt"
    v_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in clip_list), encoding="utf-8")
    a_txt = WORKDIR / "audios.txt"
    a_txt.write_text("\n".join(f"file '{w.resolve()}'" for w in wav_list), encoding="utf-8")

    raw_vid = WORKDIR / "raw_video.mp4"
    full_vox = WORKDIR / "full_vox.wav"
    wind_wav = ensure_wind_wav()

    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(v_txt), "-c", "copy", str(raw_vid)])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(a_txt), "-c", "copy", str(full_vox)])

    final_out = OUT_DIR / ("smoke_test.mp4" if args.smoke_test else "final.mp4")

    if Path(args.music).exists():
        run([
            "ffmpeg", "-y", "-i", str(raw_vid), "-i", str(full_vox),
            "-stream_loop", "-1", "-i", args.music,
            "-stream_loop", "-1", "-i", str(wind_wav),
            "-filter_complex",
            "[1:a]aresample=22050,aformat=channel_layouts=mono,asplit=2[vox][sc];"
            "[2:a]aresample=22050,aformat=channel_layouts=mono,volume=-11dB[bg];"
            "[bg][sc]sidechaincompress=threshold=0.03:ratio=8:attack=35:release=650[duck];"
            "[3:a]aresample=22050,aformat=channel_layouts=mono,volume=-25dB[wind];"
            "[vox][duck][wind]amix=inputs=3:duration=first:dropout_transition=2:normalize=0[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_out)
        ])
    else:
        run([
            "ffmpeg", "-y", "-i", str(raw_vid), "-i", str(full_vox),
            "-stream_loop", "-1", "-i", str(wind_wav),
            "-filter_complex",
            "[1:a]aresample=22050,aformat=channel_layouts=mono[vox];"
            "[2:a]aresample=22050,aformat=channel_layouts=mono,volume=-25dB[wind];"
            "[vox][wind]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_out)
        ])

    final_dur = verify_output(final_out)
    print(f"QA PASS: {final_out} rendered successfully ({final_dur:.2f}s)")


if __name__ == "__main__":
    main()
