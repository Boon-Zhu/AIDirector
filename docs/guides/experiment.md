# 批量对照实验

已有一份或多份 [perform 冻结计划](perform.md)，需要比较导演条件、处理版本、眉眼增益或不同演员场景时，使用 `python -m aidirector experiment`。固定三组种子的首轮实验仍可使用 `perform pairs` 和原有的 [review](review.md)。

## 准备本地清单

在私有目录保存 `matrix.toml`。每个 source 定义一份源运动，每个 variant 定义一套渲染设置。下面得到两份运动、四个有声视频。同一行只改变后处理，同一列只改变导演条件。

```toml
[[source]]
name = "control"
plan = "plan/plan.json"
seed = 17
condition = "baseline"

[[source]]
name = "notes"
plan = "plan/plan.json"
seed = 17
condition = "directed"
# 若已有对应运动和同目录的 motion.npz.json，取消下一行注释
# motion = "pairs/directed-17/motion.npz"

[[variant]]
name = "mouth"
finish = "vrm-v1"

[[variant]]
name = "stabilized"
finish = "vrm-v2"
```

- 清单中的路径相对 TOML。两组名称各自唯一，名称不会用作输出路径。种子必须属于该计划。计划、种子和条件相同的源只列一次。对照不同编排时，可指定不同 plan，另行核对音频与时间轴是否相同。
- 省略 motion 时每份源调用一次 LDN。提供运动时，校验帧数、63 通道、有限值、条件、种子、指令、定时台词、权重、配置、源码和运动摘要，缺失或不符会停止。保留配套的原始 NPZ 和生成元数据。执行期间保留原计划、外部资源和导入文件。
- finish 支持 raw、vrm-v1、vrm-v2、vrm-v3，含义见[渲染指南](render.md)。vrm-v3 可分别指定 `brow_gain` 和 `squint_gain`，默认为 1。所有修正版共用该源导出的视素。
- 每个 variant 可选 `render_config = "actor-b.toml"` 覆盖计划中的渲染配置。使用已校验且兼容当前渲染器的演员场景。场景在渲染 TOML 中使用本机绝对路径，跨工作树也建议给 Blender 和 FFmpeg 使用绝对路径。映射比例由渲染 TOML 中的 translation_scale 和 gaze_scale 控制。比较演员时，除场景和必要的标定外，保持处理、镜头、采样和构图一致。此入口不自动补键或转换 PMX。

## 执行和验收

在目标分支的工作树根目录运行。可以复用其他目录里的 Python 解释器，确保 `python -c "import aidirector; print(aidirector.__file__)"` 指向本工作树。每个工作树使用独立批次目录。

```powershell
python -m aidirector experiment freeze --spec .local/matrix.toml --out .local/batch
python -m aidirector experiment run --experiment .local/batch
python -m aidirector experiment verify --experiment .local/batch
python -m aidirector experiment review --experiment .local/batch --out .local/watch --private .local/key
```

1. freeze 要求新目录。在开始运动生成前写入规范化的 experiment.json 和摘要 lock.json。清单中的原计划、覆盖配置、场景和导入运动按引用与摘要冻结。修改原 TOML 不会改变已冻结的批次。改变条件时另建批次。
2. run 在各 source-NNN/motion 下生成或复制运动，按需导出视素。每个 variant-NNN 独立保存渲染输入、工程、逐帧 PNG、报告、日志、无声渲染和合成后的 performance.mp4。使用已有时间轴声音，不调用语音服务或重做对齐。按清单顺序从 000 编号。
3. 中断后检查是否仍有 Blender 或写入进程，再对同一批次运行 run。一次只允许一个写入者。已完成且摘要匹配的阶段会跳过。失败或损坏的阶段目录保留在对应 source-NNN/history 中。外部依赖变化时停止。恢复使用相同的代码版本与运行环境。
4. verify 只读。检查计划与来源、阶段绑定、运动和元数据、渲染输入、报告、无声视频、有声视频及 results.json 的一致性。返回非零表示输入变化、缺失或校验失败。未逐帧校验 PNG、工程和媒体可播放性。分辨率、音画时长、噪点等质量检查由 #25 跟进。
5. review 必须先通过验证。将所有有声 MP4 打乱并按编号复制到一个新目录，另存映射至另一新目录。两者不能互相包含。只交付匿名视频目录。首次评价由人记录，映射、批次清单和诊断报告留在组织者一侧。此命令提供基础匿名导出，分组同步播放与记录界面由 #24 跟进。

命令输出 JSON。results.json 的 samples 提供每个样本的来源名称、变体名称、种子、条件、帧数、批次相对目录、源运动和视频摘要。需要比较两个版本的曲线时，对各自的 render/input.json 使用 [diagnose](diagnose.md)。
