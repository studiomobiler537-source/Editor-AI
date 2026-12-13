import json, os, re, shutil, subprocess, threading, uuid
from pathlib import Path
import imageio_ffmpeg
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException, Depends
from fastapi.responses import FileResponse
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token
from openai import OpenAI

load_dotenv()
app = FastAPI()
client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1")
FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path("edits"); ROOT.mkdir(exist_ok=True)
jobs, lock = {}, threading.Lock()

def user(authorization: str = Header("")):
    try:
        return id_token.verify_firebase_token(
            authorization.removeprefix("Bearer "), g_requests.Request(),
            audience=os.environ["FIREBASE_PROJECT_ID"])["sub"]
    except Exception:
        raise HTTPException(401, "Sessão inválida.")

def ff(folder, *args):
    subprocess.run([FF, "-y", "-loglevel", "error", *args], cwd=folder, check=True)

def probe(folder, *args):
    return subprocess.run([FF, "-i", "in", *args], cwd=folder, capture_output=True,
                          text=True, errors="ignore").stderr

def transcribe(folder):
    ff(folder, "-i", "in", "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k",
       "-f", "segment", "-segment_time", "600", "a%04d.mp3")
    out = []
    for n, path in enumerate(sorted(folder.glob("a*.mp3"))):
        r = client.audio.transcriptions.create(
            model="whisper-large-v3-turbo", file=(path.name, path.read_bytes()),
            response_format="verbose_json")
        for s in r.model_dump().get("segments") or []:
            out.append((s["start"] + n * 600, s["end"] + n * 600, s["text"].strip()))
    return out

def plan(segments, request):
    remove, zoom, color = set(), set(), "none"
    for i in range(0, len(segments), 150):
        lines = "\n".join(f"{i + k}: {s[2]}" for k, s in enumerate(segments[i:i + 150]))
        r = client.chat.completions.create(
            model=os.environ["CHAT_MODEL"],
            response_format={"type": "json_object"},
            extra_body={"reasoning_effort": "none"},
            messages=[{"role": "system", "content":
                "Você é editor de vídeo. Responda em JSON: "
                '{"remove":[índices sem importância],"zoom":[índices de destaque],'
                '"color":"none|vivid|cinema"}. Siga o pedido e não exagere.'},
                {"role": "user", "content": f"Pedido: {request}\nFalas:\n{lines}"}])
        data = json.loads(r.choices[0].message.content)
        remove |= set(data.get("remove", []))
        zoom |= set(data.get("zoom", []))
        color = data.get("color", color)
    return remove, zoom, color

def intervals(total, cuts):
    keep, pos = [], 0.0
    for a, b in sorted(cuts):
        if a - pos > 0.2:
            keep.append((pos, a))
        pos = max(pos, b)
    if total - pos > 0.2:
        keep.append((pos, total))
    return keep

def stamp(t):
    ms = int(t * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def edit(job_id, request, style, music):
    job, folder = jobs[job_id], ROOT / job_id
    try:
        with lock:  # um vídeo por vez
            job["state"] = "Analisando"
            info = probe(folder)
            h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
            total = int(h) * 3600 + int(m) * 60 + float(s)
            audio = "Audio:" in info
            speech = transcribe(folder) if audio else []
            cuts = []
            if audio:
                log = probe(folder, "-vn", "-af", "silencedetect=n=-35dB:d=0.8", "-f", "null", "-")
                starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
                ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
                ends += [total] * (len(starts) - len(ends))
                cuts = [(a + .15, b - .15) for a, b in zip(starts, ends)]
            job["state"] = "Planejando"
            remove, zoom, color = plan(speech, request)
            cuts += [(speech[i][0], speech[i][1]) for i in remove
                     if isinstance(i, int) and 0 <= i < len(speech)]

            # divide cada trecho nos pontos onde começa e termina um zoom
            zooms = [speech[i][:2] for i in zoom if isinstance(i, int) and 0 <= i < len(speech)]
            clips = []
            for a, b in intervals(total, cuts):
                points = sorted({a, b, *[t for z in zooms for t in z if a < t < b]})
                clips += [(x, y) for x, y in zip(points, points[1:]) if y - x > 0.1]
            if not clips:
                raise ValueError("Os cortes removeram o vídeo inteiro.")

            vertical = style in ("TikTok", "Shorts", "Reels")
            W, H = (1080, 1920) if vertical else (1280, 720)
            for n, (a, b) in enumerate(clips):
                job["state"] = f"Renderizando {n + 1} de {len(clips)}"
                if vertical:
                    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
                else:
                    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2")
                if any(z0 <= (a + b) / 2 <= z1 for z0, z1 in zooms):
                    vf += f",scale={int(W*1.12)//2*2}:{int(H*1.12)//2*2},crop={W}:{H}"
                if color == "vivid":
                    vf += ",eq=saturation=1.25:contrast=1.08"
                if color == "cinema" or style == "Cinematográfico":
                    vf += ",eq=contrast=1.12:saturation=0.9"
                subs = [(max(x, a) - a, min(y, b) - a, t)
                        for x, y, t in speech if x < b and y > a]
                if subs:
                    (folder / f"c{n}.srt").write_text("".join(
                        f"{k}\n{stamp(x)} --> {stamp(y)}\n{t}\n\n"
                        for k, (x, y, t) in enumerate(subs, 1)), encoding="utf-8")
                    vf += f",subtitles=c{n}.srt"
                silent = [] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                ff(folder, "-ss", str(a), "-t", str(b - a), "-i", "in", *silent,
                   "-vf", vf + ",fps=30,setsar=1", "-map", "0:v:0",
                   "-map", "0:a:0" if audio else "1:a", "-shortest",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-ar", "48000", "-ac", "2", f"p{n}.mp4")

            job["state"] = "Finalizando"
            (folder / "list.txt").write_text("".join(f"file 'p{n}.mp4'\n" for n in range(len(clips))))
            ff(folder, "-f", "concat", "-i", "list.txt", "-c", "copy", "joined.mp4")
            if music:
                ff(folder, "-i", "joined.mp4", "-stream_loop", "-1", "-i", "music",
                   "-filter_complex", "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first[a]",
                   "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "final.mp4")
            else:
                (folder / "joined.mp4").rename(folder / "final.mp4")
            job["state"] = "Concluído"
    except Exception as e:
        print(repr(e))
        job.update(state="Erro", error=str(e)[:300])

@app.post("/api/edit")
def create(video: UploadFile = File(...), music: UploadFile | None = File(None),
           request: str = Form(...), style: str = Form(...), uid=Depends(user)):
    job_id = uuid.uuid4().hex
    folder = ROOT / job_id
    folder.mkdir()
    for upload, name in ((video, "in"), (music, "music")):
        if upload:
            with (folder / name).open("wb") as out:
                shutil.copyfileobj(upload.file, out)
    jobs[job_id] = {"uid": uid, "state": "Na fila"}
    threading.Thread(target=edit, args=(job_id, request, style, bool(music)), daemon=True).start()
    return {"id": job_id}

def find(job_id, uid):
    job = jobs.get(job_id)
    if not job or job["uid"] != uid:
        raise HTTPException(404, "Edição não encontrada.")
    return job

@app.get("/api/edit/{job_id}")
def status(job_id: str, uid=Depends(user)):
    return find(job_id, uid)

@app.get("/api/edit/{job_id}/file")
def result(job_id: str, uid=Depends(user)):
    if find(job_id, uid)["state"] != "Concluído":
        raise HTTPException(409, "Ainda não está pronto.")
    return FileResponse(ROOT / job_id / "final.mp4", media_type="video/mp4")
