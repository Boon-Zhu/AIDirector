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

`ldn validate` 调用本地官方源码的 `validate_track` 并检查时间轴帧数，输出 JSON；它检查语法，不保证 header 的中性值适合角色或生成结果符合表演意图。

成功输出 JSON 包含 `performance.mp4` 和计划路径；每个阶段的 stdout/stderr 日志及原始产物保留在输出目录，失败 JSON 的 `stage` 标识故障阶段。`timeline.wav` 含台词前后静默，FFmpeg 合成时从零时刻与 30 FPS 视频对齐，不加入音乐。`render/` 保留无声视频、逐帧图片与 Blender 场景。对齐失败不会继续生成运动；合成与对齐仍须人工听辨和核对，模型返回成功并不保证内容或时间准确。

已经完成对齐的目录也可单独冻结并重放，不需要语音服务或 LLM：

```powershell
python -m aidirector perform freeze --prepared <已对齐目录> --notes <notes.json> --actor-asset <演员.vrm> --document <编排剧本.md> --document <表达损失.md> --seeds 17 23 42 --out <新的计划目录>
python -m aidirector perform replay --plan <计划目录>/plan.json --seed 17 --out <独立的新输出目录>
```

`--document` 可重复，保存原文件名和副本；请同时包含原始剧本、目标片段、编排和表达损失记录。`run`、`finish` 同样支持 `--document` 与三个 `--seeds`（默认 17、23、42），选用的 `--seed` 必须属于其中。计划保存实际音频、强制对齐结果及模型标识、停顿、指令、配置、LDN 源码与权重、语音权重和参考音频、演员 VRM 与渲染场景的哈希。角色资产与语音资源的哈希记录其来源；重放使用冻结音频和已验证的场景，无需这些来源文件。重放校验冻结文件、场景、LDN 源码与运行配置，变更时拒绝执行；它重新生成运动与视频，不覆盖计划或既有输出。计划和输出包含私有路径和文本。跨硬件不保证逐位一致；当前不支持自动恢复失败阶段。

从冻结计划生成全部三对样本（无需 LLM 或语音服务）：

```powershell
python -m aidirector perform pairs --plan <计划目录>/plan.json --out <不存在的新目录>
```

`pairs.json` 记录计划哈希、每个样本的种子、条件、目录及运动和有声视频哈希。各目录保存 `motion.npz`、生成元数据、无声渲染、逐帧图片、Blender 场景、`performance.mp4` 和阶段日志。基线保留台词特征，采用官方空 notes 条件的训练先验中性行，清空观测、状态、趋势和约束掩码；平滑后不做指令重投影。导演组使用完整冻结 notes。两组使用相同计划、种子、声音、场景和渲染设置。不会挑选样本或附加美术修正。

输出及映射包含分组和种子，须与匿名评审材料分开保管。该命令遇错停止并保留已完成和未完成产物；目前不支持断点恢复，不要覆盖已有目录。真实模型不保证跨硬件逐位一致。
