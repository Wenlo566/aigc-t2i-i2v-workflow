"""T2I -> I2V pipeline using Zhipu free Flash models.

Usage:
    export ZHIPU_API_KEY=your_key   # Windows PowerShell: $env:ZHIPU_API_KEY="your_key"
    python scripts/run_pipeline.py

The script implements the same orchestration as the TRAE Lite workflow:
structured storyboard -> text-to-image (first frame) -> image-to-video ->
async status polling (20 x 15s) -> download results.
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

IMAGE_PROMPT = (
    "日系动漫风格，一只橘色小猫在春日公园的绿色草地上玩红色毛线球，"
    "午后金色阳光从树叶间洒下，浅景深，三分法构图，柔和散射光，"
    "干净线条与细腻色彩，画面明亮治愈，无文字无水印"
)
VIDEO_PROMPT = (
    "镜头缓慢推近，橘猫轻轻拨动红色毛线球，毛线球沿草地缓缓滚动，"
    "草叶随风微摆，猫尾巴轻晃，光影稳定，动作自然连贯，无形变无闪烁"
)


def api(path, payload=None, method="GET"):
    url = f"{BASE_URL}{path}"
    headers = {
        "Authorization": f"Bearer {os.environ['ZHIPU_API_KEY']}",
        "Content-Type": "application/json",
    }
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
    return dest


def main():
    if not os.environ.get("ZHIPU_API_KEY"):
        sys.exit("Missing env var ZHIPU_API_KEY")

    print("[1/3] Generating first frame with cogview-3-flash ...")
    img = api("/images/generations", {
        "model": "cogview-3-flash",
        "prompt": IMAGE_PROMPT,
        "size": "1440x720",
    }, method="POST")
    image_url = img["data"][0]["url"]
    download(image_url, ASSETS / "first_frame.png")
    print("      saved:", ASSETS / "first_frame.png")

    print("[2/3] Submitting I2V task with cogvideox-flash ...")
    with open(ASSETS / "first_frame.png", "rb") as f:
        b64 = "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")
    task = api("/videos/generations", {
        "model": "cogvideox-flash",
        "prompt": VIDEO_PROMPT,
        "image_url": b64,
    }, method="POST")
    task_id = task["id"]
    print("      task_id:", task_id)

    print("[3/3] Polling async result (20 x 15s) ...")
    for attempt in range(1, 21):
        result = api(f"/async-result/{task_id}")
        status = result.get("task_status")
        print(f"      attempt {attempt}: {status}")
        if status == "SUCCESS":
            video = result["video_result"][0]
            download(video["url"], ASSETS / "workflow_output.mp4")
            if video.get("cover_image_url"):
                download(video["cover_image_url"], ASSETS / "video_cover.jpg")
            print("      saved:", ASSETS / "workflow_output.mp4")
            return
        if status == "FAIL":
            sys.exit("Video generation failed")
        time.sleep(15)
    sys.exit("Timeout: exceeded 20 x 15s")


if __name__ == "__main__":
    main()
