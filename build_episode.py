import argparse
import json
import re
import subprocess
import urllib.request
from pathlib import Path

WORKDIR = Path("build_tmp")
ASSETS_DIR = WORKDIR / "assets"
AUDIO_DIR = WORKDIR / "audio"
CLIPS_DIR = WORKDIR / "clips"
OUT_DIR = Path("renders")

COLOR_GRADES = {
    "warm_gold": "eq=contrast=1.08:saturation=1.18:brightness=0.02,colorbalance=rs=.08:gs=.04:bs=-.06",
    "chiaroscuro_night": "eq=contrast=1.35:saturation=0.55:brightness=-0.12,colorbalance=rs=-.05:gs=-.02:bs=.08",
    "chiaroscuro_blue": "eq=contrast=1.28:saturation=0.65:brightness=-0.08,colorbalance=rs=-.08:gs=.00:bs=.14",
    "predawn_steel": "eq=contrast=1.20:saturation=0.40:brightness=-0.05,colorbalance=rs=-.04:gs=.02:bs=.10",
}

SPEAKER_PROFILES = {
    "archivist": {"length_scale": "0.96", "noise_scale": "0.75", "noise_w": "0.85"},
    "clerk": {"length_scale": "0.90", "noise_scale": "0.85", "noise_w": "0.95"},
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


def normalize_narration(text: str) -> str:
    replacements = [
        (r"\b3:00\s*AM\b", "three in the morning"),
        (r"\b8:00\s*AM\b", "eight a.m."),
        (r"\bDecember\s+26\b", "December twenty-sixth"),
        (r"\bDec\s+25\b", "December twenty-fifth"),
    ]
    for pattern, repl in replacements:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    def _speak_year(m):
        y = int(m.group(0))
        if 1000 <= y <= 2099 and y % 100 != 0:
            return f"{y // 100} {y % 100}"
        return m.group(0)

    text = re.sub(r"\b(1[0-9]{3}|20[0-9]{2})\b", _speak_year, text)
    text = text.replace("—", ", ")
    return text


def synth_tts(text: str, out_wav: Path, model_path: str, speaker: str = "archivist", speaker_id: int | None = None):
    # Optional pre-recorded/expressive stem override from Google Drive/repo
    override = Path("audio_overrides") / out_wav.name
    if override.exists() and override.stat().st_size > 1000:
        out_wav.write_bytes(override.read_bytes())
        return

    spoken = normalize_narration(text)
    profile = SPEAKER_PROFILES.get(speaker, SPEAKER_PROFILES["archivist"])
    cmd = [
        "piper",
        "--model", model_path,
        "--output_file", str(out_wav),
        "--length-scale", profile["length_scale"],
        "--noise-scale", profile["noise_scale"],
        "--noise-w", profile["noise_w"],
    ]
    if speaker_id is not None:
        cmd.extend(["--speaker", str(speaker_id)])

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    proc.communicate(input=spoken.encode("utf-8"))
    if proc.returncode != 0:
        raise RuntimeError(f"Piper TTS failed for {out_wav}")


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


def render_manim_scene(scene_name: str, duration: float, dest: Path):
    manim_file = Path("manim_scenes.py")
    if not manim_file.exists():
        manim_file.write_text('''from manim import *
class DelawareIceBlockadeMap(Scene):
    def construct(self):
        self.camera.background_color = "#0b1320"
        title = Text("DELAWARE RIVER CROSSING — DEC 25, 1776", font_size=32, color=WHITE).to_edge(UP)
        river = Line(LEFT*6 + UP*1.5, RIGHT*6 - UP*1.5, color=BLUE_C, stroke_width=14)
        self.play(Write(title), Create(river), run_time=1.5)
        n1 = Dot(LEFT*3 + UP*0.5, color=RED); l1 = Text("BLOCKED BY ICE", font_size=20, color=RED).next_to(n1, DOWN)
        n2 = Dot(ORIGIN, color=GREEN); l2 = Text("WASHINGTON (SUCCESS)", font_size=22, color=GREEN).next_to(n2, UP)
        n3 = Dot(RIGHT*3 - UP*0.5, color=RED); l3 = Text("BLOCKED BY ICE", font_size=20, color=RED).next_to(n3, DOWN)
        self.play(FadeIn(n1, l1), FadeIn(n3, l3), run_time=1.5)
        self.play(FadeIn(n2, l2), run_time=1.5)
        self.wait(4)

class TrentonMarchMap(Scene):
    def construct(self):
        self.camera.background_color = "#0d1522"
        title = Text("9-MILE PREDAWN MARCH TO TRENTON", font_size=32, color=WHITE).to_edge(UP)
        path = Line(LEFT*4 + DOWN*1, RIGHT*4 + UP*1, color=YELLOW_B, stroke_width=6)
        start = Text("McConkey's Ferry (3:00 AM)", font_size=20, color=GREY_A).next_to(path.get_start(), DOWN)
        end = Text("Trenton (8:00 AM)", font_size=22, color=RED_B).next_to(path.get_end(), UP)
        self.play(Write(title), FadeIn(start), run_time=1.2)
        self.play(Create(path), run_time=2.5)
        self.play(FadeIn(end), run_time=1.2)
        self.wait(4)
''')
    run(["manim", "-qm", "--format=mp4", str(manim_file), scene_name, "-o", dest.name])
    rendered = next(Path("media/videos").rglob(dest.name))
    run([
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(rendered),
        "-t", f"{duration:.2f}", "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", str(dest)
    ])


def build_image_clip(img_path: Path, duration: float, grade_key: str, out_clip: Path, res):
    w, h = res
    grade = COLOR_GRADES.get(grade_key, COLOR_GRADES["chiaroscuro_blue"])
    frames = max(1, int(duration * 30))
    vf = (
        f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},"
        f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps=30,"
        f"{grade},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(img_path),
        "-vf", vf, "-t", f"{duration:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-an", str(out_clip)
    ])


def verify_output(out_path: Path) -> float:
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(out_path)
    ]).decode()
    data = json.loads(probe)
    streams = data.get("streams", [])
    codec_types = {s.get("codec_type") for s in streams}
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

    for d in (ASSETS_DIR, AUDIO_DIR, CLIPS_DIR, OUT_DIR):
        d.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(Path(args.manifest).read_text())
    shots = manifest["shots"][:2] if args.smoke_test else manifest["shots"]
    res = manifest.get("resolution", [1920, 1080])

    clip_list = []
    wav_list = []
    first_img = ASSETS_DIR / "shot_01.jpg"
    for shot in shots:
        sid = shot["id"]
        wav_path = AUDIO_DIR / f"shot_{sid:02d}.wav"
        clip_path = CLIPS_DIR / f"shot_{sid:02d}.mp4"

        speaker = shot.get("speaker", "archivist")
        speaker_id = shot.get("speaker_id")
        synth_tts(shot["narration"], wav_path, args.piper_model, speaker=speaker, speaker_id=speaker_id)
        dur = get_duration(wav_path) + 0.25  # tighter banter rhythm

        if shot["source_type"] == "manim":
            render_manim_scene(shot["scene"], dur, clip_path)
        else:
            img_path = ASSETS_DIR / f"shot_{sid:02d}.jpg"
            fallback_path = first_img if img_path != first_img and first_img.exists() else None
            download_image(shot["url"], img_path, fallback=fallback_path)
            build_image_clip(img_path, dur, shot.get("grade", "chiaroscuro_blue"), clip_path, res)

        clip_list.append(clip_path)
        wav_list.append(wav_path)

    v_txt = WORKDIR / "videos.txt"
    v_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in clip_list))
    a_txt = WORKDIR / "audios.txt"
    a_txt.write_text("\n".join(f"file '{w.resolve()}'" for w in wav_list))

    raw_vid = WORKDIR / "raw_video.mp4"
    full_vox = WORKDIR / "full_vox.wav"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(v_txt), "-c", "copy", str(raw_vid)])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(a_txt), "-c", "copy", str(full_vox)])

    final_out = OUT_DIR / ("smoke_test.mp4" if args.smoke_test else "final.mp4")

    if Path(args.music).exists():
        run([
            "ffmpeg", "-y", "-i", str(raw_vid), "-i", str(full_vox), "-stream_loop", "-1", "-i", args.music,
            "-filter_complex",
            "[2:a]volume=-10dB[bg];[bg][1:a]sidechaincompress=threshold=0.05:ratio=6:attack=50:release=400[duck];"
            "[1:a]volume=0dB[vox];[vox][duck]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_out)
        ])
    else:
        run(["ffmpeg", "-y", "-i", str(raw_vid), "-i", str(full_vox), "-c:v", "copy", "-c:a", "aac", "-shortest", str(final_out)])

    final_dur = verify_output(final_out)
    print(f"QA PASS: {final_out} rendered successfully ({final_dur:.2f}s)")


if __name__ == "__main__":
    main()
