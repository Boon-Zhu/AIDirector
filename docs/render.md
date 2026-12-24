# LDN 运动渲染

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
