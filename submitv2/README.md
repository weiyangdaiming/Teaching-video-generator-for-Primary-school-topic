# AI 小学三年级数学教学视频生成器 (MVP)

自动将数学知识点转化为教案 → PPT → 音频 → 字幕 → 教学视频的端到端系统。

## 功能列表

- ✅ 教案自动生成（JSON + Markdown）
- ✅ PPT 页面脚本生成
- ✅ PPTX 文件生成（可直接打开）
- ✅ 逐页讲解词生成
- ✅ TTS 语音合成（支持 vocu.ai / OpenAI）
- ✅ SRT 字幕生成
- ✅ PNG 视频帧渲染
- ✅ MP4 教学视频合成
- ✅ 数学算式正确性校验
- ✅ 断点续跑 / 分步执行
- ✅ REST API + CLI 双入口
- ✅ 所有中间产物保存

## 技术选型

| 组件 | 技术 |
|------|------|
| 语言 | Python 3.11+ |
| API | FastAPI |
| 数据校验 | Pydantic v2 |
| 数据库 | SQLite + SQLModel |
| PPT | python-pptx |
| 图片 | Pillow |
| 视频 | ffmpeg (subprocess) |
| LLM | OpenAI SDK |
| TTS | OpenAI TTS |
| CLI | Click |
| 测试 | pytest |

## 项目结构

```
├── app/
│   ├── api/routes.py        # FastAPI 路由
│   ├── core/config.py       # 配置管理
│   ├── db/                  # 数据库模型与引擎
│   ├── models/schemas.py    # Pydantic 数据模型
│   ├── providers/           # LLM/TTS Provider (DeepSeek / OpenAI / vocu.ai)
│   ├── renderers/           # PPTX 和 PNG 渲染
│   ├── services/            # Pipeline、字幕、视频合成
│   ├── utils/               # 提示词、数学校验
│   ├── cli.py               # CLI 命令
│   └── main.py              # FastAPI 入口
├── examples/                # 示例输入
├── tests/                   # 测试
├── .env.example             # 环境变量模板
└── pyproject.toml           # 项目配置
```

## 环境准备

### 1. 安装 Python 3.11+

### 2. 安装 ffmpeg
```bash
# macOS
brew install ffmpeg

# Ubuntu
sudo apt install ffmpeg

# Windows: https://ffmpeg.org/download.html
```

### 3. 创建虚拟环境并安装依赖
```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

### 4. 配置环境变量
```bash
cp .env.example .env
# 编辑 .env 文件，按需配置
```

## 快速开始

### 使用 CLI（推荐）

```bash
# 一键生成（需要在 .env 中配置真实 API Key）
python -m app.cli generate --topic "时分秒"

# 创建演示任务
python -m app.cli create-demo-job

# 执行任务
python -m app.cli run-job --job-id <JOB_ID>

# 从指定步骤重跑
python -m app.cli rerun --job-id <JOB_ID> --from-step generate_slides

# 列出所有任务
python -m app.cli list-jobs
```

### 使用 API

```bash
# 启动服务
uvicorn app.main:app --reload --port 8000

# 访问 API 文档
open http://localhost:8000/docs
```

API 示例：
```bash
# 创建任务
curl -X POST http://localhost:8000/api/jobs \
  -H "Content-Type: application/json" \
  -d @examples/demo_request.json

# 执行任务
curl -X POST http://localhost:8000/api/jobs/<JOB_ID>/run

# 查看状态
curl http://localhost:8000/api/jobs/<JOB_ID>
```

### 打包 Windows 桌面软件

在 Windows PowerShell 中运行：
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\windows\build_windows.ps1
```

打包结果位于 `dist\MathVideoGenerator\MathVideoGenerator.exe`。软件会在 exe 同级目录读取 `.env`，并把数据库和生成结果写入 `data\` 与 `outputs\`。

## 运行测试

```bash
# 运行所有测试
pytest -v

# 运行特定测试
pytest tests/test_schemas.py -v
pytest tests/test_math_validator.py -v
pytest tests/test_e2e.py -v
```

## 切换 Provider

在 `.env` 中设置：
```
# 使用 DeepSeek + vocu.ai
LLM_PROVIDER=deepseek
TTS_PROVIDER=vocu
DEEPSEEK_API_KEY=sk-your-key-here
VOCU_API_KEY=sk-your-key-here

# 或使用 OpenAI（需要 API Key）
LLM_PROVIDER=openai
TTS_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here
```

## 查看输出文件

所有输出在 `outputs/<job_id>/` 目录下：
- `lesson_plan.json` / `lesson_plan.md` — 教案
- `slides.json` — PPT 页面脚本
- `deck.pptx` — PPT 文件
- `narration.json` — 讲解词
- `audio/` — 逐页音频
- `frames/` — 逐页 PNG
- `subtitles.srt` — 字幕
- `final_video.mp4` — 最终视频
- `manifest.json` — 产物清单

## 已知限制

1. 中文字体需要系统安装，如无字体会使用默认字体（可能乱码）
2. 视频合成依赖 ffmpeg
3. OpenAI TTS 音频时长为估算值
4. 字幕时间基于句子长度近似切分

## 后续扩展方向

- 接入更多 LLM（Claude、Gemini、通义千问）
- 接入国产 TTS（讯飞、百度、阿里）
- PPT 模板美化
- 数学公式渲染（LaTeX）
- 视频转场动画
- Web 前端界面
- 批量生成
- 多学科支持
