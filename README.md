# ACE-Christina: AI 音乐产品实践复盘

我用 ACE-Step 1.5 做了一个面向音乐人的 AI 创作工具前端，测试了 7 款开源模型、6 种任务模式、4 种模型变体组合。**最终结论：没有一个功能达到用户满意的标准。**

这个项目的价值不在于产出了一个好用的产品，而在于**记录了做 AI 音乐产品时会踩的每一个坑**。

## 核心发现

### 1. 开源音乐模型的真实水平

| 模型 | 论文说的 | 实际体验 |
|------|---------|---------|
| ACE-Step turbo 2B | SongEval 分数超过 Suno v5 | 用户评价"很菜、不连贯" |
| ACE-Step xl-turbo 4B | 音频清晰度最高 | 没有 CFG，音乐不和谐 |
| ACE-Step cover 模式 | 支持风格迁移 | 不走 LM，选古风不会变古风 |
| ACE-Step extract 模式 | 支持分轨提取 | 不是信号分离，是 AI 重新生成 |

**基准测试分数 ≠ 用户感知。** 选模型不能看论文，必须用真实音频试听。

### 2. Style Transfer 的技术真相

"上传一首歌 → 选个风格 → 出来同样旋律但不同风格的高质量改编"——**目前没有任何开源模型能可靠做到。**

在 ACE-Step 架构中，LM（理解文字描述）和源音频结构信息占据同一个输入槽位，两者只能选一个。这意味着：
- 选 `cover` 模式 → 保留旋律，但风格描述无效
- 选 `text2music` 模式 → 理解风格描述，但忽略源音频
- 没有一个模式能同时做到两者

穷举测试了 5 种技术路径（cover、text2music+src_audio、text2music+reference_audio、flow_edit_morph、cover+LoRA），只有 **cover+LoRA** 有实质效果。

### 3. 更大的模型 ≠ 更好

在 22GB A10G GPU 上测试了 6 种组合：

```
turbo 2B + LM 0.6B  → 快但不和谐（无 CFG）
sft 2B + LM 1.7B    → 最佳平衡 ✓
xl-turbo 4B + LM 0.6B → 清晰但不和谐（无 CFG）
xl-sft 4B + LM 0.6B → 需要 offload，不稳定
```

4B 模型把显存吃满，LM 只能降到 0.6B，人声控制精度反而不如 2B + 1.7B 的组合。

### 4. AI 音乐工具的价值定位

CMU 研究（2026，140 名音乐人）：用 AI 直接辅助创作的作品被评价为"更缺乏创意"，但用 AI 做灵感探索时"允许人类创造出更好的音乐"。

**AI 音乐工具的价值不在于输出质量多高，而在于能多快让创作者听到多少种可能性。**

## 踩坑记录（20 个）

详见 [docs/interview-prep.md](docs/interview-prep.md)，涵盖：

- **模型选择**（3 个坑）— 没调研就选模型、用默认配置、以为更大=更好
- **API 对接**（3 个坑）— task_type 切换 5 次、thinking 参数是开关不是优化、Gradio 78 参数 API
- **前端设计**（4 个坑）— 先做 9 个功能再验证、展示无效参数、默认界面太复杂、让用户自己写歌词
- **部署运维**（6 个坑）— K8s 环境变量冲突、Route 超时、LLM 被 preprocess 卸载、训练文件被清理、PVC 节点亲和性、Docker 构建超存储
- **产品认知**（4 个坑）— 从技术出发找需求、API 通了≠功能好用、反复切换方案、忽视模型选型

## 竞品与市场

详见 [docs/AI-Music-Product-Insights-Report.md](docs/AI-Music-Product-Insights-Report.md)，涵盖：

- 7 款开源模型实测对比
- 专业创作者 90 分钟工作流分析
- 全球 + 中国 AI 音乐市场竞争格局
- Topline Generation 技术路径分析
- 产品策略建议

## 项目结构

```
ACE-Christina/
├── README.md                                ← 你在看的这个
├── docs/
│   ├── AI-Music-Product-Insights-Report.md  ← 产品洞察报告（适合面试/分享）
│   ├── interview-prep.md                    ← 完整踩坑记录（20 个坑）
│   └── API-设计文档.md                       ← REST API 端点文档
├── backend/
│   ├── Dockerfile                           ← ACE-Step 镜像构建
│   └── training_routes.py                   ← 自定义训练 API（解决原生 API 缺陷）
├── frontend/
│   ├── index.html                           ← 前端单文件（HTML + CSS + JS，105K）
│   └── nginx.conf                           ← 反向代理配置
└── openshift/
    ├── acestep-api.yaml                     ← API 部署
    ├── acestep-frontend.yaml                ← 前端部署
    └── pvc.yaml                             ← GPU 模型缓存
```

## 技术栈

- **模型**: ACE-Step 1.5（turbo/sft/xl 全测过）+ MusicGen + HeartMuLa + LeVo 2（调研）
- **前端**: 原生 HTML/CSS/JS，替代 Gradio UI
- **后端**: ACE-Step REST API + 自定义 training_routes.py
- **部署**: OpenShift 4.x / Kubernetes，NVIDIA A10G 22GB
- **自定义 API**: `/v1/training/upload`（文件上传）、`/v1/training/run`（一键训练）

## 关键贡献

1. **training_routes.py** — 给 ACE-Step REST API 补上了缺失的文件上传和一键训练端点
2. **ACE-Step bug patches** — auto_label 缺少 chunk_size/batch_size 参数、临时文件自动清理导致训练文件丢失
3. **模型实测数据** — 7 款模型 × 多种参数组合的真实对比，不是跑基准测试
4. **Style Transfer 穷举测试** — 5 种技术路径的完整测试和结论

## License

代码部分 MIT。ACE-Step 模型 Apache 2.0。
