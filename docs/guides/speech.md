# 本地语音合成

语音阶段通过 GPT-SoVITS 的 `api_v2.py` 本机 HTTP API 生成一条 WAV。项目使用 Python 3.12 标准库；GPT-SoVITS 保持自己的 Python 环境。服务的权重切换会改变该服务进程的状态，请勿与其他推理请求并发使用同一服务。WebUI 可以继续使用自己的进程和端口。

将以下内容保存到**不提交的本地 TOML**，替换为本机素材路径和与参考音频完全一致的文本。相对路径相对于 TOML 所在目录。文件及输出含参考文本、台词与本机路径，应保存在本地私有目录。

```toml
[speech]
url = "http://127.0.0.1:9880"
gpt_weights = "D:/models/gpt.ckpt"
sovits_weights = "D:/models/sovits.pth"
ref_audio = "D:/private/reference.wav"
prompt_text = "与参考录音对应的文字"
prompt_lang = "zh"
text_lang = "zh"
timeout_seconds = 300

[speech.parameters]
seed = 42
top_k = 5
top_p = 1.0
temperature = 1.0
```

支持的参数为 `top_k`, `top_p`, `temperature`, `text_split_method`, `batch_size`, `batch_threshold`, `split_bucket`, `speed_factor`, `fragment_interval`, `seed`, `parallel_infer`, `repetition_penalty`, `sample_steps`, `super_sampling`；省略时采用本版 API 默认值。音频格式固定为非流式 WAV。服务需运行在本机回环地址，路径必须是服务进程可访问的本地文件。

在 GPT-SoVITS 安装目录使用其自带 Python 启动 `api_v2.py`，并以 `-c` 指向复制到本地目录的 `tts_infer.yaml`：权重切换接口会改写这份 YAML，因此不要指向 WebUI 使用的原配置。例如：

```powershell
& <GPT-SoVITS的Python> api_v2.py -a 127.0.0.1 -p 9880 -c <本地配置副本.yaml>
```

在仓库根目录，用项目 Python 运行：

```powershell
python -m aidirector.speech --config <本地配置.toml> --text "今天的天气不错，我们一起出发吧。" --output <本地目录/first.wav>
```

成功时 stdout 为 JSON，WAV 和同名 `.json` 元数据同时保存。元数据包含实际采样帧数、采样率和时长、音频与输入素材 SHA-256、服务地址、台词、参考文本和完整请求参数。标准错误为 JSON 错误，非零退出码表示失败。输出目录必须事先存在；WAV 或同名 JSON 已存在时拒绝覆盖，以便保留每次尝试。更换输出文件名即可重试生成失败、漏字或重复的样本；需人工听辨内容和语调，程序不判断台词正确性。未通过检查的音频不应进入对齐阶段。

若服务不可达，检查端口、服务日志和启动环境；若素材缺失，修正 TOML 路径。API 或模型错误时检查服务日志。完成后停止专用 API 进程；不要调用共享服务的退出接口。不要把本地配置、参考素材或生成结果提交到公开仓库。
