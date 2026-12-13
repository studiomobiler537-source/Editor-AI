import base64, re, subprocess
from pathlib import Path
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()

def run(*args):
    subprocess.run([FF, "-y", "-loglevel", "error", *args], check=True)

def jpeg(src, out, at=None):
    seek = ["-ss", str(at)] if at is not None else []
    run(*seek, "-i", str(src), "-frames:v", "1",
        "-vf", "scale='min(768,iw)':-2", str(out))
    return "data:image/jpeg;base64," + base64.b64encode(Path(out).read_bytes()).decode()

def analyze_video(src, folder, transcribe):
    info = subprocess.run([FF, "-i", str(src)], capture_output=True,
                          text=True, errors="ignore").stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    total = int(h) * 3600 + int(m) * 60 + float(s)

    frames = [jpeg(src, folder / f"{i}.jpg", total * p)
              for i, p in enumerate((1/6, 1/2, 5/6))]

    speech = "sem áudio"
    if "Audio:" in info:
        audio = folder / "audio.mp3"
        run("-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(audio))
        if audio.stat().st_size < 25_000_000:
            speech = transcribe("audio.mp3", audio.read_bytes()) or "sem fala"
        else:
            speech = "áudio longo demais para transcrever nesta etapa"

    note = (f"[Vídeo de {total:.0f}s. Você vê apenas 3 quadros dele. "
            f"Transcrição do áudio: {speech}]")
    return frames, note
