# 零成本多模型协同 T2I→I2V 内容生成工作流

一个基于 **TRAE 轻量版（原扣子 Coze）** 新版工作流搭建的「文生图 → 图生视频」自动化原型，全程使用智谱免费 Flash 模型族，单条端到端约 1.7 分钟，边际成本 ¥0。

## 在线展示

打开 `index.html` 即可查看项目展示页（含工作流画布、首帧图与成片视频）。

## 链路结构

```
开始(主题/风格/画幅/镜头数)
  → 分镜生成 (glm-4.7-flash, 输出结构化 JSON)
  → 镜头循环:
      文生图 (cogview-3-flash, 1440x720) → 首帧图
      提交图生视频 (cogvideox-flash, POST /videos/generations) → task_id
      异步轮询 (GET /async-result/{id}, 20 次 × 15 秒)
  → 汇总结束 (video_url / 分镜表 / 耗时)
```

## 工程要点

- **异步状态机**：视频生成为异步任务，按 `PROCESSING / SUCCESS / FAIL` 状态驱动下一步；20 次 × 15 秒超时熔断，避免无限轮询。
- **限流重试**：命中 `429`（限流）或 `5xx`（服务端临时故障）时自动退避重试。
- **密钥隔离**：API Key 只保存于 `.env`，不进入代码、画布输入或日志；修复了运行在 `/tmp` 时相对路径读取失败的问题，改为按项目固定绝对路径加载。
- **可替换调用层**：编排逻辑与供应商解耦，供应商差异收敛在 HTTP 适配层，可平滑迁移到更强模型供应商。

## 本地复现

```bash
# Windows PowerShell
$env:ZHIPU_API_KEY="你的智谱APIKey"
python scripts/run_pipeline.py
```

脚本会依次生成首帧图 `assets/first_frame.png` 与成片 `assets/workflow_output.mp4`（使用与工作流相同的免费模型与轮询策略）。

## 目录说明

| 路径 | 内容 |
|---|---|
| `index.html` | 单页展示（架构、画布、图片、视频、简历描述） |
| `assets/workflow_output.mp4` | 工作流生成成片 |
| `assets/first_frame.png` | T2I 首帧图 |
| `assets/workflow_canvas.png` | TRAE 工作流画布截图 |
| `assets/workflow_result.png` | 试运行成功结果截图 |
| `scripts/run_pipeline.py` | 无第三方依赖的链路复现脚本 |

> 说明：本项目为技术原型 / 实验验证，免费模型输出带水印，不用于商业用途。
