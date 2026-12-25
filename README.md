# AI Director

使用 [AI Director Skill](skills/ai-director/SKILL.md) 从自由格式剧本编排单角色表演：提供本地剧本、目标角色、目标片段及配置，Agent 按 Skill 保留原文、编排和表达损失，并调用 CLI。剧本和生成产物应留在私有本地目录。

完整有声流程、冻结实验计划及无需 LLM 或 TTS 的独立重放见 [表演说明](docs/perform.md)。三维演员校验、语音、强制对齐与渲染分别见 [演员说明](docs/actor.md)、[语音说明](docs/speech.md)、[对齐说明](docs/align.md) 和 [渲染说明](docs/render.md)。

六个配对样本完成后，按[匿名评审说明](docs/review.md)导出可发送的评审材料，并单独保存揭盲映射。

[首轮实验报告](docs/experiment-01.md)记录了三组配对、人工反馈与结论边界。报告含揭盲信息，请在匿名评审后阅读。

## LDN 推理（Windows、Python 3.12）

项目环境与 Blender、GPT-SoVITS 环境分开。安装 NVIDIA 驱动和 Python 3.12，创建项目 `.venv`。从 [LDN 官方仓库](https://github.com/shurandaa/Layered-Director-Notes-for-Facial-Motion-Generation) 获取源码，按其说明安装依赖及从官方数据集下载权重，并核对 `SHA256SUMS`。例如在 PowerShell 中：

```powershell
py -3.12 -m venv .venv
git -c core.autocrlf=false clone https://github.com/shurandaa/Layered-Director-Notes-for-Facial-Motion-Generation.git .local/ldn/source
.venv/Scripts/python -m pip install -r .local/ldn/source/requirements.txt --extra-index-url https://download.pytorch.org/whl/cu128
.venv/Scripts/python -m pip install huggingface_hub
.venv/Scripts/hf download Shuran11/Layered-Director-Notes-for-Facial-Motion-Generation --repo-type dataset --local-dir .local/ldn/data
```

数据集完整下载较大；也可用 `hf download` 指定所需文件，包括 `checkpoints/strata_s0.pt`、`SHA256SUMS` 和样例数据。按照官方仓库说明检查哈希。权重由 PyTorch 反序列化，只使用可信来源。

克隆时保留 LF：Windows Git 若将官方 JSON 常量转换为 CRLF，官方校准文件的内置哈希检查会失败。已有受影响的克隆可在该源码目录执行 `git -c core.autocrlf=false checkout -- strata/assets` 恢复原文件，再重试。

创建本地 TOML 配置（路径可相对配置文件），不提交本机路径或资产：

```toml
[ldn]
source = "ldn/source"
```

使用官方 notes 和 script JSON 格式，时间为 30 FPS；详见官方 `strata/notes.py`、`strata/script.py`。英文脚本需要官方 NLTK 数据并设置 `STRATA_NLTK_DATA`。调用：

```powershell
.venv/Scripts/python -m aidirector ldn generate --config .local/config.toml --checkpoint .local/ldn/data/checkpoints/strata_s0.pt --notes .local/notes.json --script .local/script.json --out .local/motion.npz --seed 0 --device cuda
```

标准输出为 JSON，成功时 `motion.npz` 内 `x` 是经过官方后处理的 `(帧数, 63)` 数据：52 面部、3 头部平移、6 头部旋转、2 视线；命令检查帧数、维数和有限值。相邻的 `motion.npz.json` 记录种子、设备、版本、路径及输入和输出 SHA-256。错误以非零退出码和 JSON 报告。`--device cpu` 可用于诊断，但不能替代 GPU 验收。官方处理包含头部平滑和重新投影；该输出没有额外美术修正。

```powershell
.venv/Scripts/python -m unittest discover -s tests
```

### 复现官方验证集样例

将官方 `clips.json`、`scripts.json`、`names.json`、`curves_val.npz`、`nltk_data` 和权重下载到 `.local/ldn/data` 并核对 `SHA256SUMS`。使用随仓库提供的辅助工具从验证集的首条轨迹按官方编码器生成 notes 和脚本；它们是本地样例数据，不提交到仓库。

```powershell
.venv/Scripts/python tools/prepare_ldn_sample.py --source .local/ldn/source --data .local/ldn/data --out .local/ldn/sample
$env:STRATA_NLTK_DATA = (Resolve-Path .local/ldn/data/nltk_data).Path
.venv/Scripts/python -m aidirector ldn generate --config .local/config.toml --checkpoint .local/ldn/data/checkpoints/strata_s0.pt --notes .local/ldn/sample/notes.json --script .local/ldn/sample/script.json --out .local/ldn/sample/motion.npz --seed 0 --device cuda
```

为运行真实 GPU 集成测试，设置 `AIDIRECTOR_LDN_TEST_ROOT` 为含 `config.toml`、`checkpoints/strata_s0.pt`、`sample/notes.json`、`sample/script.json` 的目录，并设置上述 NLTK 环境变量，然后运行 unittest。未设置时该测试跳过。
