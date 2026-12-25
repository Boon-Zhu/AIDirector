# AI Director

AI Director 从中文剧本生成单角色三维表演。Layered Director Notes（LDN）把导演指令和定时台词转成运动数据。AI Director 还要把这些运动转成观众能读懂的表演，包括处理时间连续性、适配三维演员、协调骨骼和呈现画面。

## 开发环境

GitHub 相关操作使用 GitHub CLI。

## 开始工作

1. 先读 [GLOSSARY.md](GLOSSARY.md)，再按下表查阅相关 ADR。变更术语或遇到决策冲突时，遵循[领域文档规则](docs/agents/domain.md)。
2. 处理 GitHub 任务前，先读正文、评论和原生阻塞关系。引用任务用 GitHub 的 `#编号`，标题中的 `MVP NN` 是规划序号。用户未指定任务时，从开放、可执行且阻塞已解除的任务中选择，优先 P0。
3. 回顾首轮范围时查阅 [Spec #1](https://github.com/Boon-Zhu/AIDirector/issues/1) 和[实验报告](docs/experiment-01.md)。报告和[运动复盘](docs/motion-retrospective.md)含揭盲信息，不要放进匿名评审包。

创建、认领、关联或关闭 GitHub Issue 时查阅[任务管理](docs/agents/issue-tracker.md)。设置或调整标签时使用[任务分类](docs/agents/triage-labels.md)。

## 实现边界

| 涉及的工作 | 应遵循的约定 |
| --- | --- |
| [Agent、Skill 与 CLI](docs/adr/0001-agent-cli-boundary.md) | 首版由 Codex 阅读自由格式的原始剧本。通用 Markdown Skill 指导编排，CLI 执行各制作阶段并提供 JSON 输出，方便其他 Agent 接手。 |
| [Windows 运行环境](docs/adr/0002-isolate-windows-runtimes.md) | 项目与 LDN 使用独立的 Python 3.12 环境。通过本机 HTTP 调用 GPT-SoVITS，通过文件和后台进程驱动 Blender。两者保留各自的 Python 环境。 |
| [表演时间轴](docs/adr/0003-speech-timing.md) | Agent 安排台词外的戏剧停顿。台词内部以实际合成语音做强制对齐，换算到 30 FPS。对齐失败时停止该片段并报告原因，禁止用估时补齐。 |
| [恢复与重放](docs/adr/0004-freeze-performance-plan.md) | 生成运动前冻结实验计划。恢复时只复用输入匹配且已验证的结果。重放使用保存的编排和音频，无需再次调用 LLM 或 TTS。 |
| [配对实验](docs/adr/0005-paired-director-notes.md) | 基线组与导演组只切换导演指令条件。保留所有原始输出，额外的美术修正单独导出。 |

当前聚焦一位三维演员的面部、头部和视线，固定头肩近景。头颈可分摊旋转，肩膀和躯干保持固定。身体移动留给独立模块。继续直接使用 LDN。

排查抽动、换演员或调整平滑时，先看[运动复盘](docs/motion-retrospective.md)和[渲染说明](docs/render.md)。对照同一帧的原始运动、修正曲线与实际骨骼或网格。用同一份输入核对改动是否保留有意的快速动作。

本仓库公开。本机绝对路径集中在本地配置，剧本原文、参考音频、模型权重和角色资产通过本地引用提供。提交变更或发布 Issue 前检查是否夹带本地配置、素材或生成产物。

## 验收与交接

- 按当前子任务的验收条目检查 CLI 的外部行为和实际产物。交接时写明运行过的命令、验证结果、未验证项及原因。区分模拟测试与真实模型推理、Blender 渲染。
- 分别评价原始运动对导演指令的响应和观众从成片读出的反应。注明评价对应的版本，不把后处理的改善归给模型。
- 首轮实验使用三个配对种子，共六个表演样本。每个样本导出背景字幕卡版和纯表演版，共十二个视频。首次评价前，匿名评审包与揭盲映射分开保存。
- 由人类记录首次评价，Agent 负责准备材料、揭盲后对照编排与成片并整理报告。工程验收关注流程可重放、样本完整和评价可追溯，模型表现不佳也应如实记录。
