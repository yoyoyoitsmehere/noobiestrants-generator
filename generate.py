import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

def run(args, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(args, check=True, **kwargs)

paragraphs = [p.strip().replace("\n", " ") for p in (ROOT / "story.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]
if not paragraphs:
    raise SystemExit("story.txt is empty")

narration = " ".join(paragraphs)
audio = OUT / "voice.mp3"
scene_video = OUT / "scene.mp4"
scene_frames = OUT / "scene_"
final_video = OUT / "noobiestrants-short.mp4"
captions = OUT / "captions.srt"

# Prefer Andrew Neural. If Microsoft's free endpoint blocks cloud runners, use Piper locally.
try:
    run([sys.executable, "-m", "edge_tts", "--voice", "en-US-AndrewNeural", "--rate=+4%", "--text", narration, "--write-media", str(audio)])
except subprocess.CalledProcessError:
    print("Edge TTS was unavailable; switching to free local Piper voice.", flush=True)
    model = OUT / "en_US-ryan-medium.onnx"
    config = OUT / "en_US-ryan-medium.onnx.json"
    base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/"
    if not model.exists():
        urllib.request.urlretrieve(base + "en_US-ryan-medium.onnx", model)
    if not config.exists():
        urllib.request.urlretrieve(base + "en_US-ryan-medium.onnx.json", config)
    wav = OUT / "voice.wav"
    run(["piper", "--model", str(model), "--config", str(config), "--output_file", str(wav)], input=narration, text=True)
    run(["ffmpeg", "-y", "-i", str(wav), "-filter:a", "atempo=1.04", "-b:a", "192k", str(audio)])

# Render the animated 3D shot. Remove stale frames so a partial render cannot pass validation.
for old_frame in OUT.glob("scene_*.png"):
    old_frame.unlink()

run(["blender", "-b", "-t", "2", "--python", str(ROOT / "blender_scene.py"), "--", str(scene_video)])

frame_files = sorted(OUT.glob("scene_*.png"))
if len(frame_files) != 96:
    raise RuntimeError(
        f"Blender did not produce all 96 scene frames (found {len(frame_files)}). "
        "Check the Blender log above; refusing to assemble an incomplete video."
    )

run([
    "ffmpeg", "-y", "-framerate", "24", "-start_number", "1",
    "-i", str(scene_frames) + "%04d.png",
    "-frames:v", "96", "-c:v", "libx264", "-preset", "ultrafast",
    "-crf", "24", "-pix_fmt", "yuv420p", str(scene_video)
])

duration = float(subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1", str(audio)
], text=True).strip())

# Keep captions short: showing a full paragraph at once makes the screen unreadable.
words = narration.split()
if not words:
    raise SystemExit("No narration words were generated")
caption_chunks = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
total_words = len(words)
cursor = 0.0

def stamp(value):
    ms = int(round(value * 1000))
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

with captions.open("w", encoding="utf-8") as handle:
    for index, chunk in enumerate(caption_chunks, 1):
        start = cursor
        cursor += duration * len(chunk.split()) / total_words
        handle.write(f"{index}\n{stamp(start)} --> {stamp(cursor)}\n{chunk.upper()}\n\n")

subtitle_filter = f"subtitles={captions.as_posix()}:force_style='FontName=DejaVu Sans,FontSize=14,Bold=1,PrimaryColour=&H0000D7FF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=105'"
run([
    "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(scene_video), "-i", str(audio),
    "-vf", subtitle_filter, "-t", f"{duration:.3f}", "-r", "24",
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
    str(final_video)
])
print(f"Finished: {final_video}")
