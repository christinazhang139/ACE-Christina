"""Custom training API routes for Christina Studio.

Adds two endpoints that ACE-Step REST API is missing:
1. POST /v1/training/upload - proper file upload for training data
2. POST /v1/training/run - one-click full training pipeline
"""

import os
import asyncio
import json
from fastapi import UploadFile, File, Form, APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

UPLOAD_DIR = os.environ.get("TRAINING_UPLOAD_DIR", "./datasets/uploads")
TENSOR_DIR = "./datasets/preprocessed_tensors"
LORA_OUTPUT = "./lora_output"

os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/v1/training/upload")
async def upload_training_files(files: list[UploadFile] = File(...)):
    """Upload audio files for training. Saves directly to training directory."""
    saved = []
    for f in files:
        safe_name = os.path.basename(f.filename or "upload.wav")
        path = os.path.join(UPLOAD_DIR, safe_name)
        content = await f.read()
        with open(path, "wb") as fp:
            fp.write(content)
        saved.append({"name": safe_name, "size": len(content), "path": path})
    return JSONResponse({"data": {"uploaded": len(saved), "files": saved}, "code": 200, "error": None})


@router.post("/v1/training/run")
async def run_full_training(
    dataset_name: str = Form("my_style"),
    is_instrumental: bool = Form(False),
    rank: int = Form(64),
    alpha: int = Form(128),
    dropout: float = Form(0.1),
    learning_rate: float = Form(0.0003),
    max_epochs: int = Form(1000),
    batch_size: int = Form(1),
):
    """One-click training: reinitialize → scan → label → preprocess → train.

    Returns immediately with status. Poll /v1/training/status for progress.
    """
    import httpx

    base = "http://localhost:8000"
    steps_log = []

    try:
        async with httpx.AsyncClient(timeout=300) as client:
            # Step 1: Reinitialize (restore LLM if unloaded)
            r = await client.post(f"{base}/v1/reinitialize", json={})
            steps_log.append(f"reinitialize: {r.status_code}")

            # Step 2: Scan
            r = await client.post(f"{base}/v1/dataset/scan", json={
                "audio_dir": UPLOAD_DIR,
                "dataset_name": dataset_name,
                "is_instrumental": is_instrumental,
            })
            scan_data = r.json()
            num_files = scan_data.get("data", {}).get("num_samples", 0)
            if num_files == 0:
                return JSONResponse({"data": None, "code": 400,
                    "error": f"没有找到音频文件。请先上传音乐。(目录: {UPLOAD_DIR})"})
            steps_log.append(f"scan: {num_files} files")

            # Step 3: Auto-label
            r = await client.post(f"{base}/v1/dataset/auto_label", json={})
            label_data = r.json()
            labeled = label_data.get("data", {}).get("labeled_count", 0) if isinstance(label_data.get("data"), dict) else 0
            if labeled == 0:
                return JSONResponse({"data": None, "code": 400,
                    "error": "音频分析失败，没有可用的训练数据。请检查上传的音频文件。"})
            steps_log.append(f"label: {labeled} labeled")

            # Step 4: Preprocess
            r = await client.post(f"{base}/v1/dataset/preprocess", json={
                "output_dir": TENSOR_DIR,
                "skip_existing": False,
            })
            pp_data = r.json()
            if pp_data.get("error"):
                return JSONResponse({"data": None, "code": 400,
                    "error": f"预处理失败: {pp_data['error']}"})
            steps_log.append("preprocess: OK")

            # Step 5: Reinitialize again (preprocess unloads LLM)
            await client.post(f"{base}/v1/reinitialize", json={})

            # Step 6: Start training
            r = await client.post(f"{base}/v1/training/start", json={
                "tensor_dir": TENSOR_DIR,
                "rank": rank,
                "alpha": alpha,
                "dropout": dropout,
                "learning_rate": learning_rate,
                "max_epochs": max_epochs,
                "batch_size": batch_size,
                "output_dir": LORA_OUTPUT,
                "seed": 42,
            })
            train_data = r.json()
            steps_log.append(f"train: {train_data.get('code', '?')}")

        return JSONResponse({"data": {
            "message": "训练已启动",
            "steps": steps_log,
            "files": num_files,
            "labeled": labeled,
        }, "code": 200, "error": None})

    except Exception as e:
        return JSONResponse({"data": None, "code": 500,
            "error": f"训练流程失败: {str(e)}", "steps": steps_log})
