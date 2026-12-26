# 轻薄本与移动设备能否在对话间生成表演

2026-12-26 · [#18](https://github.com/Boon-Zhu/AIDirector/issues/18) · 仓库基准 `eddcc1b`。本轮只读代码、已有运行记录和公开资料。保留 GPT-SoVITS v2、FunASR FA-ZH、LDN 和现有制作顺序。LLM 走 API，不计本地模型资源。手机和平板按 Android 考察，骁龙 8E 指第一代 Snapdragon 8 Elite。

**如果要等当前 CLI 交付有声 MP4，几秒内接话没有现实依据。** 现有六段 9.9 秒视频仅 Blender 出完帧就要 93–98 秒。如果目标是拿到整句 WAV 和同步运动，RTX 5050 Laptop 最接近现有运行环境，核显本可以先用 CPU 分段验证。手机上已有同系列语音模型利用 NPU 快于实时的证据，但现有 Python 和 CUDA 流程无法直接部署。现在还没有理由仅凭硬件规格换模型。

## 一轮对话要等多久

[制作流程](../../aidirector/perform.py)依次生成整句音频、强制对齐、确定导演指令并冻结计划、生成运动、渲染、合成。分开记录两个终点。

1. **推理就绪**从台词可用到 WAV、30 FPS 时间轴与 63 通道运动均可用。实际等待还包括核听、编排或 API 往返，应分列。对齐失败终止，不能估时。当前 CLI 需要完整输入，无法凭首个音频包开始同步表演。
2. **成片就绪**还要等 Blender 和 FFmpeg。仅拿到运动无法在当前流程里直接观看。若将来考虑实时驱动三维演员，需另行验证每帧 33.3 ms 的显示预算、同步和画面质量，本轮未改呈现方式。

以 5 秒语音为例，假设本地推理可等 3 秒，其他环节合计用 1 秒，留给 TTS 的实时率（RTF，合成秒数除以音频秒数）最多为 0.4。若可等 5 秒则放宽到 0.8。若其他环节已经超时，单独加快 TTS 无法达标。这两档只用于比较。分母使用实际语音长度，另记戏剧停顿增加的运动帧数。

### 已有记录能说明什么

| 历史记录 | 观测 | 适用范围 |
| --- | --- | --- |
| 单次制作，2.74 秒 WAV，含停顿共 113 帧，LDN 记录为 RTX 5070 Ti Laptop、PyTorch 2.11.0+cu128 | 语音约 7.05 秒，对齐约 11.26 秒，LDN 约 3.20 秒，三段约 21.5 秒 | 按输入保存至语音日志、清单至对齐日志、冻结计划至 LDN 日志的文件修改时间差重建。含子进程与加载，排除两阶段间准备计划的间隔。单次粗估，无法区分冷启动与算子耗时 |
| [首轮实验](experiment-01.md)最终一轮，六份渲染输入均为 vrm-v3、Cycles、CUDA、24 采样、1080p、30 FPS | Blender 5.0.1 日志第 297 帧保存时分别为 93.375、96.937、94.375、93.297、94.937、97.719 秒，约为片长的 9.4–9.9 倍 | 同一段内容，非六种负载。未含后续视频编码和混音。不能据此预测 5050 帧率 |

这是两批独立记录，不相加。原始日志和素材保留在本机。尚无目标设备上三阶段连跑、热启动分布、内存峰值或功率数据。

## 现有模型与运行条件

按本地配置指向的主要文件统计，1 MiB = 2²⁰ 字节。

| 阶段 | 权重文件约 MiB | 运行条件和风险 |
| --- | ---: | --- |
| [语音](../../aidirector/speech.py) | GPT 148、SoVITS 101、中文 BERT 621、CNHuBERT 180 | 本机 v2 服务使用 CUDA 半精度。每次请求先调用两次设权重接口，再请求非流式 WAV。需查同权重是否重载、参考音频是否重复编码。CPU 验证用独立配置关闭半精度。自回归语义生成有串行依赖 |
| [强制对齐](../../aidirector/align.py) | FA-ZH 151 | 默认 CPU，每次启动独立 Python 并创建 AutoModel。先分离导入、加载、特征提取和模型耗时。移动端还要复现 16 kHz 前处理、中文文本处理、字界和帧校验 |
| [运动](../../aidirector/ldn.py) | strata_s0 20.5 | 独立 CLI 可指定 CPU，当前 perform 调用省略设备参数，默认 CUDA。核显不会自动接管。权重小也需重复运行网络 |

以上共约 **1,222 MiB（1.19 GiB）**，未计其他前端资源、Python、框架、驱动、三维场景和临时缓冲。磁盘大小无法推出最低 RAM 或显存。TTS 服务常驻时与后续进程可能同时占用内存。建议先选 16 GiB 核显本和 12 GiB 手机做测试，另用 8 GiB 设备查内存压力。这些是采样档位，尚不能作为采购下限。

本地检查点配置为 W96、25 步 DDIM、repaint_u=1。[上游采样代码](https://github.com/shurandaa/Layered-Director-Notes-for-Facial-Motion-Generation/blob/5b0e723212a92c76d47f3d4e495583cf11f7b7c1/strata/sampler.py)用 96 帧窗口，步幅 48 帧，末窗贴尾。90、150、300 帧分别需 1、3、6 个窗口，每步可以批处理多个窗口和条件分支。短句也要补齐窗口。优先测试 CPU，若需加速可试固定窗口的网络前向，保留外层采样、约束投影和后处理。尤其要检查旋转约束导致的 CPU 回读。

## 各设备值得验证的路径

以下转图和后端适配均为后续候选工作。当前实现没有这些非 CUDA 加速路径。

| 设备 | 当前可做 | 后续验证重点 |
| --- | --- | --- |
| RTX 5050 Laptop | 最接近现有 Windows CUDA 路径，FA-ZH 仍走 CPU | [官方规格](https://www.nvidia.com/en-us/geforce/laptops/compare/)为 8 GB GDDR7、35–100 W。记录实际功耗档和常驻服务下的峰值显存，分别测插电与电池。不能保证场景装得下 |
| Intel 核显轻薄本 | 先测 CPU 语音、对齐与独立 LDN | 选 Core Ultra 一台，按[OpenVINO 支持表](https://docs.openvino.ai/2026/about-openvino/release-notes-openvino/system-requirements.html)核对具体 GPU、NPU 和驱动，比较 CPU 与导出子图。旧核显另测 |
| AMD 核显轻薄本 | 同样先测 CPU，核显共享系统内存 | 可选 Radeon 780M 档。符合 DX12 条件时试 [ONNX Runtime DirectML](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html)，有受支持 NPU 的机型再试 [Ryzen AI](https://ryzenai.docs.amd.com/en/latest/inst.html)。不能从核显型号推定 NPU 支持 |
| [天玑 9400](https://www.mediatek.com/products/smartphones/mediatek-dimensity-9400) 手机或平板 | Android 需移植。CPU 做流程控制和基线，Immortalis-G925 GPU 作浮点对照 | NPU 890 有 [LiteRT NeuroPilot](https://developers.google.com/edge/litert/next/mediatek) 支持，MT6991 有同系列 TTS 数据，移动端优先 |
| [骁龙 8 Elite](https://www.qualcomm.com/smartphones/products/8-series/snapdragon-8-elite-mobile-platform) 手机或平板 | 同样需移植，Oryon CPU 与 Adreno GPU 作对照 | [LiteRT Qualcomm](https://developers.google.com/edge/litert/next/qualcomm)列出 SM8750。Hexagon 可试 QNN。若走 [ONNX Runtime QNN EP](https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider.html)，需固定动态形状，按长度分档并核对掩码和尾部 |

## NPU 能否省电

[ailia Voice 的 MT6991 测试](https://docs.ailia.ai/en/voice/neuron-bench.html)提供了最接近的速度证据。Android 16、GPT-SoVITS V2 Pro 标准版、日语三种句长、非流式，每句预热一次后合成五次，排除加载和参考设置。CPU ONNX 加权 RTF 为 2.283，Neuron Adapter INT16 混合执行为 0.310，提速 7.37 倍。短句平均 2.32 秒、RTF 0.401，即等待约 0.93 秒。T2S 编码器、CNHuBERT 和说话人验证仍用 CPU。

[同系列 QNN 测试](https://docs.ailia.ai/en/voice/qnn-bench.html)中骁龙 8+ Gen 1 从 3.508 降至 0.302，只能佐证高通路径。没有据此推算 8 Elite 的速度。[上游版本表](https://github.com/bilibili/GPT-SoVITS/wiki/GPT%E2%80%90SoVITS%E2%80%90features%28Latest%E2%80%90Including%E2%80%90v5%29)区分 v2 和 V2 Pro。上述结果未覆盖本项目中文前端、当前权重、FA-ZH、LDN 或渲染，也没有整机焦耳数据。

**速度优势值得实测，低功耗尚未证实。** 优先测语义解码和波形合成，检查逐步调度、张量复制、CPU 回退和量化质量。FA-ZH 与 LDN 若 CPU 已够快，先保留 CPU。每轮能量等于功率对时间的积分，平均功率和每轮能量可能朝不同方向变化。

## 下一轮实测顺序

1. 用现有机器先跑原流程，分别记录进程启动、权重切换、语音、对齐、冻结、LDN、渲染和封装。再单列同模型预加载实验，确定历史约 11 秒的对齐耗时中有多少来自启动。基线保持不变。
2. 选约 2、5、10 秒中文语音，固定参考、种子和停顿规则。全链重合成必须重新对齐与冻结。跨设备单测对齐用同一 WAV，单测运动用同一冻结计划。先测 Intel、AMD CPU 与 5050 对照，再决定是否投入转图。
3. 手机先在 MT6991、SM8750 比较当前 v2 的 CPU、GPU、NPU 混合路径，再接对齐和运动。手机、平板按整机分报。记录系统、驱动、精度、回退算子、模型加载时间、内存峰值和失败率。每档多次冷启，热态至少 30 轮，报告中位数及 P95。
4. 固定亮度、网络、环境温度与对话节奏，连续运行至少 15 分钟。用外接功率计或可校准的设备电源轨记录同一测量边界下的平均瓦数、每轮焦耳、扣空闲后的增量焦耳和温度，比较首尾延迟。仅在质量、等待均可接受且能量下降时推荐 NPU。
5. 人工核听漏字、重复和音色，检查字界与 30 FPS 帧误差。分别核对原始运动对导演指令的响应、修正版成片中观众读出的反应。保留原始输出，避免把后处理变化归给模型。
