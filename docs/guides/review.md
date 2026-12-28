# 匿名评审包

## 首轮验收与分工

- 三个配对种子共生成六个表演样本。每个样本导出背景字幕卡版和纯表演版，共十二个视频。
- Agent 准备材料，将匿名评审包与揭盲映射分开保存。人类记录首次评价后才能揭盲。
- 揭盲后，Agent 对照编排与成片整理报告，如实记录模型表现。工程验收检查流程能否重放、样本是否完整、评价能否追溯。

## 导出与交接

在配对样本全部完成后，准备一个仅包含其他角色背景质疑的 UTF-8 文本文件。不要包含表演设计、目标角色的回答或任何分组信息。指定支持中文的字体文件（例如 Windows 微软雅黑）；FFmpeg 使用冻结计划中记录的路径。

```powershell
python -m aidirector review --pairs path/to/pairs.json --background path/to/background.txt --font C:/Windows/Fonts/msyh.ttc --out path/to/review --private path/to/private
```

两个输出目录必须不存在、互不包含。命令核对冻结计划及六个视频和运动文件的 SHA-256，随机排列六个样本并以匿名编号导出。`review` 是可整体交付评审人的目录：Markdown 表单引用同目录视频，提供空白评分、心理活动、偏好和缺陷记录。纯表演版复制原音视频流，背景卡版在开始插入四秒静默卡片，并重新编码；原始产物保持不变。评审人复制表格另存首次记录并交还组织者，揭盲前保留原件。

`private/mapping.json` 包含条件、种子、原视频和运动文件及冻结计划路径，只能由组织者保管；不要与评审包一起发送。首次人工评价完成后，凭编号查阅该文件以恢复样本及输入。此命令不进行人工评价，也不自动揭盲。更换输入时须使用新的输出目录并重新评审，勿混用映射。

运行 `python -m unittest discover -s tests -p test_review.py`。为执行合成媒体的 CLI 集成测试，设置 `AIDIRECTOR_REVIEW_TEST_FFMPEG` 和 `AIDIRECTOR_REVIEW_TEST_FONT`；未设置时该测试跳过。此测试不代表真实模型推理或人工评审。

## 离线同步比较

先按[批量实验](experiment.md)核验实验。只选没有烧录标签和参数的正式演出视频，使用 results.json 中从零起算的样本下标。输入限相同种子、音频和时间轴，同条件还须运动摘要相同。播放器不接受手工拼接的研究页或任意视频。

```powershell
python -m aidirector player --experiment batch --samples 0 1 2 --out anonymous --private key --captions
```

选择一至三个样本。可省略字幕，另用 --context 指向经人工核对的匿名语境纯文本。FFmpeg 需支持 libvpx 和 libopus，并有同目录 ffprobe。共享一条音轨，各画面按随机排列同步编码，每版 960×540。公开目录只有 index.html 与 comparison.webm。用支持 WebM 的浏览器离线打开网页，按正常速度独立填写，再切换半速或逐帧核对。异常记录使用从 0 起算的源帧。导出 JSON 后再关闭页面。

交付前制作人复查私有目录 mapping.json 中的质量提示、未验证项和顺序，核对画面、字幕、语境不含分组或私有信息。工具无法自动识别画面内嵌的条件文字。只交付公开目录。收回首次记录前不揭盲。
