import gc, json, math, os, queue, shutil, subprocess, threading, time, uuid
from pathlib import Path

import imageio_ffmpeg
import torch
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline
from diffusers.utils import export_to_video
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token
from openai import OpenAI
from PIL import Image
from pydantic import BaseModel, Field

load_dotenv()

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
WIDTH, HEIGHT, FPS, FRAMES, STEPS = 832, 480, 24, 81, 30
NEGATIVE = "blurry, low quality, distorted, deformed, watermark, text, static"
JOBS = Path("jobs")
JOBS.mkdir(exist_ok=True)

app = FastAPI()
work = queue.Queue()
cancelled = set()
pipes = None

def user(authorization: str = Header("")):
    try:
        data = id_token.verify_firebase_token(
            authorization.removeprefix("Bearer "), g_requests.Request(),
            audience=os.environ["FIREBASE_PROJECT_ID"])
        return data["sub"]
    except Exception:
        raise HTTPException(401, "Sessão inválida. Entre novamente.")

def save(job):
    path = JOBS / job["id"] / "job.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job), encoding="utf-8")
    tmp.replace(path)

def load(job_id, uid):
    path = JOBS / Path(job_id).name / "job.json"
    if not path.exists():
        raise HTTPException(404, "Vídeo não encontrado.")
    job = json.loads(path.read_text(encoding="utf-8"))
    if job["uid"] != uid:
        raise HTTPException(404, "Vídeo não encontrado.")
    return job

def translate(text):
    try:
        client = OpenAI(api_key=os.environ["GROQ_API_KEY"],
                        base_url="https://api.groq.com/openai/v1")
        r = client.chat.completions.create(
            model=os.environ["CHAT_MODEL"],
            messages=[
                {"role": "system", "content":
                    "Rewrite the request as a detailed English video prompt. "
                    "Reply with the prompt only."},
                {"role": "user", "content": text}],
            extra_body={"reasoning_effort": "none"})
        return r.choices[0].message.content
    except Exception as e:
        print("Tradução falhou:", e)
        return text

def load_pipes():
    global pipes
    if pipes:
        return pipes
    if not torch.cuda.is_available():
        raise RuntimeError("Nenhuma GPU NVIDIA com CUDA foi encontrada.")
    vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32)
    vae.enable_tiling()
    t2v = WanPipeline.from_pretrained(MODEL, vae=vae, torch_dtype=torch.bfloat16)
    i2v = WanImageToVideoPipeline(
        tokenizer=t2v.tokenizer, text_encoder=t2v.text_encoder, vae=t2v.vae,
        scheduler=t2v.scheduler, transformer=t2v.transformer, transformer_2=None,
        image_processor=None, image_encoder=None,
        boundary_ratio=None, expand_timesteps=True)
    pipes = (t2v, i2v)
    return pipes

def offload(pipe):
    vram = torch.cuda.get_device_properties(0).total_memory / 1024**3
    if vram >= 16:
        pipe.enable_model_cpu_offload()
    else:
        pipe.enable_sequential_cpu_offload()

def generate(job):
    folder = JOBS / job["id"]
    job.update(state="Preparando (na 1ª vez baixa o modelo)", error="")
    save(job)
    if not job.get("english"):
        job["english"] = translate(job["prompt"])
    t2v, i2v = load_pipes()

    wanted = max(1, round(job["seconds"] * FPS))
    total = 1 + math.ceil(max(0, wanted - FRAMES) / (FRAMES - 1))
    last, mode = None, None

    for i in range(total):
        if job["id"] in cancelled:
            raise InterruptedError
        segment = folder / f"seg_{i:05}.mp4"
        frame_file = folder / f"last_{i:05}.png"
        if segment.exists() and frame_file.exists():  # retoma de onde parou
            last = Image.open(frame_file).convert("RGB")
            continue

        def progress(pipe, step, timestep, kwargs):
            if job["id"] in cancelled:
                raise InterruptedError
            job.update(state="Gerando", part=i + 1, parts=total, step=step + 1, steps=STEPS)
            save(job)
            return kwargs

        pipe = t2v if last is None else i2v
        if pipe is not mode:
            offload(pipe)
            mode = pipe
        args = dict(prompt=job["english"], negative_prompt=NEGATIVE,
                    width=WIDTH, height=HEIGHT, num_frames=FRAMES,
                    num_inference_steps=STEPS, guidance_scale=5.0,
                    callback_on_step_end=progress)
        if last is not None:
            args["image"] = last

        started = time.time()
        frames = pipe(**args).frames[0]
        if last is not None:
            frames = frames[1:]  # evita quadro repetido
        export_to_video(list(frames), str(segment), fps=FPS)
        last = Image.fromarray((frames[-1] * 255).round().astype("uint8"))
        last.save(frame_file)
        job["minutes_left"] = round((time.time() - started) * (total - i - 1) / 60)
        save(job)
        gc.collect()
        torch.cuda.empty_cache()

    job["state"] = "Finalizando"
    save(job)
    listing = folder / "list.txt"
    listing.write_text("".join(f"file 'seg_{i:05}.mp4'\n" for i in range(total)))
    subprocess.run([
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(listing),
        "-t", str(wanted / FPS), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(folder / "final.mp4")], check=True)

def worker():
    while True:
        job = work.get()
        try:
            generate(job)
            job["state"] = "Concluído"
        except InterruptedError:
            job["state"] = "Cancelado"
        except torch.cuda.OutOfMemoryError:
            job.update(state="Erro", error="Faltou memória na placa de vídeo.")
        except Exception as e:
            print(repr(e))
            job.update(state="Erro", error=str(e)[:300])
        save(job)

for path in sorted(JOBS.glob("*/job.json"), key=os.path.getmtime):
    old = json.loads(path.read_text(encoding="utf-8"))
    if old["state"] not in ("Concluído", "Cancelado", "Erro"):
        work.put(old)

threading.Thread(target=worker, daemon=True).start()

class VideoRequest(BaseModel):
    prompt: str = Field(min_length=1)
    seconds: float = Field(gt=0, allow_inf_nan=False)

@app.post("/api/video")
def create(req: VideoRequest, uid=Depends(user)):
    job = {"id": uuid.uuid4().hex, "uid": uid, "prompt": req.prompt,
           "seconds": req.seconds, "state": "Na fila"}
    (JOBS / job["id"]).mkdir()
    save(job)
    work.put(job)
    return job

@app.get("/api/video/{job_id}")
def status(job_id: str, uid=Depends(user)):
    return load(job_id, uid)

@app.get("/api/video/{job_id}/file")
def download(job_id: str, uid=Depends(user)):
    job = load(job_id, uid)
    if job["state"] != "Concluído":
        raise HTTPException(409, "O vídeo ainda não está pronto.")
    return FileResponse(JOBS / job["id"] / "final.mp4", media_type="video/mp4")

@app.delete("/api/video/{job_id}")
def cancel(job_id: str, uid=Depends(user)):
    cancelled.add(load(job_id, uid)["id"])
    return {"ok": True}
