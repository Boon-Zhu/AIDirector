# 二次元三维表情生成选型

**优先验证 Facial Motion Generator 与 Gene 的组合。** 这条路线有二次元三维演员的展示和公开代码。若要保留中文定时台词、戏剧停顿和逐事件导演控制，目前没有核实到能完整替换 LDN 的二次元专用权重。以下为公开论文和项目说明核查，未下载权重或运行推理。

## 有 MMD 演员演示的生成模型

[Facial Motion Generator](https://github.com/cl-ait/facial-motion-generator) 从声音预测 52 维 ARKit 权重，可通过 OSC 发送，作者提供训练和推理脚本。[论文](https://www.anlp.jp/proceedings/annual_meeting/2026/pdf_dir/C1-15.pdf)图 1 用 Gene 演示发音，训练与评价使用 NVIDIA Claire 数据。尚未确认预训练权重下载地址、中文表现或按指令编排无声反应的能力。演示也没有证明可以直接导出 VMD。

[Gene](https://github.com/mmdagent-ex/gene) 提供 PMX、PMD、184 个形态键及示例对话动作，同时支持 MMD 基础表情和 Perfect Sync。可在同一张脸上比较连续系数驱动与原生表情组合，减少换演员引入的差异。作者列有署名要求、使用指南和商业使用联系说明，使用前需核对。现有[演员校验](../guides/actor.md)针对 hinzka VRoid VRM，不能据此认定 PMX 可直接导入。

若希望先试有权重的声音基线，[LAM-A2E](https://github.com/aigc3d/LAM_Audio2Expression) 提供权重和音频文件推理入口，输出 ARKit 系数。它面向写实 LAM 头像，仅适合检验有声段。接入前仍需核对通道顺序、数值范围和采样率。

## 专门做二次元的模型解决哪一步？

| 项目 | 已有能力 | 对当前项目的价值 |
| --- | --- | --- |
| [Blendshape Generation for Models with Disconnected Parts](https://arxiv.org/html/2610.35076v1) | 针对 VRoid 分离的面部网格生成 52 个形态键 | 换缺少形态键的演员时值得跟踪。当前演员已有 52 键，论文不负责预测每帧的动作 |
| [Talking Head Anime 4](https://github.com/pkhungurn/talking-head-anime-4-demo) | 提供模型下载，用手动参数或摄像头驱动单张动漫立绘 | 可参考夸张表情的视觉效果，输出为二维画面，仍需外部表演控制 |
| [CartoonAlive](https://human3daigc.github.io/CartoonAlive_webpage/) | 从立绘构建可驱动的 Live2D 角色 | 适合二维角色制作，不能为已有 PMX 生成台词表演 |
| [Anime2Lip](https://github.com/crosbyquent/Anime2Lip) | 作者报告用英日动画片段训练 Wav2Lip，输入视频与声音 | 面向二维口型，未验证中文和眉眼动作 |

另有可直接看表情设计的 [SoullinkEmotion3D](https://github.com/nanlingyin/SoullinkEmotion3D)。它支持 VRM，提供 24 种状态和独立眉眼嘴、头部、视线控制，可手动测试，也可接文本语义服务。它用规则映射情绪和面部动作，不能直接导入 PMX。建议只在本地手动试验惊讶、嫌弃等姿势，不上传剧本。

## MMD 能否直接生成全脸表情？

本次检索中、日、英文公开资料，尚未找到可下载权重并复现的模型，能从台词或语音直接预测 PMX 三维演员的眉、眼、口形态键权重序列，并导出 VMD。判断候选方案时，要看模型实际预测什么。

| 项目 | 输入与输出 | 用于本项目还缺什么 |
| --- | --- | --- |
| [audio2vmd](https://github.com/EliseWindbloom/audio2vmd) | 从音频生成 VMD 口型，可调 A、I、O、U 四种元音的强度 | 眉眼表演和视线 |
| [readfacevmd](https://github.com/errno-mmd/readfacevmd) | 用 OpenFace 从照片或视频估计面部关键点、动作单元和头部姿态，再生成 VMD | 需要已有的参考表演，无法仅凭台词生成 |
| [Digital Dance Group（2015）](https://iwanao731.github.io/projects/digitaldancegroup/jp-projects/Synthesis_Facial_Animation/) | 从音乐和舞蹈动作估计情绪的效价与唤醒度，再合成表情 | 未展示对白驱动或按导演指令控制表演 |
| [song2vmd](https://github.com/skyflash521/mmd-toolbox/blob/main/tools/song2vmd/README.md) | 日语歌声生成元音口型 | 作者明确排除其他语言、眨眼、眉毛和情绪 |

若目标是让 MMD 三维演员承接现有 LDN 表演，可先选一位演员，逐项验证闭眼、皱眉、嘴角和元音口型，再检查组合动作。将映射后的曲线单独导出，保留 LDN 原始输出，便于定位表情损失发生在哪一步。

## 最小验证方案

[动作保留实验](retention.md)中，真实推理的强扬眉经处理保留 81%，但持续睁眼在原始输出中已未达到预期。另一组 vrm-v3 四段成片中，一位评审人均未读出鲜明情绪。两项观察不能单独证明画风是主因。

1. **先验证表情是否画得出来。** 在同一位演员上制作静态惊讶、嫌弃和克制三个姿势，分别使用 ARKit 通道与演员原生组合。先核对眼裂、眉眼距离和嘴角，再请人无提示辨认。若静态姿势也难读，优先调整形态键设计。
2. **再验证动作能否保持。** 冻结计划，复用已有 30 FPS 运动，比较同一演员的两种映射。固定头部运动、视线、声音、口型和机位。检查停顿中睁眼能否保持、眨眼后能否恢复。原始信号缺失时，单独导出手工关键帧对照，不能把补出的动作算作模型能力。
3. **最后比较生成模型。** 对同一段已强制对齐的中文录音，在同一绑定上比较 LDN 和语音模型，分别记录口型、眉眼峰值及持续时间。另用完全相同的静音输入要求两种相反反应，检查模型是否有条件接口来区分意图。按[匿名评审指南](../guides/review.md)由人先记录读出的情绪、强度和自然度，再揭盲核对原始曲线。本文不放入评审包。
