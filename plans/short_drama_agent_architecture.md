# 爆款短剧剪辑广告Agent - 架构与技术栈设计文档

## 1. 项目概述
本项目旨在从0到1构建一个**爆款短剧剪辑广告Agent**，通过自动化的工作流，将原始短剧视频进行音频提取、语音识别、剧情分析（语义分段、情绪分析、关键词提取），最终自动剪辑成具有爆款潜质的短剧广告视频。

## 2. 核心业务链路 (Pipeline)
整个Agent的核心执行链路分为以下五个阶段：
1. **音频提取 (Audio Extraction)**：从输入的原始短剧视频中提取高质量音频。
2. **语音识别 (ASR - Automatic Speech Recognition)**：对提取的音频进行识别，生成带有时间戳的文本。
3. **字幕与时间码生成 (Subtitle Generation)**：将语音识别结果转换为带特定格式时间码的字幕文件（如 SRT/VTT）。
4. **剧情分析与脚本生成 (Plot Analysis & Script Generation)**：
   - **语义分段**：结合上下文将剧情划分为不同的逻辑段落。
   - **情绪分析**：识别每段剧情的情绪起伏（如高潮、悬疑、反转）。
   - **关键词提取**：提取核心卖点和冲突点。
   - **脚本生成**：根据爆款广告的逻辑（如黄金前3秒、反转、钩子），生成特定格式的剪辑脚本（包含时间区间和剪辑指令）。
5. **自动剪辑 (Auto Video Editing)**：根据生成的剪辑脚本，驱动视频剪辑模块对原视频进行精准切割、拼接，并可选择性地添加字幕、转场和特效，生成最终的广告视频。

---

## 3. 技术栈推荐 (Tech Stack)

由于该项目涉及音视频处理和重度的大模型（LLM）交互，**Python** 是最适合的基础语言。

### 3.1 核心编程语言与框架
- **编程语言**: Python 3.10+ (提供良好的类型提示和异步支持)
- **API 框架**: FastAPI (高性能，支持异步，适合构建 Agent 的后台服务)
- **Web UI交互**: Gradio 或 Streamlit (快速搭建可视化交互界面，参考现有项目的 `webui.py`)

### 3.2 音视频处理模块 (视频提音、自动剪辑)
- **FFmpeg**: 底层核心音视频处理引擎。
- **ffmpeg-python**: Python 的 FFmpeg 封装，用于执行音频提取和复杂的剪辑指令。
- **MoviePy** (可选): 如果需要更可读的视频拼接和简单特效处理，可以使用 MoviePy 作为补充。

### 3.3 语音识别模块 (ASR)
- **开源/本地方案**: 
  - `faster-whisper`: OpenAI Whisper 的 CTranslate2 优化版，速度快，显存占用低。
- **商业 API 方案**:
  - 阿里通义听悟 API / 百度短语音识别 / Deepgram / OpenAI Whisper API (适合不想自己维护 GPU 算力的初期阶段)。

### 3.4 剧情分析与 Agent 模块 (LLM)
- **大语言模型 (LLM)**: 
  - **GPT-4o / Claude 3.5 Sonnet / 通义千问 Max**: 用于执行复杂的语义分段、情绪分析和脚本生成。
- **LLM 路由与封装**:
  - `LiteLLM`: 用于统一管理和切换不同的 LLM 供应商（参考现有项目的 `app/services/llm/litellm_provider.py`）。
- **Agent/工作流框架**:
  - `LangChain` 或 `LangGraph`: 用于编排剧情分析的多步 Prompt 链。
  - `Pydantic`: 用于强制约束 LLM 输出的剪辑脚本格式（JSON 结构化输出）。

### 3.5 字幕处理模块
- **pysrt** 或 **webvtt-py**: 用于解析、生成和处理时间码字幕文件。

---

## 4. 系统架构图 (Mermaid)

```mermaid
graph TD
    %% 用户输入
    User[用户 / 运营人员] -->|上传原始短剧视频| UI[WebUI / API 接口]
    
    %% 主控模块
    UI --> AgentCore[Agent Orchestrator 核心调度器]
    
    %% 阶段1与2: 预处理与识别
    subgraph 音频与文本处理
        AgentCore -->|1. 提取指令| AudioExtractor[音频提取模块 FFmpeg]
        AudioExtractor -->|提取的音频| ASR[语音识别模块 Whisper]
        ASR -->|2. 带时间戳的文本| SubtitleGen[字幕与时间码生成模块]
    end
    
    %% 阶段3: 分析与决策
    subgraph LLM 剧情分析与决策大脑
        SubtitleGen -->|3. SRT时间码文件| PlotAnalyzer[剧情分析引擎 LLM]
        PlotAnalyzer -->|语义分段 Prompt| Segmenter[语义分段]
        PlotAnalyzer -->|情绪分析 Prompt| EmotionAnalysis[情绪分析]
        PlotAnalyzer -->|关键词提取 Prompt| KeywordExtractor[关键词提取]
        
        Segmenter --> ScriptGenerator[剪辑脚本生成器]
        EmotionAnalysis --> ScriptGenerator
        KeywordExtractor --> ScriptGenerator
    end
    
    %% 阶段4: 渲染输出
    subgraph 视频渲染
        ScriptGenerator -->|4. 结构化剪辑脚本 JSON| VideoEditor[自动剪辑模块 FFmpeg/MoviePy]
        VideoEditor -->|读取| OriginalVideo[(原始短剧视频)]
        VideoEditor -->|切割、拼接、加字幕| FinalVideo[最终爆款广告视频]
    end
    
    %% 输出给用户
    FinalVideo --> UI
```

## 5. 核心数据结构设计 (示例)

在 `脚本生成` 环节，通过 Pydantic 强制 LLM 输出如下结构的 JSON，以供剪辑模块直接使用：

```json
{
  "ad_theme": "霸总复仇高能混剪",
  "total_duration_estimate": 30.5,
  "clips": [
    {
      "clip_id": 1,
      "purpose": "黄金前3秒/钩子",
      "emotion": "震惊/悬疑",
      "start_time": "00:01:15.200",
      "end_time": "00:01:18.500",
      "subtitle": "你以为你真的能赢我吗？",
      "transition_effect": "fade"
    },
    {
      "clip_id": 2,
      "purpose": "核心冲突展示",
      "emotion": "愤怒",
      "start_time": "00:05:10.000",
      "end_time": "00:05:15.000",
      "subtitle": "我要让你付出代价！",
      "transition_effect": "none"
    }
  ]
}
```

## 6. 后续实施建议
1. **第一步 (MVP 验证)**: 先用 Python 脚本串通 `FFmpeg提音 -> OpenAI Whisper API -> Prompt生成固定格式JSON -> FFmpeg按JSON切片合并` 的基础流。
2. **第二步 (效果优化)**: 重点优化 `剧情分析引擎` 的 Prompt，加入爆款短剧的逻辑模板（如“黄金3秒理论”、“情绪过山车曲线”），让提取的片段真正具备广告转化率。
3. **第三步 (工程化)**: 引入 FastAPI 和异步任务队列（如 Celery 或 BackgroundTasks），处理长视频剪辑的耗时问题，搭建可视化的进度展示 UI。