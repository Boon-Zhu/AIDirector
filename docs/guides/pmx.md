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

check 不启动 Blender。render 为每位演员写入编号子目录，report.json 给出图片索引、摘要、相机和测量。用上左和上右顶点按距中线的距离分段，记录内外各三分之一的平均竖向位移和有效点数。结果为骨骼旋转之前的 PMX 单位，不含眼球转动和投影遮挡。缺少眉部键时标为不可测。诊断目录含条件和私有路径，不能交给盲评人。
