# 三维演员校验

此命令为 hinzka VRoid Female 检查 52 个 ARKit 形态键，生成固定机位的已知姿势校验片及可复用 Blender 场景。它不是 LDN 推理或成片渲染。Blender 5.0.1 和带 MPEG-4 编码器的 FFmpeg 必须单独安装。

## 资产与许可

使用 [hinzka/52blendshapes-for-VRoid-face](https://github.com/hinzka/52blendshapes-for-VRoid-face) 的 `VRoid_V110_Female_v1.1.3.vrm`。作者 README 允许个人及商业使用、修改和再分发，但要求遵守第三方权利；下载文件内的 VRM 元数据仍标有 `Redistribution_Prohibited`。本流程仅在本地使用，不将资产或其副本提交、分发，发布之前须重新核实当前许可及第三方条款。首测下载文件 SHA-256：`36d6d242999d580bd0d3bcd8656bb2d4d5d4839f187d8198226bda905e1d9114`。校验文件身份并保留自己的许可记录；其他资产不可假定兼容。

## 配置和运行

在仓库外或忽略目录中建立 TOML（以下路径仅为示例，用本机路径替换；建议使用绝对路径）：

```toml
[actor]
blender = 'C:/path/to/blender.exe'
asset = 'C:/path/to/VRoid_V110_Female_v1.1.3.vrm'
ffmpeg = 'C:/path/to/ffmpeg.exe'
output = 'C:/path/to/actor-validation'
```

```powershell
python -m aidirector.actor validate --config C:/path/to/config.toml
```

成功时标准输出是包含 `status`、`report`、`scene` 和 `video` 的 JSON，失败返回非零状态并输出错误 JSON。Blender 的日志写在输出目录的 `blender.log`。输出目录中同名校验文件会被覆盖；每次运行请使用专用目录。VRM 以 glTF 二进制容器导入，复制为 `actor-input.glb`；不要分享此副本。路径若为相对路径，按运行命令时的工作目录解析。

`report.json` 列出 52 个通道、缺失项、没有顶点位移的形态键和姿势顺序。程序检查形态键实际顶点位移，并非自动判断表达方向或视觉质量。`pose-01.png` 至 `pose-11.png` 分别是中性、眨眼、微笑、张嘴、皱眉、头部平移、头部旋转、向左、向右、向上、向下看；每张一秒，拼为 1920×1080、30 FPS 的无声 `actor-validation.mp4`。这些是离散姿势，不能用来评估动作连续性。`actor-scene.blend` 保留相机、灯光、材质、固定身体姿势和形态键及头部骨骼动画，供后续阶段检查和复用；预览片不包含导演指令。

头部骨骼使用 Blender 局部坐标：平移 `(0.015, 0, 0)`、XYZ 欧拉旋转 `(0, 0, 15°)`。此资产的 ARKit 视线形态键只造成非常细微的眼部变形，校验片的视线因此采用左右眼骨骼旋转；`report.json` 记录每个姿势双眼虹膜顶点中心在相机坐标系的 X、Y，便于核对方向。左右以演员自身视角为准，与画面左右相反。打开视频逐项核对实际方向、面部变形及身体是否固定；这些校验不构成从 LDN 63 维坐标到角色的完整映射。材质通过 Blender 内置 glTF 导入，VRM 特有材质可能与其他 VRM 查看器不同。
