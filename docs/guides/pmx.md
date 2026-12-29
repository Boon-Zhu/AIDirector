# 本地 PMX 姿势检查

在项目 Python 安装 NumPy，渲染额外需要 Pillow 和已校验的 Blender 场景。只读解析覆盖 PMX 2.0/2.1 的顶点、三角形、材质、骨骼和表情段。物理与材质表情不参与变形。只使用授权输入。

在私有目录建立 pmx.json。路径相对配置文件，render 指向现有渲染 TOML。按演员填写分层材质名，第一项是保留网格，其余只合成贴图。按 PMX 材质顺序叠加。pivots 依次给出颈、头、左眼、右眼，height 为左眼世界高度，scale 是 PMX 到场景单位的比例。

```json
{"render":"render/config.toml","poses":"poses.json",
 "actors":[{"id":"A","file":"actor/model.pmx","layers":["目","目2","瞳"],
 "hide":[],"height":1.45,"scale":0.095,"pivots":["首","頭","左目","右目"]}]}
```

poses.json 可写为 `{"neutral":{},"half":{"まばたき":0.5},"turn":{"gaze":0.1,"下左":0.3}}`。gaze 为眼骨水平旋转弧度，其余为原生顶点表情权重。多位演员时在 actors 追加配置。重做 #20 时使用已保存的 13 组私有姿势清单，包含第 88 帧的历史权重。

```powershell
python -m aidirector pmx check --config .local/pmx.json --actor A
python -m aidirector pmx render --config .local/pmx.json --out .local/poses
python -m aidirector pmx render --config .local/pmx.json --actor A --frames 88 89 --out .local/replay-88
```

局部重放需在配置顶层添加 source，包含 names、motion、input 三个文件路径和 input 的已核验 sha256。input 为对应 vrm-v3 的 input.json。源帧从零起算，两端均包含。沿用 tools/pmx_curves.py 的 lower_lids 映射，不重新推理。VMD 另用 `python -m tools.pmx_curves names.json motion.npz output --v3 input.json` 导出。

### 眼形基线 B2（#28）

沃雅妮莎、奥黛塔和达妮卡后续适配对照统一显式传入 `--brows v3 --eyes b2`。更换演员时保持同一 source 和帧范围。B2 仅用于帧重放，报告的 mapping 包含 `+eyes-b2`。省略 `--eyes` 或指定 `--eyes legacy` 复现旧版 lower_lids。静态姿势和独立 VMD 导出沿用原流程。键使用量与待优化项见[眼形记录](../experiments/eye-study.md)。

~~~powershell
python -m aidirector pmx check --config .local/pmx.json --actor 0 --frames 0 170 --brows v3 --eyes b2
python -m aidirector pmx render --config .local/pmx.json --actor 0 --frames 0 170 --brows v3 --eyes b2 --out .local/eyes-b2
~~~

### 眉形对照（#27）

**后续演员适配对照固定使用 `--brows v3`。** 对比单闭、口型或组合变化时，两组都显式传入该参数。旧版整体升降用 `--brows lift` 复现。这里的基线指眉形映射版本，与 LDN 是否启用导演指令分开记录。

默认 `--brows lift` 仍用整体升降。实验选项 `v1`、`v2`、`v3` 仅在沃雅妮莎上标定，须同时指定单个演员和源帧区间。请先核对本地演员编号。命令不按编号判断资产身份。分别输出同一段的各版重放，按报告的 frame 对齐，图片从 0000 开始。只覆盖眉键，沿用已有平滑、头眼、口型和时序，不改变 VMD。

~~~powershell
python -m aidirector pmx check --config .local/pmx.json --actor 0 --frames 0 170 --brows v2
python -m aidirector pmx render --config .local/pmx.json --actor 0 --frames 0 170 --brows v1 --out .local/brows-1
python -m aidirector pmx render --config .local/pmx.json --actor 0 --frames 0 170 --brows v2 --out .local/brows-2
python -m aidirector pmx render --config .local/pmx.json --actor 0 --frames 0 170 --brows v3 --out .local/brows-3
~~~

这里的 `--brows v3` 是沃雅妮莎的线性增益版本。它和源运动的 `vrm-v3` 平滑设置分开选择。对照时留意 input 中的 expression_gain。若包含增益，读取的幅度已受其影响。见[实际运动与视频对照](../experiments/brow-replay.md)。

复现[三位演员 v3 同步对照](../experiments/brow-family.md)时，固定 source 和帧区间，用同一条 v3 命令分别替换演员编号和输出目录。逐帧比较报告的 frame、motion、weights，再对照各自的实际变形。奥黛塔、达妮卡直接使用沃雅妮莎的系数，未单独标定。

check 不启动 Blender。render 为每位演员写入编号子目录，report.json 给出图片索引、摘要、相机和测量。用上左和上右顶点按距中线的距离分段，记录内外各三分之一的平均竖向位移和有效点数。结果为骨骼旋转之前的 PMX 单位，不含眼球转动和投影遮挡。缺少眉部键时标为不可测。诊断目录含条件和私有路径，不能交给盲评人。
