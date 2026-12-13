import os
import requests

MODEL = "@cf/black-forest-labs/flux-1-schnell"

def generate(prompt):
    url = (f"https://api.cloudflare.com/client/v4/accounts/"
           f"{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODEL}")
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"},
        json={"prompt": prompt[:2048], "steps": 4},
        timeout=90,
    )
    if not r.ok:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text}")
    return "data:image/jpeg;base64," + r.json()["result"]["image"]
