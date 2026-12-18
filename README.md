# Article to X Tutorial Video Skill

把一篇 X 长帖、文章或推文串，做成 1080p 16:9 的中文教程视频，同时导出无声画面 `Video.mp4` 和配音 `Voice.wav`。

全程用本机工具：本地配音、`faster-whisper` 对齐字幕、Remotion 渲染画面、FFmpeg 合成和分轨。不用付费的配音或视频生成接口。

这是一个 Agent Skill。把它放进 Claude Code、Cursor、Codex 或其他能运行终端命令的 AI 助手的技能目录，助手就会按步骤带你走完整个流程。

## 解决什么问题

- 写好的长帖只能被读，改成教程视频后可以在 X 上直接播放。
- 手动做视频要写口播稿、配音、对字幕、做动效、导出分轨，步骤多，容易返工。
- 这个 skill 把流程固定成 5 个阶段，并在关键位置停下来等你确认，避免整片渲完才发现方向或风格不对。
- 字幕按真实语速对齐，不按字数平均分配。

## 流程和三个确认关口

| 阶段 | 助手做什么 | 你要做什么 |
|---|---|---|
| 1. 选角度 | 读原文，拆出 3 到 5 个不重复的教程角度，推荐一个 | **关口 1：选一个角度** |
| 2. 写口播稿 | 按所选角度写可以照读的中文口播稿，按去 AI 味规则修改 | **关口 2：定稿** |
| 3. 配音和对时间 | 本地 TTS 生成配音（或用你自己的录音），`faster-whisper` 出逐词时间码，对照稿子校对，写分镜 | 选音色、配色，提供截图（可选） |
| 4. 15 秒样片 | 只用前 15 秒真实配音渲染 `demo/Demo-15s.mp4`，然后停下 | **关口 3：看样片，确认节奏和风格** |
| 5. 全片和分轨 | 样片通过后渲染完整 1080p，导出 `out/Final.mp4`、`out/Video.mp4`、`out/Voice.wav`，自检后交付 | 看成片，决定是否发布 |

**15 秒样片关口**是默认开启的。助手只渲染前 15 秒（`--frames=0-449`，30 fps），不会先渲完整片再截取。样片不满意就只改样片，重渲到你满意为止。你回复「按这个风格做完整版」后才开始做全片。如果你明确说「直接做全片」，可以跳过这一步。

视频交付后仍然是草稿。是否发布由你决定，skill 不会替你发帖或上传。

## 环境要求

| 工具 | 用途 | 说明 |
|---|---|---|
| Node.js 18 或更新版本 | 运行 Remotion | Remotion 在第一次渲染时会下载一个无界面浏览器 |
| Remotion 4 | 渲染动效、卡片、字幕 | 在项目的 `rv/` 目录里 `npm install remotion @remotion/cli react react-dom` |
| Python 3.10 或更新版本 | 运行字幕脚本 | |
| `faster-whisper` | 从配音生成逐词时间码 | `pip install faster-whisper`，第一次运行会下载所选的 Whisper 模型 |
| `ffmpeg` 和 `ffprobe` | 转码、合成、分轨、检查 | 系统包管理器安装，例如 `brew install ffmpeg` 或 `winget install ffmpeg` |
| 本地配音 | 生成口播音频 | 任选一种：Qwen3-TTS、CosyVoice、VoiceStudio、Edge-TTS、Piper，或者你自己录音 |
| 中文字体 | 中文字幕和卡片文字 | 例如 Noto Sans CJK SC |

硬件上，CPU 就能跑 `faster-whisper` 的 `small` 模型；有 NVIDIA 显卡会更快。Remotion 有自己的授权条款，商用前请看 [Remotion 官网的许可证说明](https://www.remotion.dev/license)。

## 安装

先把仓库下载到本机：

```bash
git clone https://github.com/jay8123-ctrl/article-to-x-video-skill.git
cd article-to-x-video-skill
```

### Claude Code

macOS 或 Linux，装到个人技能目录，所有项目都能用：

```bash
mkdir -p ~/.claude/skills
cp -R skills/article-to-x-tutorial-video ~/.claude/skills/
```

Windows（PowerShell）：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse skills\article-to-x-tutorial-video "$env:USERPROFILE\.claude\skills\"
```

只给某一个项目用的话，复制到该项目的 `.claude/skills/`。

### Cursor

复制到项目的 `.cursor/skills/`：

```bash
mkdir -p /path/to/your-project/.cursor/skills
cp -R skills/article-to-x-tutorial-video /path/to/your-project/.cursor/skills/
```

### Codex 和其他终端助手

Codex 可以把技能目录放在 `~/.codex/skills/`：

```bash
mkdir -p ~/.codex/skills
cp -R skills/article-to-x-tutorial-video ~/.codex/skills/
```

其他能读文件、能运行命令的助手，直接让它读取克隆下来的 `skills/article-to-x-tutorial-video/SKILL.md`，并告诉它仓库所在位置，它就能找到 `templates/` 和 `scripts/`。

安装后，`SKILL.md` 里用相对路径提到 `templates/` 和 `scripts/`。如果助手找不到这些文件，把仓库路径告诉它即可。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `README.md` | 本说明 |
| `skills/article-to-x-tutorial-video/SKILL.md` | 助手读取的技能说明，包含 5 个阶段和 3 个确认关口 |
| `templates/script-template.md` | 口播稿模板（钩子、3 个核心步骤、总结和行动）和中文口语检查清单 |
| `templates/storyboard-example.json` | 分镜示例：`faster-whisper` 时间码如何对应 Remotion 场景卡片、标注和字幕 |
| `scripts/align_subtitles.py` | 用 `faster-whisper` 把配音转成 `timestamps.json` 和 `subtitles.srt` |
| `scripts/export_tracks.sh` | 用 FFmpeg 导出 `Final.mp4`、无声 `Video.mp4` 和 `Voice.wav` |
| `LICENSE` | MIT 许可证 |

## 快速开始

1. 在助手里说：「用 article-to-x-tutorial-video，把这篇长帖做成教程视频」，并贴上原文或链接。
2. 助手给出 3 到 5 个角度。回复编号。
3. 助手写口播稿。要改就说改哪里，满意就回复「定稿，AI 配音」或「定稿，我自己录」。
4. 助手生成配音并对齐字幕，然后给你 15 秒样片 `demo/Demo-15s.mp4`。
5. 样片可以就回复「按这个风格做完整版」。助手渲染全片并导出三个文件。

手动运行两个脚本的例子：

```bash
# 配音转字幕时间码
python3 scripts/align_subtitles.py article-video/2026-01-01-example/voice/take.wav --out-dir article-video/2026-01-01-example/voice --language zh --model small

# 把 Remotion 渲出的无声画面和配音合成，并导出分轨
bash scripts/export_tracks.sh article-video/2026-01-01-example/rv/render-silent.mp4 article-video/2026-01-01-example/voice/take.wav article-video/2026-01-01-example/out
```

`export_tracks.sh` 输出：

| 文件 | 内容 |
|---|---|
| `out/Final.mp4` | 带字幕、带配音的成片 |
| `out/Video.mp4` | 无声画面，方便后期自己配音或加音乐 |
| `out/Voice.wav` | 48 kHz 配音音轨 |

## 交付前检查

- `Final.mp4` 时长和配音一致。
- `Final.mp4` 有视频流和音频流，`Video.mp4` 没有音频流。
- 整片解码没有报错：`ffmpeg -v error -i out/Final.mp4 -f null -`
- 抽看 5 帧和最后一帧，没有错字、残留文字或文字溢出。

## 致谢

流程思路来自 [bmz404/Cash-Article-2-Video](https://github.com/bmz404/Cash-Article-2-Video)：先拆选题让用户选、写口播稿、对齐字幕、先看 15 秒或 20 秒 Demo、交付成片和独立分轨。本仓库保留了这些步骤和确认关口，把渲染换成 Remotion，把配音换成本地 TTS，不依赖原仓库的渲染器和配乐工具。感谢原作者的设计。

## 许可证

[MIT](LICENSE)
