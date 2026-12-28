# 从 ARKit 52 到沃雅妮莎的原生 MMD 表情（#20）

**可复用的是筛选、组合与校验方法。** 这份 PMX 能直接区分普通单眼闭合与笑眼单闭，已有多个开口和眉形，但缺独立的左右嘴角、鼻翼和多数唇部细节。建议先按动作建立演员映射，再用导演指令选择要加强的眉形、眼形和嘴角。两个步骤分开保存，才能说明变化来自原始运动还是美术选择。

## 有哪些现成成果

2026-12-27 查阅以下固定版本的实现与许可。另用一份公开情绪配置做了[静态试制](pmx-reference-poses.md#外部情绪配方对照)，未引入外部代码、运行服务、下载权重或验证外部演员。表中候选关系需在目标 PMX 上复验。

| 项目 | 输入、输出与可借鉴部分 | 对本演员的限制 |
| --- | --- | --- |
| [RGB MoCap 的 PMX 求解器](https://github.com/toyxyz/toyxyz_RGBMocap/blob/02d07f104cec54d2896d242fb2f6acb262263ecd/mocap/retarget/pmx_face.py#L21-L102) · [原创部分 MIT](https://github.com/toyxyz/toyxyz_RGBMocap/blob/02d07f104cec54d2896d242fb2f6acb262263ecd/LICENSE) | 从逐帧系数映射到已有顶点表情。先直连同名键，再匹配日文别名。双眼共同量与单眼差量分开。あ、お、う、い共享开口量，圆唇及横向拉伸决定分配 | 最适合作普通映射基线。优先选择ウィンク２在沃雅妮莎上有几何依据。原函数没有覆盖独立眯眼、嘴角下压等动作 |
| [BlendCap Motion Bridge 的合成表](https://github.com/aaAarJimedes/BlendCap-Motion-Bridge/blob/7dd808aadc4279ef19bea463df31a01b225f2aae/blendcap_motion_bridge/face_mapper.py#L24-L97) · [GPL-3.0-or-later](https://github.com/aaAarJimedes/BlendCap-Motion-Bridge/blob/7dd808aadc4279ef19bea463df31a01b225f2aae/README.md#license) | ARKit 到 MMD Tools 形态键，列出候选名、加权和、取最大值及[单闭与双闭互斥](https://github.com/aaAarJimedes/BlendCap-Motion-Bridge/blob/7dd808aadc4279ef19bea463df31a01b225f2aae/blendcap_motion_bridge/face_mapper.py#L188-L259) | 只借鉴候选生成。其视线候选上、下会移动本演员的眉毛。笑い、にこり、にやり在这里分别作用于眼、眉、嘴，不能视为同义词 |
| [dlp3d-ai/audio2face](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/configs/cpu.py#L14-L22) · [MIT](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/LICENSE) | 默认配置依次处理 ARKit 到 MMD、开口与尺度、表情偏移、情绪眨眼。[对应表](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/configs/mmd_arkit_mapping.json)按目标查来源，很多项留空。[情绪配置](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/configs/cpu.py#L82-L128)另列愤怒、厌恶等多套预设 | 可用来设计风格试验。[disgust_4](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/configs/blendshapes_offset/disgust_4.json)同时改眼形、左右眉和嘴型，含本演员缺少的困る２。[偏移函数](https://github.com/dlp3d-ai/audio2face/blob/ceba323464d609759dc25ccefdef6c05179d980b/audio2face/postprocess/offset.py#L62-L80)按给定名称逐项相加，未在函数内处理部位冲突。保留 LDN 眨眼时序，不再加一套随机眨眼 |

[GoWorkFlow](https://github.com/colahzy-hub/GoWorkFlow/blob/978890066c015039b261e99e083fc4fccaf80a85/go_workflow_extension/go_workflow/builtin_scripts/arkit_shape_synthesis.py#L690-L722)用 ARKit 网格位移制作 MMD 形态，[makeVRM](https://github.com/hufeiya/makeVRM/blob/36310e9258c165eebec70a812be5990aca6456e6/.agents/skills/vrm-add-arkit52/scripts/build_vrm.py#L230-L301)向 VRM 追加形态与绑定。两者均不能直接给出现有 PMX 每一帧该用的权重。尤其是多个独立动作已经合成一个形态时，反向查表无法恢复各自幅度。

## 按演员逐通道核对

名称按 [Apple 的动作定义](https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation) 和[仓库 52 键清单](../../aidirector/actor_blender.py)排列。下表的 `{Left,Right}` 等写法展开为两个独立名称。左右以演员自身为准，正面画面左右相反。当前 [lower_lids 映射](../../tools/pmx_curves.py)使用 19 个表情源，输出 15 个原生键。另 32 个表情源未单独驱动，视线取自其他两列。LDN 的 `_neutral` 占第 0 列，不能补作 `tongueOut`。

“已用”只表示脚本使用该输入，不保证保留全部语义。“候选”表示尚需试做。“缺失”表示未找到可独立表达该动作的原生键，默认不驱动，不用无关表情填充。

| ARKit 通道 | 数量 | 沃雅妮莎上的处理 |
| --- | ---: | --- |
| `browDown{Left,Right}` | 2 | 已用 下左、下右。需要内侧下压时，候选 怒り左、怒り右，双侧可测 真面目 |
| `browInnerUp` | 1 | 已用 左右眉整体抬升的一部分。候选 上 搭配 困る，避免眉尾同时过高 |
| `browOuterUp{Left,Right}` | 2 | 已用 上左、上右。候选同侧 上 与 怒り 组合，抵消内端多余上移 |
| `eyeBlink{Left,Right}` | 2 | 已用 まばたき、笑い 及 ウィンク、ウィンク右。普通单闭建议优先测试 ウィンク２、ウィンク２右 |
| `eyeSquint{Left,Right}` | 2 | 已用双侧均值混合 笑い、ジト目、下眼上，左右差异丢失。另测 じと目，注意不可与 ジト目 合并名称 |
| `eyeWide{Left,Right}` | 2 | 已用 びっくり，双侧合并，随闭眼减弱 |
| `eyeLookUp{Left,Right}`、`eyeLookDown{Left,Right}` | 4 | 另走 左目、右目 骨骼。只有缺少独立视线时才考虑用每眼上减下，标定角度 |
| `eyeLookIn{Left,Right}`、`eyeLookOut{Left,Right}` | 4 | 另走眼骨。演员向左时左眼外转、右眼内转，向右相反。双眼共同注视不能完整保留会聚 |
| `cheekPuff` | 1 | 缺失。照れ 是材质变化，不能鼓腮 |
| `cheekSquint{Left,Right}` | 2 | 缺少独立面颊上抬。只需眼下轮廓时可试 下眼上，与眯眼共用上限 |
| `noseSneer{Left,Right}` | 2 | 缺失。保留信号供诊断，不自动转换为怒眉 |
| `jawOpen` | 1 | 已用 あ、お。候选扩为 あ、い、う、お 共享总开口量，按视素核对 え |
| `jawForward` | 1 | 缺少完整前伸。下顎調整 仅适合测试下巴轮廓，未带动牙舌 |
| `jawLeft`、`jawRight` | 2 | 缺失。不能用双侧嘴宽变化替代下颌平移 |
| `mouthClose` | 1 | 已用 减少开口。会丢失张颌时独立合唇的能力，可测试 ん 的闭唇效果 |
| `mouthFunnel`、`mouthPucker` | 2 | 已用取较大值分配 お。候选开口圆唇用 お，小开口前噘用 う 或 口横狭め |
| `mouthLeft`、`mouthRight` | 2 | 缺少整嘴横移。口横広げ、口横狭め 改变宽度 |
| `mouthSmile{Left,Right}`、`mouthFrown{Left,Right}` | 4 | 已用双侧均值之差分配 口角上げ、口角下げ。单侧冷笑需拆键或补键 |
| `mouthDimple{Left,Right}` | 2 | 缺少独立嘴角后拉。不要重复叠加微笑 |
| `mouthStretch{Left,Right}` | 2 | 候选 口横広げ 或 い，双侧合并。说话时与元音共用嘴宽控制 |
| `mouthPress{Left,Right}` | 2 | 缺少单侧压唇。候选 ん 只做双侧试验，不能覆盖双唇音闭合 |
| `mouthLowerDown{Left,Right}`、`mouthUpperUp{Left,Right}` | 4 | 缺少独立唇缘上下移动。元音会连带改变口腔，避免叠加开口 |
| `mouthRollLower`、`mouthRollUpper` | 2 | 缺少上下唇独立内卷 |
| `mouthShrugLower`、`mouthShrugUpper` | 2 | 缺少上下唇独立上移 |
| `tongueOut` | 1 | 本次 LDN 无此源。ぺろっ、てへぺろ 会连带改变嘴部，只供明确指定的表情事件 |
| **总计** | **52** | 不含中性占位 |

## 哪些建议有本地几何证据

对[同一普通版 PMX](pmx-arkit.md)做只读检查。按顶点索引将每个顶点表情展开为与中性网格等长的三维位移，未涉及的顶点置零。先逐个检查左右，再把候选单侧位移相加，比较全网格最大绝对分量误差。

- **闭眼可精确拆分。** ウィンク２ 加 ウィンク２右 恰好等于 まばたき，ウィンク 加 ウィンク右 恰好等于 笑い，两对的最大误差均为 0。把后者当普通眨眼时，合成位移相对 まばたき 的二范数误差约 26%。当前脚本将左右共同量交给双闭键，只有单侧余量受此选择影响。切换前应对比刻意抛媚眼与普通单闭，不能把整段表情差异归给它。
- **眉高和斜率可分别量。** 按演员左眉 22 个顶点的中性横坐标排序，各取最内、最外 4 点求平均。按[上次预览比例](pmx-arkit.md)折算，满幅 下左 两端同降 10.11 px，怒り左 内端降 7.76、外端升 0.43，困る左 内端升 0.83、外端降 3.16。可先指定两端目标高度，再在非负限幅内混合这些形态。仅放大 下左 无法改变眉斜率。
- **先查作用区域。** 将绝对位移最大分量超过 0.00001 的顶点与材质面索引求交。上、下、にこり 各只动 44 个睫眉材质顶点。笑い 涉及睫眉与白目，未动口舌，にやり 涉及 151 个口舌顶点。下顎調整 的 98 个顶点未触及口舌或齿。检查同名键是否属于预期区域，比仅做日文别名替换更可靠。

以上是几何检查和映射建议。未将候选改动合入现有导出器，未验证跨演员迁移、播放器兼容性或观众能否读出嫌弃。下一轮应固定同一运动，分别切换单闭、眉斜率和口型分配。需要加入情绪偏移时另导出一版，避免把风格选择算作 LDN 原生输出。
