# 中文语音强制对齐

对每段已经听辨确认的单声道 16 位 PCM WAV，使用 FunASR FA-ZH 和已知中文台词推理字级时间戳。此步骤不识别漏字或重复：强制对齐会试图把给定文字贴到声音上，结果必须与实际音频一起听辨核对。输入只支持汉字、空白和附在前一个字上的标点；其他文字须先人工处理。时间戳异常、字数不匹配、纯静音、重叠、越界或无法转换为不重叠的 30 FPS 帧时停止，不估时。不同片段的采样率必须一致。

使用独立 Python 3.12 环境安装 `funasr==1.4.30`、`modelscope==1.40.3`、`kaldi-native-fbank==1.24.0`、与平台匹配的 PyTorch，以及官方 LDN 所需的 `numpy` 和 `pypinyin`。不要改写 GPT-SoVITS 或 Blender 的环境。下载 `iic/speech_timestamp_prediction-v1-16k-offline` 到本地目录，并保留官方模型文件。例如使用隔离环境的 Python：

```powershell
python -m pip install funasr==1.4.30 modelscope==1.40.3 kaldi-native-fbank==1.24.0 numpy pypinyin
python -c "from modelscope import snapshot_download; print(snapshot_download('iic/speech_timestamp_prediction-v1-16k-offline', cache_dir='<本地模型目录>'))"
```

PyTorch 需按本机平台安装。模型下载路径和 LDN 官方源码路径由调用者指定，不提交模型或本地配置。准备 UTF-8 JSON，路径相对清单文件；停顿为 30 FPS 整帧数，分别是首段前、相邻片段间、末段后。每个音频文件完整保留，包含其中已有静音。

```json
{
  "before_frames": 30,
  "between_frames": [15],
  "after_frames": 30,
  "segments": [
    {"audio": "first.wav", "text": "第一句。"},
    {"audio": "second.wav", "text": "第二句。"}
  ]
}
```

```powershell
python -m aidirector.align --manifest <清单.json> --model <FA-ZH模型目录> --ldn-source <LDN源码目录> --output <新结果.json>
```

成功 stdout 为 JSON，生成结果 JSON、同名 `.wav` 和 `.script.json`。WAV 在原始片段之间插入静音，不拉伸声音；结果 JSON 保存原始毫秒时间戳、音频及权重哈希、清单哈希、采样偏移、停顿、30 FPS 台词和总帧数。`.script.json` 可直接传给 `python -m aidirector ldn generate --script`；脚本用官方 `strata.script.features(..., lexical="viseme_v2")` 校验，包括中文口型特征。起点与排他终点取最近帧，LDN 使用含终点的帧区间；音频样本数不能整除帧率时，静音取最接近的采样数，总帧数向上取整。非零退出时 stderr 为 JSON 错误，不输出半成品；已存在任一结果文件时拒绝覆盖，使用新路径重试。

检查字词位置与声音的一致性，尤其留意意外的长停顿；模型成功返回不代表对齐准确。合成语音发生漏字、重复或时间不可信时重新合成并重新对齐。所有清单、录音及结果保存在私有本地目录。
