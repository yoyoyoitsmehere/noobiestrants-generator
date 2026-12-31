# Build profile: full-length 3D story scenes, Andrew Neural narration, timed captions, and original SFX.
import math, random, struct, subprocess, sys, time, wave
from pathlib import Path

ROOT=Path(__file__).parent.resolve()
OUT=ROOT/"output"; OUT.mkdir(exist_ok=True)
def run(args, **kwargs):
    print("+"," ".join(map(str,args)),flush=True)
    subprocess.run(args,check=True,**kwargs)

paragraphs=[p.strip().replace("\n"," ") for p in (ROOT/"story.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]
if not paragraphs: raise SystemExit("story.txt is empty")
narration=" ".join(paragraphs)
raw=OUT/"voice_andrew_raw.mp3"; audio=OUT/"voice_andrew.mp3"
scene_video=OUT/"scene.mp4"; scene_frames=OUT/"scene_"
final_video=OUT/"noobiestrants-short.mp4"; captions=OUT/"captions.srt"; sfx=OUT/"sound-effects.wav"

# Andrew is required: do not silently substitute a different voice.
success=False
for attempt in range(1,4):
    try:
        run([sys.executable,"-m","edge_tts","--voice","en-US-AndrewNeural","--text",narration,"--write-media",str(raw)])
        if not raw.exists() or raw.stat().st_size<1000:
            raise RuntimeError("Andrew TTS returned an empty or invalid audio file")
        success=True; break
    except Exception as exc:
        print(f"Andrew TTS attempt {attempt}/3 failed: {exc}",flush=True)
        if attempt<3: time.sleep(8)
if not success:
    raise RuntimeError("Could not generate the required en-US-AndrewNeural voice. No substitute voice will be used.")
run(["ffmpeg","-y","-i",str(raw),"-filter:a","atempo=1.035","-b:a","192k",str(audio)])

duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],text=True).strip())
fps=24
for old in OUT.glob("scene_*.png"): old.unlink()
for old in OUT.glob("shot_*.mp4"): old.unlink()
run(["blender","-b","-t","2","--python",str(ROOT/"blender_scene.py"),"--",str(scene_video),f"{duration:.3f}"])
stills=[OUT/f"scene_{i:02d}.png" for i in range(1,8)]
for still in stills:
    if not still.exists() or still.stat().st_size<10000:
        raise RuntimeError(f"Missing or invalid storyboard frame: {still.name}")

# Turn each unique 3D storyboard image into its own moving shot using a slow camera push.
total_frames=max(7,int(duration*fps))
base_frames=total_frames//7
remainder=total_frames%7
concat_file=OUT/"shots.txt"
shot_files=[]
with concat_file.open("w",encoding="utf-8") as listing:
    for i,still in enumerate(stills):
        count=base_frames+(1 if i<remainder else 0)
        shot=OUT/f"shot_{i+1:02d}.mp4"
        shot_files.append(shot)
        direction="+" if i%2==0 else "-"
        x_expr="iw/2-(iw/zoom/2)" if direction=="+" else "iw/2-(iw/zoom/2)+iw*0.015"
        zoom=f"zoompan=z='min(zoom+0.00045,1.10)':x='{x_expr}':y='ih/2-(ih/zoom/2)':d=1:s=540x960:fps=24,format=yuv420p"
        run(["ffmpeg","-y","-loop","1","-framerate","24","-i",str(still),"-vf",zoom,
             "-frames:v",str(count),"-an","-c:v","libx264","-preset","ultrafast","-crf","23",
             "-pix_fmt","yuv420p",str(shot)])
        listing.write(f"file '{shot.as_posix()}'\\n")
run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat_file),"-c","copy",str(scene_video)])

# Create original sound design: footsteps, arcade ambience, machine beeps, door creak and glitch hits.
rate=24000
total=int(duration*rate)
mix=[0.0]*total
rng=random.Random(23)
def add_tone(start, length, f0, f1=None, volume=.12, noise=0.0):
    a=max(0,int(start*rate)); n=min(int(length*rate),total-a)
    if n<=0:return
    f1=f0 if f1 is None else f1
    phase=0.0
    for k in range(n):
        t=k/max(1,n-1); freq=f0+(f1-f0)*t
        phase += 2*math.pi*freq/rate
        env=min(1,k/(rate*.025), (n-k)/(rate*.08))
        val=(math.sin(phase)+noise*(rng.random()*2-1))*volume*max(0,env)
        mix[a+k]+=val
# quiet low arcade room tone
add_tone(0,duration,58,64,.035,.15)
# walking footsteps during opening and approach
for t in [1.0+i*.62 for i in range(max(0,int(min(duration*.28,18)/.62)))]:
    add_tone(t,.12,95,48,.20,.25)
# door movement, arcade machine tones, warning glitch and final sting
add_tone(duration*.27,1.25,220,75,.22,.35)
for i in range(12):
    add_tone(duration*.38+i*.34,.16,440+(i%4)*110,660,.10,.08)
add_tone(duration*.62,.8,900,110,.25,.5)
add_tone(duration*.77,.45,130,42,.24,.45)
add_tone(max(0,duration-.9),.85,180,48,.30,.25)
with wave.open(str(sfx),"wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
    buf=bytearray()
    for v in mix: buf.extend(struct.pack("<h",int(max(-1,min(1,v))*32767)))
    w.writeframes(buf)

words=narration.split()
chunks=[" ".join(words[i:i+4]) for i in range(0,len(words),4)]
cursor=0.0; total_words=len(words)
def stamp(v):
    ms=int(round(v*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"
with captions.open("w",encoding="utf-8") as h:
    for i,chunk in enumerate(chunks,1):
        start=cursor; cursor+=duration*len(chunk.split())/total_words
        h.write(f"{i}\n{stamp(start)} --> {stamp(cursor)}\n{chunk.upper()}\n\n")
sub=f"subtitles={captions.as_posix()}:force_style='FontName=DejaVu Sans,FontSize=14,Bold=1,PrimaryColour=&H0000D7FF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=105'"
run(["ffmpeg","-y","-i",str(scene_video),"-i",str(audio),"-i",str(sfx),"-vf",sub,"-filter_complex","[1:a][2:a]amix=inputs=2:duration=first:weights=1 0.22:normalize=0[a]","-map","0:v:0","-map","[a]","-t",f"{duration:.3f}","-r","24","-c:v","libx264","-preset","ultrafast","-crf","23","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest",str(final_video)])
print(f"Finished: {final_video} | Andrew Neural | {duration:.1f}s | {len(frame_files)} rendered frames | original SFX",flush=True)
