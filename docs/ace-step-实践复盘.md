# ACE-Step 1.5 产品化实践：模型能力测试与产品方向验证

Christina Zhang · 2026.06

## 背景

本项目以 ACE-Step 1.5 为基础，在 GPU 集群（NVIDIA A10G, 22GB）上完成了完整的产品化验证，包括模型部署、API 设计、前端开发和功能测试。测试覆盖了 ACE-Step 的四种模型变体（turbo/sft/xl-turbo/xl-sft）、两种 LM（0.6B/1.7B）、六种 task type，以及 HeartMuLa、LeVo 2、MusicGen Melody 等竞品模型的横向对比。

最终八个前端功能无一达到可交付标准，但这个过程验证了几个对 AI 音乐产品至关重要的技术结论和产品判断。

---

## 一、模型能力的真实边界

### 1.1 实测模型对比

| 模型 | 音乐连贯性 | 人声质量 | Prompt 遵循 | 旋律跟随 | 硬件要求 |
|------|-----------|---------|------------|---------|---------|
| ACE-Step turbo 2B | 差 | 差 | 无 CFG | 不支持 | 4GB+ |
| ACE-Step sft 2B + LM 1.7B | 好 | 中等 | 有 CFG | 不支持 | 14GB |
| ACE-Step xl-sft 4B + LM 0.6B | 中等 | 弱（LM 降级） | 有 CFG | 不支持 | 20GB+，需 offload |
| MusicGen Melody 1.5B | 好 | 不支持人声 | 好 | 唯一支持 | 5GB |
| HeartMuLa 3B | 很好 | 最好 | 好 | 不支持 | A100 80GB |
| LeVo 2 4B | 最好 | 好 | 好 | cover 模式支持 | 16GB+ |

几个值得注意的结论：

**参数量不决定效果。** xl-turbo（4B）音频清晰度最高，但不支持 CFG，生成结果反而不如 2B sft。4B 模型占满显存后 LM 只能降到 0.6B，人声控制精度下降。在 22GB GPU 上，2B sft + 1.7B LM 是综合最优配置。

**基准分数和听感差距很大。** ACE-Step 在 SongEval 上分数高于 Suno v5，但实际试听评价为"不连贯"。模型选型必须基于真实音频试听，不能依赖论文数据。

**没有一个模型在所有维度都最强。** MusicGen 的旋律条件生成能力是独有的；HeartMuLa 歌词清晰度最高；LeVo 2 的 cover 输出最接近"音乐而非生成物"。面向专业场景的产品需要多模型组合。

### 1.2 Style Transfer 技术路径穷举

"保留旋律 + 换风格"是专业创作者的高频需求。在 ACE-Step 上做了五条路径的穷举测试：

| 路径 | 保留旋律 | 风格可控 | 结果 |
|------|---------|---------|------|
| cover task_type | 是 | 否（跳过 LM） | 旋律在，风格不变 |
| text2music + src_audio | 否（源码标注 ignoring） | 是 | 全新歌曲 |
| text2music + reference_audio | 否（仅影响音色） | 是 | 全新歌曲 |
| flow_edit_morph | 是 | 否（设计上跳过 LM） | 同 cover |
| cover + LoRA | 是 | 是（通过训练） | 唯一有效路径 |

根因：ACE-Step 架构中，LM 输出和源音频结构信息占用同一个输入位置，二者互斥。这是架构层面的限制，无法通过参数调优解决。

可行的替代方案是拆分流程：Demucs 做信号级分轨提取旋律骨架，再用支持文字条件的生成模型（LeVo 2 / HeartMuLa）基于骨架 + 风格描述重新生成。

### 1.3 人声控制机制

ACE-Step 的人声控制有两个层级，必须同时使用才有效果：

- **Caption 层**：在 prompt 中加入声线描述（如 "female vocal, soft"）
- **Lyrics Tag 层**：在歌词中嵌入唱法标签（如 `[falsetto]`、`[whispered]`）

单独使用 Caption 层（多数开发者的做法）几乎不可控。另外，`thinking: true` 不是可选优化参数，而是 LM 参与生成的开关。不设置此参数，模型无论输入什么歌词和人声描述，都只输出纯音乐。

---

## 二、产品设计验证

### 2.1 功能验证结果

初期设计了九个功能页面，逐一验证后的结论：

| 功能 | 技术原理 | 用户层面效果 |
|------|---------|------------|
| 文字生成音乐 | text2music + LM | 可用，但连贯性不稳定 |
| 风格改编/翻唱 | cover（不走 LM） | 风格描述无效 |
| 分轨提取 | extract（DiT 重新生成） | 非信号分离，输出与原曲不一致 |
| 局部重做 | repaint | 时间段替换有效 |
| 乐器替换 | lego（DiT 重新生成） | 非真正替换 |
| 音轨补全 | complete（DiT 重新生成） | 同上 |
| 歌词时间戳 | REST API 无此端点 | 无法实现 |
| LoRA 微调 | training 系列 API | 流程可跑通，稳定性不足 |

关键发现：ACE-Step 的 extract/lego/complete 模式在 API 层面可以调通（返回 200），输出文件也存在，但其本质是 DiT 根据指令重新生成音频，不是对原始信号的处理。这和 Demucs 的信号级分离是完全不同的东西。

产品开发中需要区分三个验证层级：L1 API 可调通、L2 功能可使用、L3 用户可满意。

### 2.2 前端参数策略

不同 task type 下部分参数完全无效。例如 cover 模式下的 guidance_scale（不走 LM，CFG 计算被跳过）和人声类型选择。前端应根据当前模式动态控制参数的显示和隐藏，避免用户调整无效参数后产生困惑。

---

## 三、市场观察

### 3.1 赛道分化

2026 年 AI 音乐市场明确分为两条路径：面向大众的"一键出歌"（Suno/Udio，已被头部占据）和面向专业创作者的"AI 工作流工具"（ACE Studio、Staccato、Hookpad 等垂直工具各做一个环节，但没有整合方案）。

专业创作者当前平均使用 4-5 个独立 AI 工具（Suno 听方向、ChatGPT/Claude 写词、BandLab 出节拍、ElevenLabs 做 Demo），月花费约 $50-90。工具间需要手动导出导入。

### 3.2 专业创作者的真实使用模式

基于 Chartlex 2026 年调研和 CMU 研究（140 名音乐人参与）：

- AI 直接辅助创作的作品被评价为"更缺乏创意"
- 将 AI 作为灵感探索工具的音乐人反馈正面
- 实际使用中，AI 的价值在于"快速听到多种可能性"而非"输出高质量成品"

### 3.3 中国市场

56.9% 的中国新独立歌曲使用 AI 生成（2026 年 1 月数据）。字节（海绵音乐）、昆仑万维（Mureka/天工 SkyMusic）、腾讯（SongGeneration）均定位大众生成。面向专业创作者的中文工具仍有明显空缺。

---

## 四、产品方向建议

### 4.1 产品形态

面向专业创作者的 AI 音乐产品应具备四个特征：

1. **嵌入 DAW**。专业音乐人不会离开 Logic/Ableton 去另一个平台。AI 能力应以 VST/ARA 插件形式存在。
2. **批量探索**。同一个输入，同时生成多种方向供选择。价值在于覆盖面，不在于单点质量。
3. **可编辑输出**。输出 MIDI + 分轨 stems，不是 MP3。
4. **支持快速迭代**。选一个方向，细化，再生成变体，再选。加速这个循环比提升单次生成质量更重要。

### 4.2 推荐技术栈

| 环节 | 方案 | 选择理由 |
|------|------|---------|
| 旋律探索 | MusicGen Melody | 开源中唯一支持 melody conditioning |
| 全歌生成 | LeVo 2 / HeartMuLa | 质量最接近商业模型 |
| 分轨 | HTDemucs | 信号级分离，SDR 9.0 dB |
| 人声转换 | RVC v2 | 社区标准，10 分钟音频可训练 |
| 歌词辅助 | Claude / GPT | 用于头脑风暴和结构批评 |

### 4.3 Topline Generation 路径

输入 instrumental，生成多个旋律和人声方向：

1. Demucs 分析伴奏结构（BPM、调性、和弦走向）
2. MusicGen Melody 基于伴奏条件生成多条旋律线
3. RVC v2 将旋律转换为不同声线的 Demo 人声
4. 输出 MIDI + 分轨，可导入 DAW

挑战在于生成旋律与伴奏的和声匹配，需要生成后加入和弦验证层。

---

*项目代码和技术细节：[github.com/christinazhang139/ACE-Christina](https://github.com/christinazhang139/ACE-Christina)*
