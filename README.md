# AI Director

使用 [AI Director Skill](skills/ai-director/SKILL.md) 从自由格式剧本编排单角色表演：提供本地剧本、目标角色、目标片段及配置，Agent 按 Skill 保留原文、编排和表达损失，并调用 CLI。剧本和生成产物应留在私有本地目录。

按[有声表演指南](docs/guides/perform.md)制作、冻结或重放表演。三组配对样本完成后，按[匿名评审指南](docs/guides/review.md)导出评审材料，单独保存揭盲映射。

在[文档导航](docs/README.md)中按任务查找各阶段操作指南、架构决策、协作规则和揭盲后的实验复盘。

## 查找工具和运行测试

从[任务与命令索引](docs/README.md#制作与排查)查找实验、渲染、质量检查和评审工具。已装好项目环境时，在当前工作树根目录运行以下命令。新工作树可直接指定已有项目解释器。

```powershell
.venv/Scripts/python -m aidirector --help
.venv/Scripts/python -m aidirector doctor --stage project
.venv/Scripts/python -m aidirector test
```

常规测试不需要私有素材。按[本地指南](docs/guides/local.md)配置真实集成测试及各阶段诊断。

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

### 复现官方验证集样例

将官方 `clips.json`、`scripts.json`、`names.json`、`curves_val.npz`、`nltk_data` 和权重下载到 `.local/ldn/data` 并核对 `SHA256SUMS`。使用随仓库提供的辅助工具从验证集的首条轨迹按官方编码器生成 notes 和脚本；它们是本地样例数据，不提交到仓库。

```powershell
.venv/Scripts/python tools/prepare_ldn_sample.py --source .local/ldn/source --data .local/ldn/data --out .local/ldn/sample
$env:STRATA_NLTK_DATA = (Resolve-Path .local/ldn/data/nltk_data).Path
.venv/Scripts/python -m aidirector ldn generate --config .local/config.toml --checkpoint .local/ldn/data/checkpoints/strata_s0.pt --notes .local/ldn/sample/notes.json --script .local/ldn/sample/script.json --out .local/ldn/sample/motion.npz --seed 0 --device cuda
```

为运行真实 GPU 集成测试，设置 `AIDIRECTOR_LDN_TEST_ROOT` 为含 `config.toml`、`checkpoints/strata_s0.pt`、`sample/notes.json`、`sample/script.json` 的目录，并设置上述 NLTK 环境变量，然后运行 `python -m aidirector test --suite ldn`。缺少配置造成跳过时，该命令返回非零。
