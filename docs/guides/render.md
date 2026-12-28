# LDN 运动渲染

检查原始 NPZ、比较已有修正版或只渲染一小段，见[运动诊断与局部预览](diagnose.md)。

将 #3 演员校验的 `actor-scene.blend` 和 #2 的 `(T, 63)` LDN 结果交给 Blender 后台渲染。输出无声；该阶段没有合成、对齐或后期美术增强。需要项目 Python 环境中的 NumPy、独立 Blender 与 FFmpeg。

在本地建立 TOML，所有路径按运行时工作目录解析：

```toml
[render]
blender = 'C:/path/to/blender.exe'
ffmpeg = 'C:/path/to/ffmpeg.exe'
scene = 'C:/path/to/actor-scene.blend'
translation_scale = 0.01
gaze_scale = 1.0
samples = 8
```

```powershell
python -m aidirector render --config C:/path/to/render.toml --motion C:/path/to/motion.npz --names C:/path/to/names.json --out C:/path/to/new-output
```

`names.json` 使用与生成运动相同的数据集的文件；必须有 52 个不同名称、首项 `_neutral` 和 `hz: 30`。`motion.npz` 包含有限的非空 `x`，形状为 `(T,63)`。输出目录必须为空，以免覆盖已有结果。成功的 JSON 指向 `performance.blend`、`performance.mp4` 和 `report.json`；每帧 PNG、映射输入 `input.json`、Blender 日志也保留在该目录。视频为固定机位 1920×1080、30 FPS、无声 MPEG-4，帧数为 T，时长为 T/30 秒。原始 NPZ 不修改。

映射按官方 `names.json` 的原始索引：第 0 项 `_neutral` 没有对应形态键，不驱动角色；其余 51 项按名称直接映射。角色的 `tongueOut` 没有源通道，置零；其他无源形态键沿用输入演员场景的初始值。数值超出形态键的 [0,1] 范围时截断并在报告计数。头部平移为 MediaPipe 相机空间的 clip-relative 坐标，转换到角色头骨局部空间，乘 `translation_scale`；这不是已校准的米。头部 6D 按官方顺序读取旋转矩阵前两列，Gram–Schmidt 正交化，转换到头骨局部坐标；退化帧用单位旋转并在报告列出。这里假设 MediaPipe 相机轴与 Blender 相机轴均为画面右、画面上、朝相机；此资产和场景需要通过已知动作验证，其他演员不得直接假定兼容。

视线顺序是 pitch、yaw：正值分别指画面上、画面右。使用该演员的双眼骨骼，乘 `gaze_scale` 后作为骨骼局部旋转；眼部形态键仍按原样映射。官方验证数据的视线单位是未标定的虹膜偏移代理，而非弧度；将其转换为骨骼旋转的比例是明确的演员适配参数，并非物理标定。报告记录两项比例、源通道、额外形态键、截断数与退化帧。可用已知姿势渲染核对方向，真实结果的视觉质量及输入坐标标定仍须人工检查。

运行自动化检查：`python -m unittest discover -s tests`。设置 `AIDIRECTOR_RENDER_TEST_CONFIG` 和 `AIDIRECTOR_RENDER_TEST_NAMES` 才运行真实 Blender 已知姿势集成测试；未设置则跳过，不代表真实渲染通过。

## 单独导出演员修正版

使用同一次对齐生成的时间轴和单声道 PCM16 WAV。先在 LDN 环境导出逐帧视素名称，再通过项目环境的渲染命令使用。视素输出文件必须尚不存在。

```powershell
python -m aidirector ldn visemes --source C:/path/to/ldn --timeline timeline.json --out visemes.json
python -m aidirector render --config render.toml --motion motion.npz --names names.json --out finished --visemes visemes.json --audio timeline.wav
```

同时指定两个参数才启用 `vrm-v1`。不提供时保留原始 LDN 渲染。声音只用于调节张嘴幅度，渲染仍导出无声视频，后续合成沿用原音频。不能用这版衡量 LDN 原生口型精度。

- 仅面向当前校验演员。把以 `_SKIN` 结尾的自发光皮肤换为贴图漫反射，调整双区域灯。原头发、服饰和眼睛保留原材质。建议在渲染配置中使用 `samples = 24` 或更高，修正版关闭逐帧降噪，可选 `cuda = true` 启用 Cycles CUDA。
- 固定头骨平移，保留原始旋转和视线。固定躯干场景下牺牲了头部前后及左右移动。
- 用 LDN 官方视素与每帧音量引导张嘴和圆唇，保留有限的原始下颌动作。双唇音回到中性口型，微笑和其他嘴部通道降幅。字内视素仍按 LDN 规则分配，并未测量逐音素边界。可能削弱刻意的嘴部表演。
- 输入与报告保留音频、视素和原运动摘要。此模式仅用于独立修正版，原始配对样本、实验计划与匿名包保持不变。

### 可选的眼部与头颈优化

在上面的修正版渲染命令末尾加 `--stabilize` 可导出 `vrm-v2`。省略时沿用原修正版。请使用新输出目录，保留前一版供复看。

```powershell
python -m aidirector render --config render.toml --motion motion.npz --names names.json --out stabilized --visemes visemes.json --audio timeline.wav --stabilize
```

该模式面向当前 30 FPS 演员。输入和输出帧数相同。先在时间轴上做双向对称的高斯平滑，边界延用端点值。视线的标准差为 1.6 帧，眼周形态键 1.5 帧，眨眼 0.95 帧。眨眼保留 65% 各眼信号并混合 35% 双眼均值，减少单眼突变。可能削弱极短的眨眼、有意的单眼动作和快速扫视。

头部先将 6D 列向量正交化，再以 3.5 帧标准差平滑并重新正交化。此法针对近景小角度运动，不适用于大角度翻转。若基向量退化则停止。颈骨用四元数球面插值承担 28% 目标旋转，头骨在各自的静止基底中应用剩余旋转。颈骨必须是头骨的直接父骨骼。头骨保持零局部平移，颈骨转动仍会带来少量自然的头部位置变化。肩膀、躯干和其他身体骨骼保持固定，不在这里实现身体移动。

`report.json` 中的 `finish` 和 `neck_share` 可用于核对版本与颈骨分配。复看时检查眼皮是否仍能完整闭合、转头是否拖沓、短暂低头是否保留。帧间位移降低本身不能证明表演更自然。

### 单独平滑眉毛

在 `--stabilize` 后追加 `--smooth-brows`，另选输出目录，导出 `vrm-v3`。不加此参数可复现上一轮的头眼修正版。左右眉下压、左右眉尾上扬和眉心上扬各自做标准差为 2.1 帧的对称高斯平滑。持续的左右眉差异不做平均，短促的挑眉可能变弱。眼皮、视线、嘴部和头颈沿用 `vrm-v2`。复看时应同时检查眉毛抽动和有意皱眉的可读性。

### 可选的眉眼增益

在 vrm-v3 完成时间平滑后，用两个独立参数控制五路眉形和左右眯眼。两者默认均为 1.0，保持原曲线。大于 1 的设置要求同时使用 `--stabilize --smooth-brows`，以及该版所需的视素和音频。倍率必须是大于或等于 1 的有限数。每次用新的输出目录。

```powershell
python -m aidirector render --config render.toml --motion motion.npz --names names.json --visemes visemes.json --audio timeline.wav --stabilize --smooth-brows --brow-gain 1.3 --squint-gain 1.3 --out gain13
python -m aidirector diagnose --before stabilized-brows/input.json --after gain13/input.json --out compare13
```

对每个启用的通道，取完整片段的中位数 m，将每帧 x 变为 `m + gain * (x - m)`，随后限制到 [0, 1]。左右独立计算。对照组与增强版使用同一份原始运动、配置、视素和时间轴。头颈、视线、眨眼、睁眼、脸颊和嘴部沿用 vrm-v3。片段内持续存在的动作可能接近中位数，增益也会放大短暂突变。

`finish` 仍为 `vrm-v3`。启用增强后，`input.json`、Blender 的 `report.json` 和诊断的相应轨道提供 `expression_gain`，记录倍率、各启用通道的中位数与超出上下限的帧数。增益阶段的截断计入 `below_zero` 和 `above_one`，与后续 Blender 的 `clamped_values` 分开。局部预览直接使用已保存的结果，不会按截取区间重新计算。详细依据见[表情显示增益](../experiments/ldn-display-gain.md)。

## 曲线与演员适配

temporal.py 在 30 FPS 的 LDN 通道空间计算音频能量、对称平滑和旋转正交化。finish.py 提供当前演员的视素目标、嘴形混合系数、固定躯干策略与表情增益。原始路径不应用这些修正。rig_blender.py 将相机空间旋转按骨骼静止基底转换，在相机空间分给颈部后只把剩余旋转交给头部。眼骨轴、皮肤材质与绑定属于演员设置。

诊断顺序为原始 NPZ、input.json 的 motion、performance.blend 中的实际骨骼与网格，最后核对成片。report.json 记录 processing、输入摘要、平移和视线比例、实际采样数及可选颈部分配。帧号从源数据的 0 对应到 Blender 的 1。

## 交付前检查

`python -m aidirector quality --video render/performance.mp4 --report render/report.json --config render.toml` 检查无声输出。有声合成版改用对应视频并加 `--sound`。使用 FFmpeg 同目录的 ffprobe。结构错误失败，review 的帧号从源运动 0 起算。旧报告缺实际采样数时保留 unchecked，不能用输入配置推定实际采样。

可在私有渲染配置增加下表。示例只适合特定 960×540 机位。face 为 x、y、宽、高，delta 为暗点与两轴邻域亮度差，spots 为允许数量。contrast 是区域灰度标准差下限，低对比度只能提示检查出画。repeat 是连续相同帧的重复次数，只触发复查。静止、暗场和眨眼均不可据此判定表演失败。

```toml
[quality]
size = [960, 540]
face = [448, 270, 68, 24]
delta = 80
spots = 5
contrast = 4
repeat = 15
```
