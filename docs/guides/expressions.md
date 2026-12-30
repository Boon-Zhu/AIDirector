# 持续造型补偿（#33 第一阶段）

选用已有 PMX v3 眉形和 B2 眼形重放。控制器只调整指定部位，不改变原始运动、头颈、视线、材质和全局映射。每帧以当前重放为起点。事件版仍可[单独复查](cues.md)。

## 运行

先按 [PMX 指南](pmx.md)设置演员、source 和渲染配置，使用带 motion.npz.json 的已验证运动与配套冻结计划。需项目 Python、Pillow、Blender、FFmpeg 和同目录 ffprobe.exe。入口复用事件版的输入核验，检查配套的 vrm-v3 输入、运动、定时台词、时间轴和音频摘要。强制对齐缺失、越界或不同步时停止。

~~~powershell
python -m tools.expression_demo --config .local/pmx.json --actor 0 --plan .local/plan --styles docs/guides/expressions.example.json --out .local/expressions-01
~~~

输出必须用新目录。比较计划 comparison.json 在渲染前记录配置、预设系数、源摘要、演员、映射版本及逐帧索引。同一源帧的相同权重只渲染一次。使用 512 方图头肩近景、Cycles 8 采样、无降噪，优先 CUDA。这个预览设置只用于本入口。report.json 的 poses 按 tracks 中的 index 查找，frame 是从零起算的源帧。media.json 记录解码核验结果。

## 导演如何指定造型

将[示例](expressions.example.json)复制到本地。顶层选择要比较的组，每组 1–5 项，自动增加原重放。单部位组只能指定对应部位。只想试一组组合时可以用下面的完整文件。

~~~json
{"combined":[{"brows":{"preset":"worried"},"eyes":{"preset":"half","strength":0.6},"mouth":{"preset":"short"}}]}
~~~

省略部位沿用原重放，空组合关闭补偿。strength 范围 0–1，省略采用推荐值。保持导演接口简单，原生形态键及强度上限在 [演员配方](../../tools/expression.py)中标定。仅试过沃雅妮莎，缺少所需键或使用空键时停止。

| 部位 | 预设和推荐强度 | 运动兼容方式 |
|---|---|---|
| brows | level 平缓 .85、worried 困扰 .95、sharp 锐利 .9 | 以整体升降配合倾角偏置。双侧共用键给单侧原有动作留余量。零强度保持原眉形 |
| eyes | drooping 下垂 .85、upswept 上挑 .85、half 半睁 .85 | 用眼角调整轮廓，上睑另按已有眨眼、眯眼和睁大减弱。较闭的一侧决定双侧余量。零强度保持原眼形 |
| mouth | short 短嘴线、short_downturned 短而下弯、smile 微笑、parted 微张，均 .85 | 选定后静默完全接管，强度零为中性闭嘴。按实际定时台词首尾各 5 帧平滑交接，字间不足 10 帧维持说话状态 |

眼形曲线是依据 B2 权重的近似保护，不直接测量瞳孔。低头、刘海遮挡、强眯眼、微张露白和组合时的眉眼距离应看成片复核。系统不自动判定神态是否协调。

## 对照顺序与人眼评审

首次观看只交付 review 目录。按记录.txt 先独立描述变化，再判断自然度、关系与情绪。可记录无明显差异。封存后再看 private-key.json 和工程片。首次观感由人填写，不设评分硬门槛。

工程片单部位均从左至右，首列为原重放，后续按配置顺序。brows.mp4、eyes.mp4、mouth.mp4 同位置裁剪以便观察。示例 combined.mp4 按两行三列排布。

| 原重放 | 生气方向 | 不屑方向 |
|---|---|---|
| 开心方向 | 困惑方向 | 悲伤方向 |

这些名称仅表示参考意图，不代表台词剧情或观众结论。开心保留自然开合，困惑保留原眼形，悲伤偏向下垂眼和较浅下弯嘴线。用播放器半速或源帧除以 30 定位。171 帧回归片段重点看 36、105、138 帧的开合及 58–124 帧的说话交接。原 LDN 对指令的响应和补偿后观感需分别评估。独立验收另按 [#32 验证集](validation.md)执行。第二阶段再做短暂颜艺及所需的额外贴图。
