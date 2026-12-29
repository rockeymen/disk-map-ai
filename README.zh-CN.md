# Disk Map AI

[English](README.md) · **简体中文**

用交互式磁盘地图找出大文件，右键询问正在使用的 AI 助手，判断哪些内容值得清理。

**macOS · Windows · Codex · Claude Code · WorkBuddy · MIT**

网页优先使用浏览器语言，命令行提示跟随系统语言。中文环境使用简体中文，其他语言默认使用英文。AI 评估与追问跟随发起请求时的网页语言。

## 把这句话发给 Agent

```text
请安装并运行 https://github.com/rockeymen/disk-map-ai ，使用当前 Agent 的 CLI，扫描系统盘并打开本地地图。不要删除文件。
```

也可以把「扫描系统盘」换成「只扫描下载目录」。首次扫描可能需要几分钟。地图在本机浏览器中打开，默认运行 60 分钟。

### 给执行安装的 Agent

用户请求安装并运行时，先确认当前宿主。将此仓库克隆到新的临时目录，检查源码，在仓库根目录运行下表中对应的一条命令。Windows 将 `python3` 换成 `py -3` 或 `python`。指定扫描范围时追加 `--root "绝对路径"`。仅安装时去掉 `--run`。不要切换其他宿主或覆盖不同版本。

| 当前宿主 | 安装并启动 |
| --- | --- |
| Codex | `python3 -B install.py --agent codex --run` |
| Claude Code | `python3 -B install.py --agent claude --run` |
| WorkBuddy | `python3 -B install.py --agent workbuddy --run` |

在可持续运行的终端会话里保留服务。等待输出以 `http://127.0.0.1:` 开头的链接，在本机浏览器中打开并交给用户。如果宿主无法打开浏览器，返回链接即可。以后从已安装的 [SKILL.md](SKILL.md) 启动。仅查看仓库或询问功能时无需运行脚本。

## 磁盘空间地图

![磁盘空间地图与 AI 清理评估示例](docs/map.png)

- 色块越大，占用空间越多。点击逐层放大，按 Esc 返回。右键可在访达或资源管理器中定位、复制路径或发起 AI 评估。
- 清理建议按占用排序，红色蒙版标出值得检查的区域。标注大小不等于能释放的容量。
- 「刷新」核对已移除项目和可用空间。新增文件或大小变化需要「重新扫描」。确认后可随时停止，保留上次完整结果。

## 变化分析

顶部左侧可切换磁盘地图、变化分析和可用时的 Codex 专清。地图的层数和清理建议开关位于路径栏右侧。选择过往扫描，按增减筛选、搜索路径或点击目录逐级查看。首次扫描建立基准，重新扫描成功后更新，普通刷新不生成记录。

本机联动版按扫描根路径保留最近 6 次摘要，包含路径、占用、类型和时间。超过 1 万项时只保留至少 2 MB 的项目及部分读取错误。未记录的项目可能不存在、过小或不可读，变化量为估算。目录包含子项，请勿累加。历史目录位于 macOS 的 `~/Library/Application Support/DiskMapAI/history` 或 Windows 的 `%LOCALAPPDATA%\DiskMapAI\history`。关闭服务后可删除该目录清空历史。离线 HTML 仅包含单次地图。

## Codex 专清工具

![按项目和对话查看 Codex 聊天数据占用](docs/codex.png)

按项目查看本地聊天记录占用，支持单条或按项目清理。仅在 Codex 启动且扫描系统盘或 Codex 主目录时提供。需要兼容的 Codex 本地索引和删除接口。删除前需核对清单并输入确认文字。**聊天删除不可撤销，项目源码和工作目录会保留。**

两张图均使用虚构的演示数据，AI 答复仅为示例。

## 运行条件与隐私

- 使用 Python 3.9+ 标准库和支持 DecompressionStream 的现代浏览器。Windows 使用原生 Python，每次扫描一个盘符。macOS 按 APFS 数据卷统计。Windows 已做模拟路径测试，尚未在 Windows 真机验证。
- 地图只读取文件系统元数据。快照、离线 HTML 和本机地址包含隐私信息，请勿公开分享。权限不足、共享块和扫描期间的变化可能导致统计差异。
- 普通扫描不调用模型。点击 AI 评估会通过当前宿主 CLI 发送分类和大小摘要。追问会发送输入文字及最近对话上下文，可能消耗账号额度。请勿输入密钥或敏感信息。
- 需要本机已登录的对应 CLI 才能使用 AI。缺少 CLI 时仍可浏览地图。不同客户端可能要求授权安装、启动进程或访问目录。
- 无需安装到其他 Agent。手动安装可先执行 `git clone https://github.com/rockeymen/disk-map-ai.git`，进入 `disk-map-ai` 后运行上表命令。

[下载源码 ZIP](https://github.com/rockeymen/disk-map-ai/archive/refs/heads/main.zip) · [MIT License](LICENSE)
