# 文档导航

首次搭建环境，从[项目 README](../README.md) 的 LDN 安装步骤开始。核对剧本、表演时间和评审术语时查[术语表](../GLOSSARY.md)。

[本地测试与环境诊断](guides/local.md)说明如何跨工作树共享配置、选择测试和核对运行环境。

## 制作与排查

按任务选择操作指南。修改实现时，同时查阅右栏的架构决策记录（ADR）。

| 要做的事 | 操作指南 | 相关决策 |
| --- | --- | --- |
| 从原始剧本编排表演，调用 CLI | [AI Director Skill](../skills/ai-director/SKILL.md) · [有声表演](guides/perform.md) | [0001 Agent、Skill 与 CLI 的分工](adr/0001-agent-cli-boundary.md) |
| 接入三维演员，验证形态键和场景 | [三维演员校验](guides/actor.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 启动 GPT-SoVITS，生成并核听 WAV | [本地语音合成](guides/speech.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 确定字级时间戳，合入戏剧停顿 | [中文语音强制对齐](guides/align.md) | [0003 表演时间轴](adr/0003-speech-timing.md) |
| 冻结实验计划、恢复批次或独立重放 | [制作与重放](guides/perform.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) |
| 渲染成片，定位异常帧或比较修正版 | [Blender 渲染](guides/render.md) · [运动诊断与局部预览](guides/diagnose.md) | [0002 Windows 运行环境隔离](adr/0002-isolate-windows-runtimes.md) |
| 批量比较导演条件、后处理、增益或演员场景 | [批量对照实验](guides/experiment.md) | [0004 冻结实验计划](adr/0004-freeze-performance-plan.md) · [0005 配对实验](adr/0005-paired-director-notes.md) |
| 生成配对样本，导出匿名评审包 | [配对制作](guides/perform.md) · [匿名评审](guides/review.md) | [0005 配对实验](adr/0005-paired-director-notes.md) |

[演员适配验证集](guides/validation.md)说明如何划分独立片段、冻结单因素对照方案并复核输入。

## 设备与性能

[轻薄本与移动设备推理调查（#18）](experiments/hardware-feasibility.md)汇总现有权重、历史耗时、移动 NPU 证据和实测建议。

## 表情生成模型

[PMX 检查和姿势重放](guides/pmx.md)涵盖单演员检查、静态姿势和已验证运动的局部重放。

[VRoid 补键与 PMX 原生表情映射（#20）](experiments/pmx-arkit.md)记录沃雅妮莎的形变检查、VMD 导出和同帧对照，含样本信息，不放入匿名评审包。

[ARKit 到 MMD 的通道对照](experiments/arkit-mmd-channels.md)汇总现有实现、候选形态键和缺失处理。[沃雅妮莎静态表情试制](experiments/pmx-reference-poses.md)记录三组原生姿势、眉形对照和导演造型与演员适配的分工，含样本信息，不放入匿名评审包。

[同源 PMX 的三位演员预检](experiments/pmx-family.md)比较共用键、实际变形幅度和材质差异，含既有样本信息，不放入匿名评审包。

[二次元表演研究笔记](experiments/anime-acting.md)整理漫画符号、THA4 姿势和三维制作案例，提出颜艺与自然运动的混合试验。

[二次元三维表情生成选型](experiments/anime-expression.md)比较 MMD、VRoid 与二维动漫方案，含已有实验结果，不放入匿名评审包。

[LDN 表情显示增益](experiments/ldn-display-gain.md)对照官方渲染设置和当前 VRM 眉眼试算，含揭盲信息，不放入匿名评审包。

## 仓库协作

- 变更术语或遇到架构决策冲突时，遵循[领域文档规则](agents/domain.md)。
- 创建、认领、关联或关闭 Issue 时查[任务管理](agents/issue-tracker.md)。设置或调整标签时查[任务分类](agents/triage-labels.md)。

## 首轮实验与复盘

**以下两份文档含揭盲信息，不得放入匿名评审包。**

- 回顾实验范围、人工反馈和结论边界时，对照 [Spec #1](https://github.com/Boon-Zhu/AIDirector/issues/1) 与[首轮实验报告](experiments/experiment-01.md)。
- 排查抽动、换演员或调整平滑时，先读[运动复盘](experiments/motion-retrospective.md)和[渲染说明](guides/render.md)。对照同一帧的原始运动、修正曲线与实际骨骼或网格，用同一份输入核对改动是否保留有意的快速动作。
