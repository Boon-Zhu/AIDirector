---
name: ai-director
description: 将用户提供的自由格式中文剧本编排为指定单角色的 LDN 有声表演，保留编排和表达损失。
---

# AI Director

在项目根目录工作；先读 `GLOSSARY.md`、`docs/guides/perform.md` 和 `README.md`，按其中的环境说明与本地配置运行。原始剧本、素材、编排和生成产物均放在私有本地目录；不要提交或发布。读取用户提供的剧本和相关上下文，确认目标片段、角色及必需的配置与素材；缺少时报告具体缺项。正常流程不设中途审批。

需要检查制作环境时用 `doctor`。交付前用 `quality` 检查成片，有声视频加 `--sound`。需要批量对照或离线同步评审时，分别查 `experiment` 和 `player`。配置和用法见[任务与命令索引](../../docs/README.md#制作与排查)。

1. 在新的私有工作目录分别保存原始剧本副本、目标连续片段的原文节选、自然语言编排剧本与表达损失记录。逐字保留原文和首测台词，不将其他角色的台词送去合成；其他角色的提问可作为背景说明，勿伪造其声音。编排写明原剧情和新添的表情、头部、视线、反应与台词前后停顿，保持人物处境和情节一致。身体固定、头肩近景；不能实现的动作保留意图并记录限制。
2. `perform` 当前仅处理单句：选择目标角色的连续一句，按剧情在句外安排前后静默（帧数，30 FPS），如需多句或句间停顿，说明当前能力限制，不要合并成改变原意的文本或假称已实现。用项目 Python 执行：

   ```powershell
   python -m aidirector perform prepare --config <本地配置.toml> --text '<目标角色原台词>' --before <帧数> --after <帧数> --out <不存在的新目录>
   ```

   检查 JSON 结果、`timeline.json`、`timeline.script.json` 和 `timeline.wav`；听辨语音、核对文字与逐字起止帧及静默。如果语音漏字或重复，保留失败产物、用新目录重试；对齐失败或内容/时间不符时停下并报告，绝不估时或拉伸语音。`timeline.json` 的 `script.words` 起止帧以表演起点计，`n_frames` 是完整表演总帧数。
3. 用真实定时台词编写 `notes.json`。读取本机 LDN 源码的 `strata/notes.py`、`strata/vocabulary.py` 和 `strata/assets/l2_v2_vocabulary.json` 了解可用族、方向、层和约束；使用经验证的本地 notes 模板作为 header（`rest`、`reference`），清除与本片段无关的 tendency/state/event 和元数据，填入当前 `hz=30`、`n_frames`。不要把样例的情绪或动作无意带入。状态和事件的 `t` 是四个按 30 FPS 量化的秒数，依次表示起始、达到、保持结束、结束；使用实际字词帧和静默为锚点，确保有序、在总帧内，并遵守同一时间线与事件族的重叠规则。选择 LDN 支持的脸、头、视线具体动作，避免把心理状态当成模型已理解的动作。
4. 对编排中每项表演意图记录：直接表达、近似表达或省略；注明对应 notes 条目及时间或省略原因。解释模型只能接受离散动作而非保证心理效果，以及任何画面外、身体动作或无法表达的语义。不要把指令的存在当作实际表演的证明。
5. 在生成运动前验证（`<LDN源码>` 是配置中的 `ldn_source`）：

   ```powershell
   python -m aidirector ldn validate --source <LDN源码> --timeline <输出目录>/timeline.json --notes <notes.json>
   python -m aidirector perform finish --out <输出目录> --notes <notes.json> --actor-asset <演员.vrm> --document <编排剧本.md> --document <表达损失.md> --seed 17
   ```

   第一条调用官方语法校验并检查时间轴帧数；失败则修改 notes 并重新校验。第二条冻结计划并执行 LDN、Blender 和音视频合成。检查 JSON、日志、`plan.json`、`motion.npz`、`performance.mp4`；播放成片核对声音、时长与画面，报告实际观察。命令失败按 `stage` 和输出目录日志定位；单次表演流程不支持恢复，保留失败目录，用新目录重新运行。独立重放使用 `perform replay --plan <计划目录>/plan.json --seed 17 --out <新目录>`，会验证冻结输入并重新生成运动，不调用 LLM 或 TTS。真实推理、渲染和人工听看未完成时不得声称已验证。

使用 `python -m aidirector perform pairs --plan <计划目录>/plan.json --out <新目录>` 生成三对有声表演，保留全部样本和生成记录。输出包含分组与种子，须与匿名评审材料分开保管；按 `docs/guides/review.md` 准备匿名评审包后暂停，交给真人完成首次评价；不得代填评价或提前揭盲。向用户交接私有产物路径、命令、核验结果、表达损失和未验证项。


配对批次中断后，使用 `python -m aidirector perform status --out <配对目录>` 读取 JSON；检查冻结输入和各样本状态。`python -m aidirector perform resume --out <配对目录>` 保留历史并重做未完成或哈希无效的样本，跳过已验证样本，不重新合成声音。只重新渲染一个样本（复用已验证运动）可使用 `python -m aidirector perform rerender --out <配对目录> --seed <种子> --condition <baseline或directed>`。一次只运行一个操作进程；Windows 中断后确认该批次没有残余 Blender 或写入进程再恢复；输入变化时使用新计划和目录，不修改原实验。具体安装、配置、状态含义及限制见 `docs/guides/perform.md`。不要向评审人泄露批次状态中的分组、种子或历史目录。
