# 文档导航

首次搭建环境，从[项目 README](../README.md) 的 LDN 安装步骤开始。核对剧本、表演时间和评审术语时查[术语表](../GLOSSARY.md)。

## 制作与排查

表中的命令接在 `python -m aidirector` 后。用 `--help` 查看参数。修改实现时，同时查阅右栏的架构决策记录（ADR）。

| 要做的事 | 命令与操作指南 | 相关决策 |
| --- | --- | --- |
| 日常回归、指定真实测试、排查跨工作树依赖 | `test` · `doctor` [本地测试与环境诊断](guides/local.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 从原始剧本编排表演，调用 CLI | `perform` [AI Director Skill](../skills/ai-director/SKILL.md) · [有声表演](guides/perform.md) | [0001 Agent、Skill 与 CLI 的分工](adr/0001-agent-cli-boundary.md) |
| 接入三维演员，验证形态键和场景 | `actor` [三维演员校验](guides/actor.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 启动 GPT-SoVITS，生成并核听 WAV | `speech` [本地语音合成](guides/speech.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 确定字级时间戳，合入戏剧停顿 | `align` [中文语音强制对齐](guides/align.md) | [0003 表演时间轴](adr/0003-speech-timing.md) |
| 检查导演指令方向、导出视素、生成运动 | `ldn` [指令校验](guides/perform.md) · [推理](../README.md) | [0003 表演时间轴](adr/0003-speech-timing.md) |
| 冻结实验计划、恢复批次或独立重放 | `perform` [制作与重放](guides/perform.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) |
| 渲染成片，定位异常帧或比较修正版 | `render` · `diagnose` [Blender 渲染](guides/render.md) · [运动诊断与局部预览](guides/diagnose.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 检查 PMX、批量姿势、局部重放或导出 VMD | `pmx` [演员检查、重放及独立 VMD 工具](guides/pmx.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 比较持续造型、静态嘴形与完整组合 | `python -m tools.expression_demo` [二次元持续造型](guides/expressions.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) |
| 复查早期局部造型时序与挤眼接管 | `python -m tools.cue_demo` [事件版对照](guides/cues.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) |
| 调参前划分样本、核验来源、冻结单因素对照 | `validation` [演员适配验证集](guides/validation.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) |
| 批量比较导演条件、后处理、增益或演员场景 | `experiment` [批量对照实验](guides/experiment.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) · [0005 配对实验](adr/0005-paired-director-notes.md) |
| 交付前检查解码、时序、采样和异常帧 | `quality` [交付前检查](guides/render.md#交付前检查) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 生成配对样本，导出匿名评审包 | `perform pairs` · `review` [配对制作](guides/perform.md) · [匿名评审](guides/review.md) | [0005 配对实验](adr/0005-paired-director-notes.md) |
| 离线同步比较一至三个实验样本、导出人工记录 | `player` [离线同步比较](guides/review.md#离线同步比较) | [0005 配对实验](adr/0005-paired-director-notes.md) |

## 设备与性能

[轻薄本与移动设备推理调查（#18）](experiments/hardware-feasibility.md)汇总现有权重、历史耗时、移动 NPU 证据和实测建议。

## 表情生成模型

[VRoid 补键与 PMX 原生表情映射（#20）](experiments/pmx-arkit.md)记录沃雅妮莎的形变检查、VMD 导出和同帧对照，含样本信息，不放入匿名评审包。

[ARKit 到 MMD 的通道对照](experiments/arkit-mmd-channels.md)汇总现有实现、候选形态键和缺失处理。[沃雅妮莎静态表情试制](experiments/pmx-reference-poses.md)记录三组原生姿势、眉形对照和导演造型与演员适配的分工，含样本信息，不放入匿名评审包。

[沃雅妮莎眉形对照（#27）](experiments/brow-study.md)记录默认人物与 PMX 的单键、组合边界及静态映射候选。[实际运动与视频对照](experiments/brow-replay.md)记录通道峰值、平滑和三段 `pmx render --brows` 重放，含揭盲信息。

[同源 PMX 的三位演员预检](experiments/pmx-family.md)比较共用键、实际变形幅度和材质差异，含既有样本信息，不放入匿名评审包。

[三位演员共用 v3 眉形映射（#27）](experiments/brow-family.md)对照三段同源重放，记录眉头、眉尾、倾角、遮挡和相邻帧变化。含揭盲信息。

[三位演员共用 B2 眼形基线（#28）](experiments/eye-study.md)记录已用、低幅和未用键、单闭及低头遮挡。重放使用 `pmx check` 或 `pmx render` 的 `--brows v3 --eyes b2`。含样本信息。

[静默嘴部造型边界](experiments/mouth-study.md)对照默认人物和三位 PMX 演员的单键与组合，记录闭唇、嘴角、口宽和不对称控制的限制。

[二次元表演研究笔记](experiments/anime-acting.md)整理漫画符号、THA4 姿势和三维制作案例，提出颜艺与自然运动的混合试验。

[#33 持续造型第一阶段复盘](experiments/expression-phase1.md)记录两轮反馈、收口配方和验证边界，含分组信息，不放入匿名评审包。[短暂颜艺资产盘点](experiments/expression-assets.md)区分原生星目、特殊嘴形、需适配的材质和待制作的漫符。

[二次元三维表情生成选型](experiments/anime-expression.md)比较 MMD、VRoid 与二维动漫方案，含已有实验结果，不放入匿名评审包。

[LDN 表情显示增益](experiments/ldn-display-gain.md)对照官方渲染设置和当前 VRM 眉眼试算，含揭盲信息，不放入匿名评审包。

## 仓库协作

- 变更术语或遇到架构决策冲突时，遵循[领域文档规则](agents/domain.md)。
- 创建、认领、关联或关闭 Issue 时查[任务管理](agents/issue-tracker.md)。设置或调整标签时查[任务分类](agents/triage-labels.md)。

## 首轮实验与复盘

**以下两份文档含揭盲信息，不得放入匿名评审包。**

- 回顾实验范围、人工反馈和结论边界时，对照 [Spec #1](https://github.com/Boon-Zhu/AIDirector/issues/1) 与[首轮实验报告](experiments/experiment-01.md)。
- 排查抽动、换演员或调整平滑时，先读[运动复盘](experiments/motion-retrospective.md)和[渲染说明](guides/render.md)。对照同一帧的原始运动、修正曲线与实际骨骼或网格，用同一份输入核对改动是否保留有意的快速动作。
