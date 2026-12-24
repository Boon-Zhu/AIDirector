# 在 Windows 上隔离推理、语音与渲染环境

本机已有 Blender 和 GPT-SoVITS，两者各自携带运行环境，共用解释器会让三套依赖互相制约。CLI 与 LDN 使用项目独立的 Python 3.12 环境，通过本机 HTTP 调用 GPT-SoVITS，通过文件和后台进程驱动 Blender。本机安装路径集中配置，三个阶段可顺序执行以降低显存峰值。
