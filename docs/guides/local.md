# 本地验收

在要测的工作树根目录使用项目 Python。日常执行 `python -m aidirector test`，只运行 unit（含模拟服务），不需要私有输入。每次使用当前树下独立的 .local/tests 子目录，控制台显示日志路径。失败、零测试或指定集成组有跳过时返回非零。unittest 自动发现 tests 下的 test_*.py，真实测试用 integration 装饰器标组。

私有配置示例保存在 .local/maintenance.toml，路径相对于各自 TOML。perform 指向[制作配置](perform.md)，render 子配置内路径仍按[渲染指南](render.md)解析。其他工作树可传同一份配置的绝对路径。

```toml
[local]
python = '../.venv/Scripts/python.exe'
perform = 'perform/config.toml'
diagnostic = 'diagnostic.toml'
ldn_root = 'ldn'
nltk = 'ldn/nltk_data'
plan = 'replay/final-plan/plan.json'
font = 'assets/font.ttf'
pmx = 'pmx.json'
```

```powershell
python -m aidirector doctor
python -m aidirector doctor --config .local/maintenance.toml --stage render media
python -m aidirector test --config .local/maintenance.toml --suite unit official blender media
python -m aidirector test --config .local/maintenance.toml --suite ldn pairs
```

official 只调官方源码。ldn 使用 ldn_root 下的官方样例、配置和权重，pairs 使用已核验的三种子冻结计划，两组都会实际调用 GPU。blender 渲染已知姿势，media 用 FFmpeg 合成短片。未提供的测试配置项沿用已有环境变量。

doctor 默认列出全部阶段，仅项目环境决定退出码。显式指定 project、ldn、align、speech、render、media、pmx 后，所选阶段缺失或未检查也失败。仅本机排查时加 --private 核对解释器与工作树路径。pmx 读取[演员清单](pmx.md)并检查相对贴图与 Pillow，不启动 Blender。media 检查同目录 ffprobe 和播放器编码器。端口可连不代表语音已合成，编码器在清单中也不保证驱动可用。
