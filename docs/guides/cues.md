# 局部导演造型原型（#33）

在[PMX 重放](pmx.md)的 v3 眉形和 B2 眼形之后逐帧处理。默认 PMX 命令、推理、平滑和导出 VMD 均不变。仅在本地授权的沃雅妮莎上试过。

## 重放

使用项目 Python 和全新输出目录。pmx.json 配置 source、演员、render 如 PMX 指南。选择有 motion.npz.json 的已核验运动，plan 指向对应的冻结目录，须有 plan.json、timeline.json、timeline.script.json 和 timeline.wav。入口核对运动、vrm-v3 输入、定时台词、时间轴和音频摘要。沿用已有强制对齐，缺失或不匹配时停止。依赖 Pillow、Blender、FFmpeg 与同目录的 ffprobe.exe。

~~~powershell
python -m tools.cue_demo --config .local/pmx.json --actor 0 --plan .local/plan --cues docs/guides/cues.example.json --out .local/run1
~~~

默认固定头肩近景。加 `--framing face` 复用 PMX 局部检查机位。将[合成事件示例](cues.example.json)复制到私有目录，改眉的 delay 为 4 或眼的 strength 为 0.7，再指定新目录即可重放。无需改代码或推理。

## 事件

按源帧从 0 开始，每秒 30 帧。timing 引用共享时间段。start 为进入前的零点，经过 enter 帧达到峰值，再保持 hold 帧，经过 exit 帧回到当时的原始重放。linear 线性过渡，smooth 用三次平滑曲线。进入和退出至少一帧，示例不做骤切。delay 仅在错时版平移整个事件，均为非负整数。enabled 关闭或 strength 为 0 时无影响，强度上限 1。每版单独检查越界和同区非零窗重叠，冲突报错。

造型决定保留动作，具体 PMX 键见 [PRESETS](../../tools/director_cues.py)。未指定区域及头颈、眼球朝向照常重放。

| region | shape | 保留和接管规则 |
|---|---|---|
| brows | level 平缓、worried 困扰 | 将 v3 眉权重向目标插值。满强度保持时眉形固定 |
| eyes | half 半睁、smile 笑眼 | 保留 B2 左右眨眼，按两眼较小的剩余开度分配双侧造型，淡出原有眯眼和睁大 |
| mouth | short 短嘴线、down 嘴角下压 | 保留あ和お。距离发音不足 5 帧或已有开口时减弱，开口权重和达到 0.15 或在对齐字内完全让位。不强行闭嘴 |
| eyes | squeeze 夸张挤眼 | 独立第四版用满幅笑い接管眼睑，遮住正常眨眼。眼骨继续动，退出按当前帧混回。没有验证可用的点眼替换资产，不画点眼 |

## 观看和定位

只把 review 子目录交给首次观看者，按记录.txt 先描述变化和自然度，再问关系与情绪。按[匿名评审指南](review.md)封存后再看 private-key.json。这里是四个导演版本的回归演示，独立于首轮六样本评审。

工程片 compare.mp4 从左到右为现有重放、同时、错时、仅挤眼。先比较第二与第三列的时序，再比较第一与第四列的接管。使用播放器 0.5 倍速，或按源帧除以 30 定位秒数。comparison.json 在渲染前记录输入、版本和参数，tracks 下按版本和源帧查 events 及 index。index 对应 report.json 的 poses 和四位数 PNG，同源同权重帧只渲染一次。media.json 记录解码核验。除 review 外均含工程信息，放在私有目录。

示例用 171 帧回归素材，属于 #32 的 regression。半睁在 8–65 帧生效，困扰眉从 8–65 延至 16–73，短嘴线从 8–57 变为 12–57。第 58–124 帧是原有台词。挤眼在 84–106 帧生效，107 帧恢复。不要将该片段的剧情解释为示例关系。原始 LDN 对指令的响应没有重新评分，观众能否读出变化和自然度待人工记录。独立验证需另选留出样本。
