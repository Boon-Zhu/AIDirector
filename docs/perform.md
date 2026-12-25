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
python -m aidirector perform finish --out <目录> --notes <notes.json> --seed 17
```

停顿单位为 30 FPS 整帧，声音不会被拉伸。notes 的 `hz` 必须为 30，`n_frames` 必须与 `timeline.json` 一致；其他内容须符合官方 LDN 格式。生成运动前保存 notes、种子、实际音频、时间轴及输入哈希到 `plan.json`。如果已知道对齐后的准确总帧数，也可使用 `perform run --config ... --text ... --before 30 --after 30 --out ... --notes ... --seed 17` 一次运行。每次使用新目录，避免覆盖原始结果。

`ldn validate` 调用本地官方源码的 `validate_track` 并检查时间轴帧数，输出 JSON；它检查语法，不保证 header 的中性值适合角色或生成结果符合表演意图。

成功输出 JSON 包含 `performance.mp4` 和计划路径；每个阶段的 stdout/stderr 日志及原始产物保留在输出目录，失败 JSON 的 `stage` 标识故障阶段。`timeline.wav` 含台词前后静默，FFmpeg 合成时从零时刻与 30 FPS 视频对齐，不加入音乐。`render/` 保留无声视频、逐帧图片与 Blender 场景。对齐失败不会继续生成运动；合成与对齐仍须人工听辨和核对，模型返回成功并不保证内容或时间准确。

当前命令不会自动恢复或重放失败的任务；保留失败目录诊断，使用新目录重新运行。冻结计划记录输入和配置的哈希，后续恢复与重放功能须验证文件和版本一致后才能复用。
