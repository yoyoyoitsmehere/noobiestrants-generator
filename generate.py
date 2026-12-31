import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

def run(args):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(args, check=True)

paragraphs = [p.strip().replace("\n", " ") for p in (ROOT / "story.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]
if not paragraphs:
    raise SystemExit("story.txt is empty")

narration = " ".join(paragraphs)
audio = OUT / "voice.mp3"
scene_video = OUT / "scene.mp4"
final_video = OUT / "noobiestrants-short.mp4"
captions = OUT / "captions.srt"

# Edge TTS accepts whole-number percentages only; +4% is the closest supported speed to 1.035x.
run([sys.executable, "-m", "edge_tts", "--voice", "en-US-AndrewNeural", "--rate=+4%", "--text", narration, "--write-media", str(audio)])

# Render a short looping 3D shot first, to benchmark the free CPU runner.
run(["blender", "-b", "-t", "2", "--python", str(ROOT / "blender_scene.py"), "--", str(scene_video)])

duration = float(subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1", str(audio)
], text=True).strip())

weights = [max(1, len(p.split())) for p in paragraphs]
total_words = sum(weights)
cursor = 0.0

def stamp(value):
    ms = int(round(value * 1000))
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

with captions.open("w", encoding="utf-8") as handle:
    for index, (paragraph, weight) in enumerate(zip(paragraphs, weights), 1):
        start = cursor
        cursor += duration * weight / total_words
        handle.write(f"{index}\n{stamp(start)} --> {stamp(cursor)}\n{paragraph.upper()}\n\n")

subtitle_filter = f"subtitles={captions.as_posix()}:force_style='FontName=DejaVu Sans,FontSize=22,Bold=1,PrimaryColour=&H0000D7FF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=105'"
run([
    "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(scene_video), "-i", str(audio),
    "-vf", subtitle_filter, "-t", f"{duration:.3f}", "-r", "24",
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
    str(final_video)
])
print(f"Finished: {final_video}")
