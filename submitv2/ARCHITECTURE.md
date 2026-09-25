# AI 数学教学视频生成器 — 架构说明书与参考文档

> 版本：v0.1.0 | 最后更新：2026-04-26

---

## 目录

1. [项目概览](#1-项目概览)
2. [系统架构](#2-系统架构)
3. [目录结构](#3-目录结构)
4. [环境配置](#4-环境配置)
5. [数据模型](#5-数据模型)
6. [Provider 架构（LLM + TTS）](#6-provider-架构llm--tts)
7. [Pipeline 流水线](#7-pipeline-流水线)
8. [LaTeX 编译链](#8-latex-编译链)
9. [视频合成](#9-视频合成)
10. [CLI 命令参考](#10-cli-命令参考)
11. [REST API 参考](#11-rest-api-参考)
12. [数据库设计](#12-数据库设计)
13. [工具模块](#13-工具模块)
14. [测试体系](#14-测试体系)
15. [已知限制与风险](#15-已知限制与风险)
16. [故障排查指南](#16-故障排查指南)

---

## 1. 项目概览

### 1.1 定位

本项目是一个**端到端的 AI 教学视频自动生成系统**，面向小学三年级数学课程。用户只需输入一个课题关键词（如"时分秒"、"分数的初步认识"），系统即可自动完成：

- 知识点搜索与整理
- 教案设计
- LaTeX Beamer 幻灯片生成与编译
- PDF 转图片帧
- 逐页讲解词（旁白）生成
- TTS 语音合成
- 视频合成（PPT 画面 + 语音旁白）

最终输出一个可直接用于教学演示的 MP4 视频。

### 1.2 技术栈

| 层级 | 技术选型 |
|------|----------|
| 语言 | Python 3.11+ |
| LLM | DeepSeek API（deepseek-v4-flash），兼容 OpenAI SDK |
| TTS | vocu.ai REST API |
| PPT 生成 | LaTeX Beamer + xelatex 编译 |
| PDF 渲染 | PyMuPDF (fitz) |
| 视频合成 | ffmpeg (libx264 + aac) |
| Web 框架 | FastAPI + Uvicorn |
| CLI 框架 | Click |
| 数据库 | SQLite + SQLModel |
| 配置管理 | pydantic-settings + python-dotenv |
| 异步 HTTP | httpx（vocu.ai TTS）|

### 1.3 设计原则

- **断点续跑**：Pipeline 每一步完成后持久化状态到数据库，支持从任意步骤重新执行
- **Provider 可插拔**：LLM 和 TTS 均通过抽象基类 + 工厂模式实现，可自由切换 DeepSeek / OpenAI / Mock
- **Mock 模式**：无 API Key 时自动降级为 Mock Provider，方便离线开发和测试
- **防御性编程**：编译后验证 PDF 页数、帧数检查、TTS 重试与文本分片、空输入防护

---

## 2. 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户入口                              │
│          CLI (click)  │  REST API (FastAPI)                 │
└──────────┬────────────┴──────────────┬──────────────────────┘
           │                           │
           ▼                           ▼
┌──────────────────────────────────────────────────────────────┐
│                    Pipeline 编排器                             │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐   │
│  │ 知识搜索 │→│ 教案设计 │→│ LaTeX    │→│ 编译 PDF      │   │
│  └──────────┘ └──────────┘ └──────────┘ └───────────────┘   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐   │
│  │ PDF→帧  │→│ 讲稿生成 │→│ 语音合成 │→│ 视频合成      │   │
│  └──────────┘ └──────────┘ └──────────┘ └───────────────┘   │
└──────┬───────────────┬──────────────────────┬────────────────┘
       │               │                      │
       ▼               ▼                      ▼
┌─────────────┐ ┌─────────────┐      ┌──────────────┐
│  LLM        │ │  TTS        │      │  外部工具     │
│  Provider   │ │  Provider   │      │  xelatex      │
│  ┌────────┐ │ │  ┌────────┐│      │  ffmpeg       │
│  │DeepSeek│ │ │  │vocu.ai ││      │  ffprobe      │
│  │OpenAI  │ │ │  │OpenAI  ││      └──────────────┘
│  │Mock    │ │ │  │Mock    ││
│  └────────┘ │ │  └────────┘│
└─────────────┘ └─────────────┘
       │               │
       ▼               ▼
┌─────────────┐ ┌─────────────┐
│ DeepSeek    │ │ vocu.ai     │
│ API         │ │ TTS API     │
└─────────────┘ └─────────────┘
```

### 数据流

```
用户输入课题
    │
    ▼
[1] LLM 知识搜索 → knowledge.json
    │
    ▼
[2] LLM 教案生成 → lesson_plan.json
    │
    ▼
[3] LLM LaTeX 生成 → slides.tex
    │
    ▼
[4] xelatex 编译 → slides.pdf
    │
    ▼
[5] PyMuPDF 渲染 → frames/slide_01.png ~ slide_NN.png
    │
    ▼
[6] 解析 .tex → SlideDeck → LLM 讲稿生成 → narration.json
    │
    ▼
[7] vocu.ai TTS 逐页合成 → audio/page_01.mp3 ~ page_NN.mp3 + subtitles.srt
    │
    ▼
[8] ffmpeg 逐帧+音轨 → 片段 MP4 → 拼接 → final_video.mp4
```

---

## 3. 目录结构

```
ai课件/
├── .env                          # 环境变量（含 API Key，不入版本库）
├── .env.example                  # 环境变量模板
├── pyproject.toml                # 项目元数据、依赖、构建配置
│
├── app/
│   ├── __init__.py               # 包标记
│   ├── __main__.py               # python -m app 入口
│   ├── main.py                   # FastAPI 应用实例
│   ├── cli.py                    # Click CLI 命令定义
│   │
│   ├── core/
│   │   └── config.py             # 全局配置（pydantic-settings）
│   │
│   ├── db/
│   │   ├── engine.py             # SQLModel 引擎 & 会话管理
│   │   └── models.py             # ORM 表模型（JobRecord）
│   │
│   ├── models/
│   │   └── schemas.py            # Pydantic v2 数据模型
│   │
│   ├── providers/
│   │   ├── base.py               # LLM / TTS 抽象基类
│   │   ├── factory.py            # Provider 工厂（按配置创建实例）
│   │   ├── mock_provider.py      # Mock 实现（测试/演示用）
│   │   ├── openai_provider.py    # OpenAI 实现
│   │   ├── deepseek_provider.py  # DeepSeek 实现
│   │   └── vocu_provider.py      # vocu.ai TTS 实现
│   │
│   ├── services/
│   │   ├── pipeline.py           # 8 步 Pipeline 编排器
│   │   ├── latex_compiler.py     # LaTeX 编译 + PDF→PNG 渲染
│   │   ├── video_composer.py     # ffmpeg 视频合成
│   │   └── subtitle_service.py   # SRT 字幕生成
│   │
│   ├── renderers/
│   │   ├── frame_renderer.py     # Pillow PNG 渲染（备用）
│   │   └── pptx_renderer.py      # python-pptx 渲染（备用）
│   │
│   ├── api/
│   │   └── routes.py             # FastAPI REST 路由
│   │
│   └── utils/
│       ├── prompts.py            # LLM Prompt 构建器
│       ├── latex_parser.py       # LaTeX Beamer 源码解析器
│       └── math_validator.py     # 数学表达式验证器
│
├── tests/
│   ├── conftest.py               # 共享 fixtures
│   ├── test_schemas.py           # 数据模型测试（8 个）
│   ├── test_math_validator.py    # 数学验证测试（14 个）
│   ├── test_renderers.py         # 渲染器测试（4 个）
│   ├── test_media.py             # 媒体服务测试（3 个）
│   ├── test_providers.py         # Provider 测试（5 个）
│   └── test_e2e.py               # 端到端集成测试（3 个）
│
├── data/
│   └── mathvideo.db              # SQLite 数据库文件
│
├── outputs/                      # 任务输出目录
│   └── <job_id>/                 # 每个任务一个子目录
│       ├── knowledge.json        # 知识点搜索结果
│       ├── lesson_plan.json      # 教案 JSON
│       ├── slides.tex            # LaTeX 源码
│       ├── slides.pdf            # 编译后的 PDF
│       ├── slides.json           # 解析后的 PPT 结构化内容
│       ├── narration.json        # 逐页讲稿
│       ├── frames/               # PNG 帧图片
│       ├── audio/                # MP3 音频文件
│       ├── subtitles.srt         # SRT 字幕
│       ├── audio_artifacts.json  # 音频元数据（时长等）
│       └── final_video.mp4       # 最终视频
│
├── examples/
│   └── demo_request.json         # API 请求示例
│
└── templates/
    └── prompts/
        └── .gitkeep
```

---

## 4. 环境配置

### 4.1 环境变量

所有配置通过 `.env` 文件或环境变量提供，由 `app/core/config.py` 中的 `Settings` 类管理。

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `APP_ENV` | `development` | 运行环境 |
| `OUTPUT_DIR` | `./outputs` | 输出目录 |
| `DATABASE_URL` | `sqlite:///./data/mathvideo.db` | 数据库连接 |
| `DEEPSEEK_API_KEY` | (空) | DeepSeek API 密钥 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API 地址 |
| `DEEPSEEK_MODEL` | `deepseek-v4-flash` | DeepSeek 模型名 |
| `OPENAI_API_KEY` | (空) | OpenAI API 密钥（保留兼容） |
| `OPENAI_TEXT_MODEL` | `gpt-4o` | OpenAI 聊天模型 |
| `OPENAI_TTS_MODEL` | `tts-1` | OpenAI TTS 模型 |
| `OPENAI_TTS_VOICE` | `alloy` | OpenAI TTS 音色 |
| `VOCU_API_KEY` | (空) | vocu.ai API 密钥 |
| `VOCU_BASE_URL` | `https://v1.vocu.ai` | vocu.ai API 地址 |
| `VOCU_VOICE_ID` | (空) | vocu.ai 音色 ID（留空自动获取） |
| `VOCU_SPEECH_RATE` | `0.9` | 语速（0.5-2.0） |
| `VOCU_PRESET` | `stable` | 合成预设（creative/balance/stable） |
| `LLM_PROVIDER` | `deepseek` | LLM 提供者（deepseek/openai/mock） |
| `TTS_PROVIDER` | `vocu` | TTS 提供者（vocu/openai/mock） |
| `DEFAULT_FONT_PATH` | (空) | 中文字体路径（留空自动检测） |
| `FFMPEG_BINARY` | `ffmpeg` | ffmpeg 二进制路径 |
| `VIDEO_WIDTH` | `1280` | 视频宽度（像素） |
| `VIDEO_HEIGHT` | `720` | 视频高度（像素） |
| `LATEX_COMPILER` | `xelatex` | LaTeX 编译器 |
| `DEFAULT_PPT_PAGES` | `12` | 默认 PPT 页数 |
| `DEFAULT_LANGUAGE` | `zh-CN` | 默认语言 |

### 4.2 外部依赖

| 工具 | 用途 | 安装方式 |
|------|------|----------|
| **xelatex** | LaTeX 编译（TeX Live 2024） | macOS: `brew install --cask mactex` |
| **ffmpeg** | 视频合成、音频拼接 | macOS: `brew install ffmpeg` |
| **ffprobe** | 音频时长探测 | 随 ffmpeg 安装 |

### 4.3 快速开始

```bash
# 1. 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 2. 安装依赖
pip install -e ".[dev]"

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY 和 VOCU_API_KEY

# 4. 运行测试
pytest tests/ -v

# 5. 生成视频
python -m app.cli generate --topic "时分秒" --num-slides 10
```

---

## 5. 数据模型

所有数据模型定义在 `app/models/schemas.py`，使用 Pydantic v2。

### 5.1 请求模型

#### `GenerationRequest` — 用户输入

```python
class GenerationRequest(BaseModel):
    grade: str = "小学三年级"              # 年级
    subject: str = "数学"                  # 学科
    topic: str                             # 课题（必填）
    knowledge_points: list[str] = []       # 知识点（留空自动搜索）
    num_slides: int = 12                   # PPT 页数 (6-20)
    style: str = "活泼、易懂、适合视频讲解"
    voice_style: str = "温柔、自然、普通话"
    generate_exercises: bool = True         # 是否生成练习题
    generate_homework: bool = True          # 是否生成作业
    language: str = "zh-CN"                # 语言
```

### 5.2 知识搜索模型

#### `KnowledgePoint`

```python
class KnowledgePoint(BaseModel):
    name: str                # 知识点名称
    description: str         # 知识点描述
    examples: list[str] = [] # 示例
    difficulty: str = "基础"  # 难度：基础/中等/提高
```

#### `KnowledgeSearchResult`

```python
class KnowledgeSearchResult(BaseModel):
    topic: str
    grade: str
    subject: str
    knowledge_points: list[KnowledgePoint]
    related_topics: list[str] = []
    teaching_suggestions: list[str] = []
```

### 5.3 教案模型

#### `TeachingPhase` — 教学阶段

```python
class TeachingPhase(BaseModel):
    phase_name: str               # 阶段名称
    duration_minutes: int = 0     # 时长
    content: str                  # 内容
    activities: list[str] = []    # 活动列表
```

#### `LessonPlan` — 教案

```python
class LessonPlan(BaseModel):
    topic: str
    grade: str
    subject: str
    teaching_objectives: list[str]      # 教学目标
    key_points: list[str]               # 教学重点
    difficult_points: list[str]         # 教学难点
    teaching_aids: list[str] = []       # 教学准备
    teaching_phases: list[TeachingPhase] # 教学过程
    exercises: list[str] = []           # 练习题
    homework: list[str] = []            # 作业
    summary: str = ""                   # 总结
```

### 5.4 PPT 内容模型

#### `SlideType` (Enum)

```
COVER | INTRO | KNOWLEDGE | EXAMPLE | EXERCISE | SUMMARY | HOMEWORK
```

#### `SlideSpec` — 单页 PPT 内容

```python
class SlideSpec(BaseModel):
    slide_number: int
    slide_type: SlideType = KNOWLEDGE
    title: str                           # 页面标题
    learning_goal: str = ""              # 学习目标
    body_bullets: list[str] = []         # 正文要点
    example: str = ""                    # 例题
    teacher_note: str = ""               # 教师备注
    narration_text: str = ""             # 旁白文本
    visual_hint: str = ""                # 视觉提示
    estimated_duration_sec: int = 30     # 预估时长 (10-90)
```

#### `SlideDeck` — PPT 全部页面

```python
class SlideDeck(BaseModel):
    topic: str
    slides: list[SlideSpec]
```

### 5.5 旁白模型

#### `PageNarration` — 单页旁白

```python
class PageNarration(BaseModel):
    slide_number: int
    narration_text: str              # 讲解词
    estimated_duration_sec: int = 30 # 预估时长
    pause_after_sec: float = 1.0     # 页后停顿（秒）
```

#### `NarrationScript` — 完整旁本

```python
class NarrationScript(BaseModel):
    topic: str
    pages: list[PageNarration]
```

### 5.6 产物追踪模型

#### `ArtifactManifest` — 任务所有输出文件清单

```python
class ArtifactManifest(BaseModel):
    job_id: str
    output_dir: str
    knowledge_json: str = ""
    lesson_plan_json: str = ""
    lesson_plan_md: str = ""
    slides_json: str = ""
    latex_path: str = ""
    pdf_path: str = ""
    narration_json: str = ""
    pptx_path: str = ""
    subtitle_path: str = ""
    audio_files: list[str] = []
    frame_files: list[str] = []
    video_path: str = ""
```

#### `AudioArtifact` — 单页音频信息

```python
class AudioArtifact(BaseModel):
    slide_number: int
    file_path: str
    duration_sec: float = 0.0
```

### 5.7 流程控制枚举

#### `JobStep` — Pipeline 步骤

```
SEARCH_KNOWLEDGE → PLAN_LESSON → GENERATE_LATEX → COMPILE_PDF
→ PDF_TO_FRAMES → GENERATE_NARRATION → SYNTHESIZE_AUDIO → COMPOSE_VIDEO
```

#### `JobStatus` — 任务状态

```
PENDING | RUNNING | COMPLETED | FAILED
```

---

## 6. Provider 架构（LLM + TTS）

### 6.1 抽象基类

定义在 `app/providers/base.py`：

```python
class LLMProvider(ABC):
    async search_knowledge(request: GenerationRequest) -> KnowledgeSearchResult
    async generate_lesson_plan(request: GenerationRequest) -> LessonPlan
    async generate_latex(lesson_plan: LessonPlan, request: GenerationRequest) -> str
    async generate_narration(slide_deck: SlideDeck, request: GenerationRequest) -> NarrationScript

class TTSProvider(ABC):
    async synthesize(text: str, output_path: str, voice: str = "") -> AudioArtifact
```

### 6.2 工厂模式

`app/providers/factory.py` 根据 `LLM_PROVIDER` 和 `TTS_PROVIDER` 环境变量创建对应实例：

```
LLM_PROVIDER=deepseek  → DeepSeekLLMProvider
LLM_PROVIDER=openai    → OpenAILLMProvider
LLM_PROVIDER=mock/其他 → MockLLMProvider（无 API Key 时自动降级）

TTS_PROVIDER=vocu      → VocuTTSProvider
TTS_PROVIDER=openai    → OpenAITTSProvider
TTS_PROVIDER=mock/其他 → MockTTSProvider（无 API Key 时自动降级）
```

### 6.3 DeepSeek LLM Provider

**文件**：`app/providers/deepseek_provider.py`

- 使用 OpenAI SDK 连接 DeepSeek API（`base_url=https://api.deepseek.com`）
- 所有调用为异步（`AsyncOpenAI`）
- 内置重试逻辑（默认 2 次）
- `generate_latex()` 验证输出包含 `\documentclass` 关键字
- JSON 输出模式：`response_format={"type": "json_object"}`

### 6.4 vocu.ai TTS Provider

**文件**：`app/providers/vocu_provider.py`

| 参数 | 值 |
|------|----|
| API 端点 | `POST /api/tts/simple-generate` |
| 音频格式 | MP3 |
| 最大单次文本 | 150 字符 |
| 重试次数 | 3 次，间隔递增 (3s/6s/9s) |
| 超时 | 120 秒 |

**文本分片机制**：

当讲稿超过 150 字符时，按中文标点（。！？；，、）分片，每片不超过 150 字符。分别合成后再用 ffmpeg concat 拼接。

**语音参数**：

| 参数 | 说明 |
|------|------|
| `preset` | `stable`（稳定）/ `balance` / `creative` |
| `speechRate` | 0.5 - 2.0，当前 0.9 |
| `break_clone` | `True` |
| `language` | `zh` |

### 6.5 Mock Provider

**文件**：`app/providers/mock_provider.py`

- **MockLLMProvider**：返回固定的教案模板和最小 Beamer 文档
- **MockTTSProvider**：生成静音 WAV 文件，时长 = `max(3.0, len(text) * 0.15)` 秒
- 不需要任何 API Key

---

## 7. Pipeline 流水线

### 7.1 编排器

**文件**：`app/services/pipeline.py`

`Pipeline` 类是整个系统的核心编排器，管理 8 个顺序步骤的执行。

### 7.2 步骤详情

| # | 步骤名 | 方法 | 输入 | 输出文件 | 说明 |
|---|--------|------|------|----------|------|
| 1 | `SEARCH_KNOWLEDGE` | `_step_search` | `GenerationRequest` | `knowledge.json`, `knowledge.md` | LLM 知识点搜索 |
| 2 | `PLAN_LESSON` | `_step_plan` | `GenerationRequest` | `lesson_plan.json`, `lesson_plan.md` | LLM 教案生成，数学验证 |
| 3 | `GENERATE_LATEX` | `_step_latex` | `LessonPlan` | `slides.tex` | LLM 生成 Beamer 代码 |
| 4 | `COMPILE_PDF` | `_step_compile` | `slides.tex` | `slides.pdf` | xelatex 编译（带重试） |
| 5 | `PDF_TO_FRAMES` | `_step_frames` | `slides.pdf` | `frames/slide_*.png` | PyMuPDF PDF→PNG |
| 6 | `GENERATE_NARRATION` | `_step_narration` | `slides.tex` | `narration.json`, `slides.json` | 解析 LaTeX→SlideDeck→LLM 讲稿 |
| 7 | `SYNTHESIZE_AUDIO` | `_step_audio` | `narration.json` | `audio/page_*.mp3`, `subtitles.srt` | TTS 逐页合成 + SRT |
| 8 | `COMPOSE_VIDEO` | `_step_video` | frames + audio | `final_video.mp4` | ffmpeg 视频合成 |

### 7.3 断点续跑

Pipeline 的每个步骤完成后：

1. 将 `ArtifactManifest` 序列化为 JSON 写入数据库 `JobRecord.artifacts_json`
2. 更新 `JobRecord.current_step` 和 `status`
3. 下次可使用 `rerun --from-step <step>` 从任意步骤重新执行

```bash
# 示例：只重跑音频和视频步骤
python -m app.cli rerun --job-id a5221f94b038 --from-step synthesize_audio
```

### 7.4 错误处理

- 任何步骤抛出异常 → 任务状态设为 `failed`，错误信息写入 `error_message`
- LaTeX 编译：最多重试 2 次（检测 log 错误和 PDF 页数）
- TTS 合成：单段最多重试 3 次，超时间隔递增
- Pipeline 本身不捕获异常（直接向上抛出），由 CLI/API 层处理

### 7.5 讲稿生成的关键流程

```
slides.tex ──parse_latex_to_deck()──→ SlideDeck
                                          │
                              ┌───────────┘
                              ▼
              build_narration_prompt(deck, req)
                              │
                              ▼
                    LLM.generate_narration()
                              │
                              ▼
                       NarrationScript
```

`parse_latex_to_deck()` 从 `.tex` 源码提取真实的 PPT 内容（标题、要点、数学公式），确保 LLM 生成的讲稿直接引用 PPT 上的实际内容，而非凭空编写。

---

## 8. LaTeX 编译链

### 8.1 编译流程

**文件**：`app/services/latex_compiler.py`

```
slides.tex ──xelatex──→ slides.pdf ──PyMuPDF──→ frames/slide_*.png
```

### 8.2 编译参数

```bash
xelatex -interaction=nonstopmode -file-line-error -output-directory <out> <tex>
```

- `-interaction=nonstopmode`：不暂停等待用户输入
- `-file-line-error`：错误信息包含文件名和行号
- 超时：120 秒

### 8.3 编译后验证

编译完成后执行以下检查：

1. **PDF 存在性**：文件是否存在
2. **日志错误扫描**：检测以下错误模式
   - `LaTeX Error:` — LaTeX 语法错误
   - `! Emergency stop` — 紧急停止
   - `Package graphics Error:` — 图片引用错误
   - `xdvipdfmx:fatal` — xdvipdfmx 后端致命错误
   - `not found on input` — 文件未找到
   - `Unable to load picture` — 图片加载失败
   - `Division by 0` — 除零错误（通常因图片缺失引起）
3. **PDF 页数验证**：用 PyMuPDF 检查实际页数
   - 0 页 → 视为编译失败，重试
   - 非 0 页 → 记录日志继续
4. **帧渲染验证**：`pdf_to_frames()` 遇到 0 页直接抛异常

### 8.4 LaTeX 生成约束

Prompt 中对 LLM 生成的 LaTeX 代码有以下硬性约束：

| # | 约束 | 原因 |
|---|------|------|
| 1 | 使用 `\documentclass[aspectratio=169]{beamer}` | 16:9 宽屏 |
| 2 | 必须包含 `\usepackage{ctex}` | 中文支持 |
| 3 | 不要使用 `\pause` 命令 | 避免 1 frame 产生多页 PDF |
| 4 | 不要使用 `columns`/`\column` 环境 | 避免嵌套环境编译错误 |
| 5 | 不要使用 `\includegraphics` 或引用外部图片 | 编译环境无外部图片文件 |
| 6 | 每个 block 必须有对应的 end | 避免未闭合环境 |
| 7 | 列表嵌套不超过两层 | 避免 Beamer 渲染异常 |

### 8.5 LaTeX 解析器

**文件**：`app/utils/latex_parser.py`

`parse_latex_to_deck(tex_path, topic)` 从 `.tex` 源码中提取结构化内容：

1. 用正则匹配 `\begin{frame}...\end{frame}` 提取每个 frame
2. 从 `\frametitle{...}` 或注释 `% 第N页` 提取标题
3. 从 `\begin{itemize}...\item` 提取要点列表
4. 从 `\begin{block/alertblock/exampleblock}` 提取块内容
5. 从 `$...$` 和 `\[...\]` 提取数学公式
6. 清理 LaTeX 命令（`\alert{}`, `\textbf{}` 等）保留纯文本
7. 将数学符号转换为可读文本（`\times` → `×`，`\div` → `÷` 等）

---

## 9. 视频合成

### 9.1 合成流程

**文件**：`app/services/video_composer.py`

```
frame_01.png + page_01.mp3 → seg_01.mp4 ─┐
frame_02.png + page_02.mp3 → seg_02.mp4 ─┤
...                                      ├─ concat → final_video.mp4
frame_NN.png + page_NN.mp3 → seg_NN.mp4 ─┘
```

### 9.2 单段合成参数

**有音频的帧**：

```bash
ffmpeg -y -loop 1 -i <frame.png> -i <audio.mp3> \
  -c:v libx264 -tune stillimage -c:a aac -b:a 128k \
  -vf "scale=1280:720" -pix_fmt yuv420p \
  -shortest -t <duration + 0.5> <segment.mp4>
```

**无音频的帧**（静音）：

```bash
ffmpeg -y -loop 1 -i <frame.png> \
  -f lavfi -i "anullsrc=r=44100:cl=mono" \
  -c:v libx264 -tune stillimage -c:a aac \
  -vf "scale=1280:720" -pix_fmt yuv420p \
  -t 3.5 <segment.mp4>
```

### 9.3 拼接

使用 ffmpeg concat demuxer：

```bash
ffmpeg -y -f concat -safe 0 -i concat.txt -c copy final_video.mp4
```

`concat.txt` 中使用绝对路径。

### 9.4 页间间隔

`PAGE_GAP_SEC = 0.5` 秒 — 每页音频结束后额外停留 0.5 秒再切换到下一页。

### 9.5 SRT 字幕

**文件**：`app/services/subtitle_service.py`

将每页讲解词按中文标点分句，根据音频时长均匀分配时间戳，生成标准 SRT 格式。

---

## 10. CLI 命令参考

**入口**：`python -m app.cli` 或安装后使用 `mathvideo` 命令。

### 10.1 `generate` — 一键生成

```bash
python -m app.cli generate --topic "时分秒" --num-slides 10
python -m app.cli generate --topic "分数的初步认识" --knowledge-points "认识分数,比较大小" --num-slides 8
python -m app.cli generate --topic "长方形的周长" --no-run  # 只创建不执行
```

| 选项 | 默认值 | 说明 |
|------|--------|------|
| `--topic` | `时分秒` | 课题名称 |
| `--knowledge-points` | (空) | 知识点，逗号分隔，留空自动搜索 |
| `--num-slides` | `12` | PPT 页数 |
| `--run/--no-run` | `--run` | 创建后是否立即执行 |

### 10.2 `run-job` — 执行任务

```bash
python -m app.cli run-job --job-id a5221f94b038
```

### 10.3 `rerun` — 断点续跑

```bash
python -m app.cli rerun --job-id a5221f94b038 --from-step synthesize_audio
```

`--from-step` 可选值：
`search_knowledge` | `plan_lesson` | `generate_latex` | `compile_pdf` | `pdf_to_frames` | `generate_narration` | `synthesize_audio` | `compose_video`

### 10.4 `list-jobs` — 查看任务列表

```bash
python -m app.cli list-jobs
```

输出示例：
```
  a5221f94b038  [completed]  step=compose_video  dir=outputs/a5221f94b038
  f663dc2fda32  [completed]  step=compose_video  dir=outputs/f663dc2fda32
```

### 10.5 `list-voices` — 查看可用声音

```bash
python -m app.cli list-voices
```

调用 vocu.ai API 列出所有可用的声音角色及其 ID。

### 10.6 `create-demo-job` — 创建演示任务

```bash
python -m app.cli create-demo-job
```

创建一个预设的"时分秒"演示任务，不自动执行。

---

## 11. REST API 参考

**文件**：`app/api/routes.py`

**启动**：`uvicorn app.main:app --reload`

### 11.1 端点列表

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/jobs` | 创建生成任务 |
| `GET` | `/api/jobs/{job_id}` | 查询任务状态 |
| `POST` | `/api/jobs/{job_id}/run` | 启动任务（后台执行） |
| `POST` | `/api/jobs/{job_id}/rerun` | 从指定步骤重新执行 |
| `GET` | `/api/jobs/{job_id}/artifacts` | 获取任务产物列表 |
| `GET` | `/api/health` | 健康检查 |

### 11.2 创建任务

```http
POST /api/jobs
Content-Type: application/json

{
  "topic": "时分秒",
  "grade": "小学三年级",
  "subject": "数学",
  "num_slides": 10,
  "knowledge_points": [],
  "style": "活泼、易懂、适合视频讲解",
  "voice_style": "温柔、自然、普通话",
  "generate_exercises": true,
  "generate_homework": true
}
```

**响应**：

```json
{
  "job_id": "a5221f94b038",
  "status": "pending",
  "output_dir": "outputs/a5221f94b038"
}
```

### 11.3 查询状态

```http
GET /api/jobs/a5221f94b038
```

**响应**：

```json
{
  "job_id": "a5221f94b038",
  "status": "completed",
  "current_step": "compose_video",
  "error_message": "",
  "created_at": "2026-04-26T14:00:00",
  "updated_at": "2026-04-26T14:13:00",
  "artifacts": {
    "video_path": "outputs/a5221f94b038/final_video.mp4",
    "pdf_path": "outputs/a5221f94b038/slides.pdf",
    ...
  }
}
```

### 11.4 启动/续跑

```http
POST /api/jobs/a5221f94b038/run

POST /api/jobs/a5221f94b038/rerun
Content-Type: application/json
{"from_step": "synthesize_audio"}
```

Pipeline 在 FastAPI BackgroundTask 中执行，不阻塞 HTTP 响应。

---

## 12. 数据库设计

**文件**：`app/db/models.py`

### 表 `jobs`

| 列名 | 类型 | 说明 |
|------|------|------|
| `job_id` | `str` (PK) | 12 位十六进制 ID |
| `status` | `str` | pending / running / completed / failed |
| `current_step` | `str` | 当前执行到的步骤名 |
| `created_at` | `datetime` | 创建时间（UTC） |
| `updated_at` | `datetime` | 最后更新时间（UTC） |
| `input_payload` | `str` | `GenerationRequest` 的 JSON 序列化 |
| `error_message` | `str` | 失败时的错误信息 |
| `output_dir` | `str` | 输出目录路径 |
| `artifacts_json` | `str` | `ArtifactManifest` 的 JSON 序列化 |

### 引擎管理

**文件**：`app/db/engine.py`

- 使用 SQLModel（SQLAlchemy + Pydantic 融合）
- SQLite 单文件数据库
- `get_engine()` — 获取引擎实例（进程内单例）
- `init_db()` — 建表
- `get_session()` — FastAPI 依赖注入的会话生成器

---

## 13. 工具模块

### 13.1 Prompt 构建器

**文件**：`app/utils/prompts.py`

为每个 LLM 调用场景构建 system/user prompt 对：

| 函数 | 用途 | 输出格式 |
|------|------|----------|
| `build_knowledge_search_prompt(req)` | 知识点搜索 | JSON |
| `build_lesson_plan_prompt(req)` | 教案设计 | JSON |
| `build_latex_prompt(plan, req)` | Beamer LaTeX 生成 | 纯文本代码 |
| `build_narration_prompt(deck, req)` | 逐页讲解词 | JSON |
| `build_slide_deck_prompt(plan, req)` | PPT 结构脚本 | JSON（备用） |

### 13.2 数学表达式验证器

**文件**：`app/utils/math_validator.py`

基于 AST 的安全数学表达式求值器，用于检查 LLM 生成的教案中的数学算式是否正确。

| 函数 | 说明 |
|------|------|
| `safe_eval(expr_str) -> float` | 安全求值（仅支持 `+ - * / // %`） |
| `extract_and_validate(text) -> list[MathCheckResult]` | 从文本中提取等式并验证 |
| `validate_content(text) -> tuple[bool, list]` | 批量验证，返回 (全部正确?, 结果列表) |

支持中文运算符：`×` → `*`，`÷` → `/`，`（）` → `()`，`＝` → `=`。

### 13.3 字幕服务

**文件**：`app/services/subtitle_service.py`

| 函数 | 说明 |
|------|------|
| `generate_srt(narration, audio_artifacts, output_path) -> str` | 生成 SRT 字幕文件 |

### 13.4 渲染器（备用）

以下渲染器为早期版本的遗留模块，当前 Pipeline 不使用（已被 LaTeX 编译链替代）：

- `app/renderers/frame_renderer.py` — Pillow PNG 渲染
- `app/renderers/pptx_renderer.py` — python-pptx PPTX 生成

---

## 14. 测试体系

### 14.1 运行测试

```bash
# 全部测试
pytest tests/ -v

# 仅单元测试（跳过需要 ffmpeg/xelatex 的测试）
pytest tests/ -v -k "not full_pipeline and not pipeline_resume"
```

### 14.2 测试矩阵

| 文件 | 数量 | 范围 |
|------|------|------|
| `test_schemas.py` | 8 | 数据模型验证、序列化 |
| `test_math_validator.py` | 14 | 安全求值、等式提取验证 |
| `test_renderers.py` | 4 | PPTX/PNG 渲染 |
| `test_media.py` | 3 | 字幕生成、TTS、视频合成 |
| `test_providers.py` | 5 | Mock Provider 全流程 |
| `test_e2e.py` | 3 | 端到端集成（需 ffmpeg + xelatex） |
| **合计** | **37+3** | 40 个测试用例 |

### 14.3 测试环境

`tests/conftest.py` 配置：

- 强制 `LLM_PROVIDER=mock`、`TTS_PROVIDER=mock`
- 输出目录和数据库使用临时目录
- 每个测试前清除 Settings 缓存并重新初始化数据库

### 14.4 E2E 测试

- `test_full_pipeline` — 完整 8 步 Pipeline，验证所有产物文件存在且视频 > 0 字节
- `test_pipeline_steps_before_video` — 逐步验证前 7 步
- `test_pipeline_resume` — 完整运行后从 `generate_narration` 重跑，验证续跑机制

这些测试需要系统安装 `ffmpeg` 和 `xelatex`，未安装时自动跳过。

---

## 15. 已知限制与风险

### 15.1 vocu.ai TTS 稳定性

- **现象**：`/api/tts/simple-generate` 端点在文本 > 100 字符时偶尔断连（`Server disconnected without sending a response`）
- **缓解**：文本按 ≤150 字符分片、3 次重试、指数退避
- **影响**：单页音频偶尔需要重试，整体耗时增加

### 15.2 LaTeX 生成质量

- **现象**：LLM 偶尔生成无法编译的 LaTeX 代码（引用外部图片、columns 环境等）
- **缓解**：Prompt 约束 + 编译后验证 + 重试
- **影响**：极端情况下 PDF 页数少于预期

### 15.3 并发安全

- SQLite 不支持高并发写入
- 当前设计为单任务顺序执行
- 如需并发，应迁移至 PostgreSQL 或加锁

### 15.4 视频质量

- 当前为静态 PPT 幻灯片 + 音频旁白，无动画效果
- 无过渡动画、无手写效果
- 视频分辨率为 1280×720

---

## 16. 故障排查指南

### 16.1 LaTeX 编译失败

**症状**：`PDF 为空（0 页）` 或 `slides.pdf` 体积异常小

**排查**：

```bash
# 1. 查看 LaTeX 日志
cat outputs/<job_id>/slides.log | grep -i "error\|fatal\|not found"

# 2. 手动编译测试
xelatex -interaction=nonstopmode outputs/<job_id>/slides.tex

# 3. 检查常见问题
grep -n "includegraphics\|columns\|pause" outputs/<job_id>/slides.tex
```

**常见原因**：
- `\includegraphics{xxx.png}` — 引用了不存在的图片
- `\begin{columns}` — 嵌套环境导致编译错误
- `\pause` — 导致一页变多页

**解决**：从 `generate_latex` 步骤重跑：
```bash
python -m app.cli rerun --job-id <id> --from-step generate_latex
```

### 16.2 TTS 合成失败

**症状**：`Server disconnected without sending a response`

**排查**：

```bash
# 查看 vocu.ai 声音是否可用
python -m app.cli list-voices

# 检查 API Key 是否有效
curl -H "Authorization: Bearer <key>" https://v1.vocu.ai/api/voice?showMarket=true
```

**解决**：重跑音频步骤：
```bash
python -m app.cli rerun --job-id <id> --from-step synthesize_audio
```

### 16.3 ffmpeg 错误

**症状**：`ffmpeg 拼接错误: Invalid data` 或 `No such file`

**排查**：

```bash
# 检查 ffmpeg 是否安装
which ffmpeg

# 检查帧文件是否存在
ls outputs/<job_id>/frames/

# 检查音频文件是否存在
ls outputs/<job_id>/audio/
```

**常见原因**：
- 帧目录为空（PDF 编译失败）
- 音频文件不完整（TTS 中断）

### 16.4 字体问题

**症状**：`未找到中文字体`

**解决**：在 `.env` 中设置 `DEFAULT_FONT_PATH` 指向系统中文字体：

```bash
# macOS 常见字体
DEFAULT_FONT_PATH=/System/Library/Fonts/PingFang.ttc

# Linux
DEFAULT_FONT_PATH=/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc
```

---

## 附录 A：任务输出文件说明

每个任务在 `outputs/<job_id>/` 目录下产生以下文件：

| 文件 | 格式 | 说明 |
|------|------|------|
| `knowledge.json` | JSON | 知识点搜索结果 |
| `knowledge.md` | Markdown | 知识点 Markdown 版本 |
| `lesson_plan.json` | JSON | 结构化教案 |
| `lesson_plan.md` | Markdown | 教案 Markdown 版本 |
| `slides.tex` | LaTeX | Beamer 源码 |
| `slides.pdf` | PDF | 编译后的幻灯片 |
| `slides.json` | JSON | 从 .tex 解析的 PPT 结构化内容 |
| `slides.log` | Text | xelatex 编译日志 |
| `narration.json` | JSON | 逐页讲解词 |
| `frames/` | Dir | PNG 帧图片目录 |
| `frames/slide_*.png` | PNG | 每页幻灯片的图片 |
| `audio/` | Dir | 音频文件目录 |
| `audio/page_*.mp3` | MP3 | 每页讲解音频 |
| `subtitles.srt` | SRT | 时间轴字幕 |
| `audio_artifacts.json` | JSON | 音频元数据（时长、路径） |
| `final_video.mp4` | MP4 | 最终合成视频 |
| `manifest.json` | JSON | 所有产物的路径清单 |

## 附录 B：依赖清单

| 包 | 版本 | 用途 |
|----|------|------|
| `fastapi` | ≥0.115.0 | REST API 框架 |
| `uvicorn` | ≥0.30.0 | ASGI 服务器 |
| `pydantic` | ≥2.0 | 数据验证 |
| `pydantic-settings` | ≥2.0 | .env 配置管理 |
| `sqlmodel` | ≥0.0.22 | ORM（SQLAlchemy + Pydantic） |
| `python-pptx` | ≥1.0.0 | PPTX 生成（备用） |
| `Pillow` | ≥10.0 | 图像处理（备用） |
| `openai` | ≥1.40.0 | OpenAI SDK（DeepSeek 也使用） |
| `python-dotenv` | ≥1.0 | .env 加载 |
| `click` | ≥8.0 | CLI 框架 |
| `httpx` | ≥0.27.0 | 异步 HTTP 客户端（vocu.ai） |
| `pymupdf` | ≥1.24.0 | PDF 渲染 |
| `aiofiles` | ≥24.0 | 异步文件 I/O |

## 附录 C：环境变量快速参考

```bash
# === 必须配置 ===
DEEPSEEK_API_KEY=sk-xxx          # DeepSeek API Key
VOCU_API_KEY=sk-xxx              # vocu.ai API Key

# === 推荐配置 ===
LLM_PROVIDER=deepseek            # LLM 提供者
TTS_PROVIDER=vocu                # TTS 提供者
VOCU_SPEECH_RATE=0.9             # 语速（建议 0.8-1.0）
VOCU_PRESET=stable               # 预设（建议 stable）

# === 可选配置 ===
VOCU_VOICE_ID=                   # 音色 ID（留空自动获取）
VIDEO_WIDTH=1280                 # 视频宽度
VIDEO_HEIGHT=720                 # 视频高度
DEFAULT_PPT_PAGES=12             # 默认 PPT 页数
LATEX_COMPILER=xelatex           # LaTeX 编译器
```
