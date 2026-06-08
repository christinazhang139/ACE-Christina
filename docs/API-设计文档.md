# ACE Christina API 设计文档

## 架构

```
用户浏览器 → nginx (port 8080) → ACE-Step REST API (port 8000)
                 │                         │
                 │  /                      │  /release_task
                 │  静态文件               │  /query_result
                 │                         │  /v1/audio
                 └─ /api/* 反向代理 ──────→│  /v1/lora/*
                                           │  /v1/dataset/*
                                           │  /v1/training/*
```

**不使用 Gradio API。** 前端通过 nginx 代理直接调用 ACE-Step 原生 REST API。

- 前端：nginx + 静态 HTML，无 GPU
- 后端：`acestep-api` 命令（端口 8000），1 个 GPU
- 不需要 api.js 中间层

---

## 系统 API

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 + 模型状态 |
| GET | `/v1/models` | 可用模型列表 |
| GET | `/v1/stats` | 运行统计 |
| POST | `/v1/init` | 初始化模型 |
| POST | `/v1/reinitialize` | 重新初始化 |

---

## 音乐生成

所有生成功能共用两个端点：

### POST /release_task

提交生成任务。通过 `task_type` 和参数组合区分不同功能。

**通用响应**：
```json
{"data":{"task_id":"xxx","status":"queued","queue_position":1},"code":200}
```

### POST /query_result

轮询任务结果。

**请求**：`{"task_id_list":["xxx"]}`

**响应**：
```json
{
  "data":[{
    "task_id":"xxx",
    "status": 1,
    "result":"[{\"file\":\"/v1/audio?path=...\",\"status\":1,\"prompt\":\"...\",\"metas\":{\"bpm\":120}}]"
  }],
  "code":200
}
```

status: 0=处理中, 1=完成, 2=失败

### GET /v1/audio?path=...

下载/播放音频文件。

---

## 各功能的请求参数

### 功能 1：创作

```json
POST /release_task
{
  "prompt": "jazz piano trio, 120 BPM",
  "lyrics": "[Instrumental]",
  "bpm": 120,
  "key_scale": "C Major",
  "time_signature": "4",
  "vocal_language": "unknown",
  "audio_duration": 30,
  "batch_size": 2,
  "audio_format": "mp3",
  "task_type": "text2music"
}
```

### 功能 2：混音

```json
POST /release_task
{
  "prompt": "EDM synth, 128 BPM",
  "src_audio_path": "/tmp/gradio/.../original.mp3",
  "audio_duration": 20,
  "task_type": "text2music"
}
```

### 功能 3：分轨

```json
POST /release_task
{
  "src_audio_path": "/tmp/.../song.mp3",
  "track_name": "vocals",
  "task_type": "extract"
}
```

track_name: vocals/drums/bass/guitar/keyboard/strings/brass/woodwinds/percussion/synth/backing_vocals

### 功能 4：重绘

```json
POST /release_task
{
  "prompt": "guitar solo",
  "src_audio_path": "/tmp/.../song.mp3",
  "repainting_start": 10.0,
  "repainting_end": 20.0,
  "repaint_mode": "balanced",
  "task_type": "text2music"
}
```

### 功能 5：乐器替换

```json
POST /release_task
{
  "prompt": "electronic drums",
  "src_audio_path": "/tmp/.../song.mp3",
  "track_name": "drums",
  "task_type": "lego"
}
```

### 功能 6：音轨补全

```json
POST /release_task
{
  "src_audio_path": "/tmp/.../vocal.mp3",
  "track_classes": ["bass", "drums"],
  "task_type": "complete"
}
```

### 功能 7：翻唱

```json
POST /release_task
{
  "prompt": "pop ballad, female vocal",
  "src_audio_path": "/tmp/.../original.mp3",
  "cover_noise_strength": 0.15,
  "task_type": "text2music"
}
```

### 功能 8：歌词时间戳

生成带歌词的歌曲，结果中自动包含 LRC。

```json
POST /release_task
{
  "prompt": "pop ballad, piano",
  "lyrics": "[Verse]\nHello world\n[Chorus]\nLa la la",
  "vocal_language": "en",
  "task_type": "text2music"
}
```

### 功能 9：简单模式

```json
POST /release_task
{
  "sample_mode": true,
  "sample_query": "一首安静的钢琴曲"
}
```

---

## LoRA 管理

| 方法 | 端点 | 请求 |
|------|------|------|
| POST | `/v1/lora/load` | `{"lora_path":"..."}` |
| POST | `/v1/lora/unload` | `{}` |
| POST | `/v1/lora/toggle` | `{"enabled":true}` |
| POST | `/v1/lora/scale` | `{"scale":1.5}` |
| GET | `/v1/lora/status` | — |

---

## 微调训练

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/v1/dataset/scan` | 扫描音频目录 |
| POST | `/v1/dataset/auto_label_async` | AI 自动标注 |
| GET | `/v1/dataset/auto_label_status/{id}` | 标注进度 |
| GET | `/v1/dataset/samples` | 获取样本列表 |
| GET | `/v1/dataset/sample/{idx}` | 单个样本详情 |
| POST | `/v1/dataset/save` | 保存数据集 |
| POST | `/v1/dataset/preprocess_async` | 预处理张量 |
| GET | `/v1/dataset/preprocess_status/{id}` | 预处理进度 |
| POST | `/v1/training/start` | 开始 LoRA 训练 |
| GET | `/v1/training/status` | 训练进度 |
| POST | `/v1/training/stop` | 停止训练 |
| POST | `/v1/training/export` | 导出 LoRA |

---

## 辅助

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/format_input` | AI 增强描述和歌词 |
| POST | `/v1/create_sample` | 创建样本 |
| GET | `/v1/model_inventory` | 模型文件清单 |

---

## nginx 代理配置

```nginx
server {
    listen 8080;

    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://acestep-api.acestep.svc:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_read_timeout 600s;
        client_max_body_size 500M;
    }
}
```

---

## 前端调用对照

| 前端页面 | 接口 | 核心参数 |
|---------|------|---------|
| 创作-生成 | `POST /api/release_task` | prompt, lyrics, duration |
| 创作-轮询 | `POST /api/query_result` | task_id_list |
| 创作-播放 | `GET /api/v1/audio` | path |
| 混音-预览 | `POST /api/release_task` | prompt, src_audio_path, duration=20 |
| 混音-完整 | `POST /api/release_task` | prompt, src_audio_path |
| 分轨 | `POST /api/release_task` | src_audio_path, track_name, task_type=extract |
| 重绘 | `POST /api/release_task` | prompt, src_audio_path, repainting_start/end |
| 替换 | `POST /api/release_task` | prompt, src_audio_path, track_name, task_type=lego |
| 补全 | `POST /api/release_task` | src_audio_path, track_classes, task_type=complete |
| 翻唱 | `POST /api/release_task` | prompt, src_audio_path, cover_noise_strength |
| LoRA 加载 | `POST /api/v1/lora/load` | lora_path |
| LoRA 启禁 | `POST /api/v1/lora/toggle` | enabled |
| LoRA 强度 | `POST /api/v1/lora/scale` | scale |
| 训练扫描 | `POST /api/v1/dataset/scan` | audio_dir |
| 训练标注 | `POST /api/v1/dataset/auto_label_async` | |
| 训练开始 | `POST /api/v1/training/start` | rank, alpha, lr, epochs |
| 训练进度 | `GET /api/v1/training/status` | |
| 训练停止 | `POST /api/v1/training/stop` | |
| 训练导出 | `POST /api/v1/training/export` | export_path |
| AI增强描述 | `POST /api/format_input` | caption, lyrics |
