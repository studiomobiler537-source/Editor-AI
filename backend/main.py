import json, os, shutil, tempfile
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Header, HTTPException, Depends
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token
from openai import OpenAI
from pydantic import BaseModel
from media import jpeg, analyze_video
from images import generate

load_dotenv()
app = FastAPI()
client = OpenAI(api_key=os.environ["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1")

SYSTEM = """Você é o assistente do Generator Vídeo Editor AI. Responda em português.
Ajude com conversas, conteúdo audiovisual e planos de edição.
Nunca escreva código de programação, em nenhuma linguagem.
Para criar imagens, o usuário descreve e toca no botão 🎨.
Geração de vídeos e edição ainda não estão disponíveis.
Nunca finja que executou uma ação."""

def user(authorization: str = Header("")):
    try:
        return id_token.verify_firebase_token(
            authorization.removeprefix("Bearer "), g_requests.Request(),
            audience=os.environ["FIREBASE_PROJECT_ID"])
    except Exception:
        raise HTTPException(401, "Sessão inválida. Entre novamente.")

def ask(messages):
    r = client.chat.completions.create(
        model=os.environ["CHAT_MODEL"], messages=messages,
        extra_body={"reasoning_effort": "none"})
    return r.choices[0].message.content

def transcribe(name, data):
    return client.audio.transcriptions.create(
        model="whisper-large-v3-turbo", file=(name, data), language="pt").text

class ImageRequest(BaseModel):
    prompt: str

@app.post("/api/image")
def image(req: ImageRequest, u=Depends(user)):
    try:
        prompt = ask([
            {"role": "system", "content":
                "Transforme o pedido em um prompt detalhado, em inglês, para um "
                "gerador de imagens. Responda somente com o prompt."},
            {"role": "user", "content": req.prompt}])
        return {"image": generate(prompt), "prompt": prompt}
    except Exception as e:
        print(e)
        raise HTTPException(502, "Não foi possível gerar a imagem. Veja o terminal do backend.")

@app.post("/api/transcribe")
def voice(audio: UploadFile = File(...), u=Depends(user)):
    try:
        return {"text": transcribe(audio.filename, audio.file.read())}
    except Exception as e:
        print(e)
        raise HTTPException(502, "Falha na transcrição.")

@app.post("/api/chat")
def chat(history: UploadFile = File(...), file: UploadFile | None = File(None),
         u=Depends(user)):
    msgs = json.loads(history.file.read())[-12:]
    images, note = [], ""
    try:
        if file:
            kind = (file.content_type or "").split("/")[0]
            if kind not in ("image", "video"):
                raise HTTPException(400, "Envie uma imagem ou um vídeo.")
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                src = folder / "entrada"
                with src.open("wb") as out:
                    shutil.copyfileobj(file.file, out)
                if kind == "image":
                    images = [jpeg(src, folder / "img.jpg")]
                else:
                    images, note = analyze_video(src, folder, transcribe)
            msgs[-1].update(images=images, note=note)

        last = max((i for i, m in enumerate(msgs) if m.get("images")), default=-1)
        payload = [{"role": "system", "content": SYSTEM}]
        for i, m in enumerate(msgs):
            text = f"{m['text']}\n{m.get('note') or ''}".strip()
            if i == last:
                text = [{"type": "text", "text": text}] + [
                    {"type": "image_url", "image_url": {"url": x}} for x in m["images"]]
            role = "assistant" if m["role"] == "assistant" else "user"
            payload.append({"role": role, "content": text})

        return {"reply": ask(payload), "images": images, "note": note}
    except HTTPException:
        raise
    except Exception as e:
        print(e)
        raise HTTPException(502, "Não foi possível processar. Veja o terminal do backend.")
