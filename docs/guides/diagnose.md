# 运动诊断与局部预览

用项目 Python 3.12 和 NumPy 从完整运动中定位值得复看的帧。所有命令都要求新输出目录。诊断结果保留通道、版本和输入摘要，按本地实验材料管理，勿放入匿名评审包。

## 先看曲线

```powershell
python -m aidirector diagnose --motion motion.npz --names names.json --out scan
python -m aidirector diagnose --motion motion.npz --names names.json --after finished/input.json --out paired
python -m aidirector diagnose --before finished/input.json --after stabilized/input.json --out compare
$report = Get-Content compare/diagnostics.json -Raw | ConvertFrom-Json
$report.candidates | Where-Object channel -eq 'browInnerUp'
```

这一步无需 Blender、音频或模型。原始输入遵循[渲染格式](render.md)。也可直接读取渲染器保存的完整 `input.json`，其中的 `motion` 是进入 Blender 之前的曲线，尚未应用 Blender 的形态键截断和骨骼分配。若使用[眉眼增益](render.md#可选的眉眼增益)，曲线已包含增益阶段的限幅，诊断会保留 `expression_gain`。旧格式按渲染协议固定为 30 FPS。两版须具有相同的原运动和名称文件 SHA-256、通道顺序及帧数。工具记录中间文件摘要，配对依赖其中保存的来源声明，不能证明文件未经修改。

`diagnostics.json` 的 `tracks.before` 和可选的 `tracks.after` 各含版本、摘要、单位和逐帧记录。纯表演从 0 起算，`seconds = frame / 30`，工程帧号为 `blender_frame = frame + 1`，不含背景卡。除未驱动的中性项外，`values` 记录形态键系数、相对平移和视线代理值。`delta` 为本帧减上一帧，首帧为 null。其中 `head.rotation` 单独给出正交化后相邻姿态的相对转角（0–180 度），不代表角加速度。退化旋转会中止诊断。

每版每个有变化的通道取绝对变化最大的一帧，并列取最早者，向前后各扩三帧，到边界为止。例如合成尖峰的一个候选项如下。

```json
{"track":"before","channel":"browInnerUp","unit":"coefficient","change":0.7,"frame":4,"range":[1,7]}
```

候选项按版本和通道排列，不跨单位排名。正常眨眼和扫视也会入选。复看时检查幅度、方向、时点和保持时间，其他局部峰值可从逐帧记录选取。

## 只渲染目标帧段

沿用本地 [render.toml](render.md) 的 `[render]` 配置。可追加以下区域，值替换为当前演员 Face 网格上材质名的子串。匹配区分大小写，匹配多个材质时合并顶点。省略整个表只检查头骨和预览，指定了空区域则报错。

```toml
[regions]
brow = "Brow"
iris = "Iris"
liner = "Eyeline"
lashes = "Eyelash"
```

```powershell
python -m aidirector diagnose --before finished/input.json --after stabilized/input.json --config render.toml --candidate 0 --out peak
python -m aidirector diagnose --before finished/input.json --after stabilized/input.json --config render.toml --frames 10 16 --out window
```

`--candidate` 用相同输入重新计算候选列表，按从 0 开始的下标选择。`--frames` 的两端均包含。使用同一演员场景和机位，检查保存的场景摘要和映射比例。完整曲线写入关键帧后只渲染指定区间，半分辨率，采样数读取配置中的 `render.samples`（正整数，省略时为 24）。修正版皮肤关闭逐帧降噪，单次采样会产生明显黑点。建议至少使用 24，评审近景可用 64。每版子目录保留输入、日志、报告、按工程帧号命名的 PNG 和从零播放的无声 `performance.mp4`。视频第 0 帧对应区间起点，源时间见主报告。不保存场景。原版与修正版之间还可能有灯光和材质变化，隔离单个因素时要选择其余设置一致的版本。

主报告的 `preview` 和各版 `projection.json` 记录实际头骨世界朝向的帧间转角及 Blender 求值网格的投影位移。起点非零时额外求值上一帧，不额外渲染。源帧 0 无前帧，转角为 null、区域为空。

| 字段 | 测量条件 |
| --- | --- |
| screen | 原机位投影，含头颈运动 |
| local | 把头骨变换还原到静止姿态后投影 |
| shapes | 在 local 基础上将眼球骨骼转角归零 |
| eyes | 在 local 基础上保留眼球转角，将输入驱动的形态键归零 |

`max_px` 是最大顶点位移，`center_px` 是区域所有顶点均值的位移。按全分辨率相机换算，双眼共用材质时中心合并计算。要求固定相机和不改变顶点顺序的网格。数值包含实际绑定响应，未考虑遮挡和材质透明度，不能视为成片可见像素或线性相加的贡献。

运行 `python -m unittest discover -s tests -v`。已知姿势集成测试需设置 `AIDIRECTOR_DIAG_TEST_CONFIG`（含 brow、iris 的本地配置）和 `AIDIRECTOR_RENDER_TEST_NAMES`。用单独头动、扬眉、扫视检查隔离，并核对局部帧号。新演员还需人工确认区域选择和绑定。
