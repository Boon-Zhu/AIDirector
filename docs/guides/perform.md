# 单句有声表演

`perform` 按顺序调用现有语音、强制对齐、LDN、Blender 和 FFmpeg 阶段。先按各阶段说明安装项目、对齐、GPT-SoVITS 和 Blender 环境并启动本机语音服务。输出和配置含台词、素材路径与参考文字，应放在私有本地目录。

准备本地 TOML，路径相对该文件解析：

```toml
[perform]
speech_config = 'speech/config.toml'
align_python = 'align/venv/Scripts/python.exe'
align_model = 'align/model'
ldn_source = 'ldn/source'
ldn_config = 'ldn/config.toml'
checkpoint = 'ldn/checkpoints/strata_s0.pt'
render_config = 'render/config.toml'
names = 'ldn/names.json'
ffmpeg = 'tools/ffmpeg.exe'
```

推荐分两步运行，以实际定时台词编写合法的 LDN notes：

```powershell
python -m aidirector perform prepare --config <本地配置.toml> --text '好，我知道了。' --before 30 --after 30 --out <新目录>
# 检查 timeline.json、timeline.script.json 和 timeline.wav，按照 LDN 格式编写 notes.json。
python -m aidirector ldn validate --source <LDN源码目录> --timeline <目录>/timeline.json --notes <notes.json>
python -m aidirector perform finish --out <目录> --notes <notes.json> --actor-asset <演员.vrm> --document <编排剧本.md> --seed 17
```

停顿单位为 30 FPS 整帧，声音不会被拉伸。notes 的 `hz` 必须为 30，`n_frames` 必须与 `timeline.json` 一致；其他内容须符合官方 LDN 格式。生成运动前保存 notes、三组配对种子、实际音频、时间轴、编排文档及输入哈希到 `plan.json`。如果已知道对齐后的准确总帧数，也可使用 `perform run --config ... --text ... --before 30 --after 30 --out ... --notes ... --actor-asset ... --document ... --seed 17` 一次运行。每次使用新目录，避免覆盖原始结果。

`ldn validate` 调用本地官方源码的 `validate_track` 并检查时间轴帧数，输出 JSON；校验、冻结和推理都按官方词表检查显式 value 与 dir 的符号。向量事件只检查指定轴，零值允许，省略时由官方解码器决定。冲突时 JSON 的 index 从 0 起算。校验通过仍不保证 header 的中性值适合角色或生成结果符合表演意图。

成功输出 JSON 包含 `performance.mp4` 和计划路径；每个阶段的 stdout/stderr 日志及原始产物保留在输出目录，失败 JSON 的 `stage` 标识故障阶段。`timeline.wav` 含台词前后静默，FFmpeg 合成时从零时刻与 30 FPS 视频对齐，不加入音乐。`render/` 保留无声视频、逐帧图片与 Blender 场景。对齐失败不会继续生成运动；合成与对齐仍须人工听辨和核对，模型返回成功并不保证内容或时间准确。

已经完成对齐的目录也可单独冻结并重放，不需要语音服务或 LLM：

```powershell
python -m aidirector perform freeze --prepared <已对齐目录> --notes <notes.json> --actor-asset <演员.vrm> --document <编排剧本.md> --document <表达损失.md> --seeds 17 23 42 --out <新的计划目录>
python -m aidirector perform replay --plan <计划目录>/plan.json --seed 17 --out <独立的新输出目录>
```

`--document` 可重复，保存原文件名和副本；请同时包含原始剧本、目标片段、编排和表达损失记录。`run`、`finish` 同样支持 `--document` 与三个 `--seeds`（默认 17、23、42），选用的 `--seed` 必须属于其中。计划保存实际音频、强制对齐结果及模型标识、停顿、指令、配置、LDN 源码与权重、语音权重和参考音频、演员 VRM 与渲染场景的哈希。角色资产与语音资源的哈希记录其来源；重放使用冻结音频和已验证的场景，无需这些来源文件。重放校验冻结文件、场景、LDN 源码与运行配置，变更时拒绝执行；它重新生成运动与视频，不覆盖计划或既有输出。计划和输出包含私有路径和文本。跨硬件不保证逐位一致。单次 `run`、`finish` 和 `replay` 尚不支持阶段恢复。

从冻结计划生成全部三对样本（无需 LLM 或语音服务）：

```powershell
python -m aidirector perform pairs --plan <计划目录>/plan.json --out <不存在的新目录>
```

`pairs.json` 记录计划哈希、每个样本的种子、条件、目录及运动和有声视频哈希。各目录保存 `motion.npz`、生成元数据、无声渲染、逐帧图片、Blender 场景、`performance.mp4` 和阶段日志。基线保留台词特征，采用官方空 notes 条件的训练先验中性行，清空观测、状态、趋势和约束掩码；平滑后不做指令重投影。导演组使用完整冻结 notes。两组使用相同计划、种子、声音、场景和渲染设置。不会挑选样本或附加美术修正。

输出及映射包含分组和种子，须与匿名评审材料分开保管。该命令遇错停止并保留已完成和未完成产物。恢复配对批次：

```powershell
python -m aidirector perform status --out <配对目录>
python -m aidirector perform resume --out <配对目录>
python -m aidirector perform rerender --out <配对目录> --seed <计划中的种子> --condition <baseline或directed>
```

三个命令均输出 JSON。`status` 校验冻结计划和依赖，逐样本报告 `pending`、`incomplete`、`invalid` 或 `complete` 及最近阶段。`incomplete` 既可能仍在执行，也可能已中断，状态查询不检测进程是否存活；`complete` 表示运动及有声视频的哈希与清单匹配，不代表已通过人工视听评价。`resume` 跳过哈希有效的样本，重新执行其余样本的运动生成、渲染和合成，不调用语音服务；`rerender` 校验并复用指定样本已记录哈希的运动，只重新渲染和合成该样本；运动缺失或不匹配时拒绝执行。未完成、损坏或被指定重渲染的旧目录保留在 `history/`。冻结计划或外部依赖发生变化时命令拒绝继续；请在新目录冻结并生成新实验，保留原实验。一次只运行一个操作进程，禁止与其他进程同时修改同一批次。Windows 上中断父进程不保证 Blender 等子进程同步退出；恢复前须确认该批次不再有残余渲染或写入进程，必要时仅停止属于该批次的进程树。状态和历史均包含分组与种子，应保持私密。真实模型不保证跨硬件逐位一致。

## 恢复与接手验证记录

在同一 Windows 环境中，另一个 Agent 阅读本 Skill 和本文，使用项目 Python、CLI 和 JSON 接手了隔离的配对批次；未使用 Codex 专属 API。测试在隔离副本中保留五个已完成样本的清单、运动和有声视频，未复制这些样本的全部中间文件；原始批次完整保留。随后对第六个样本执行真实 LDN 推理与 Blender 渲染并人为中断。首次停止父进程后发现渲染子进程仍在写入；确认并停止属于该次测试的残余进程树后，才由接手 Agent 运行 `perform status`、`perform resume` 和再次查询状态。恢复退出码为 0，六个样本最终均为 `complete`，中断产物保存在 `history/`。

接手前后比较了五个已有样本的运动和有声视频，以及冻结的台词音频和时间轴音频：共 12 个文件的 SHA-256、大小和修改时间均未变化。这个结果支持本次恢复未重做这些文件；未逐一检查所有中间文件，也未进行成片人工视听。单样本重渲染的成功路径通过模拟渲染与合成的 CLI 测试验证，尚未作为本次真实 Blender 恢复的一部分验证。完成状态与哈希一致不代表画面、声音或表演质量通过评价。

复现时，在私有隔离目录复制配对批次并保留其冻结计划引用，先记录已完成样本的运动、视频及冻结音频的哈希、大小和修改时间。只中断自己启动的测试渲染，确认其全部子进程和写入均已停止，再按上面的 `status`、`resume`、`status` 顺序运行并复核记录。不要对唯一的原始实验或正在运行的批次做中断测试；评审前应将包含分组信息的状态、日志及历史与匿名材料分开保存。

## 重放后的核对

保持计划和输入摘要不变，另存重放输出。按[渲染指南](render.md#曲线与演员适配)分别比较时间曲线和演员响应。已保存的旧报告可能缺少 processing 和 samples，此时应记录未验证项。
