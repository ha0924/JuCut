# 核心链路详细设计：从音频转写到视频剪辑 (ASR -> SRT -> LLM -> MoviePy)

本文档旨在梳理和细化短剧剪辑助手（JuCut）的端到端核心工作流，确保整个系统在音频提取、转写清洗、剧情分析及最终视频渲染过程中，保持严格的数据格式约束与高鲁棒性。

---

## 🚀 核心主流程概览

系统的工作流严格遵循以下五个核心阶段，前一阶段的标准化输出即为下一阶段的强制输入：

1. **音频提取**  
   使用 FFmpeg 从用户上传的源视频中提取标准格式音频（无损、单声道、16kHz），作为 ASR 识别的基底。

2. **音频生成与 ASR 格式清洗**  
   将音频上传并通过 360 智脑音频接口 (`volcengine/asr-turbo`) 识别，获取带有句级/词级时间戳的原始 JSON。经过内部容错与数据清洗后，将其转换为内部统一的标准化 ASR 时间线格式（并最终映射为标准 SRT 文本）。

3. **LLM 剧情分析与脚本生成**  
   将格式化后的标准 SRT 字幕文本发送给大语言模型（LLM），结合指定的剪辑提示词（Prompt），由 LLM 进行语义理解与情绪提取，生成描述视频切片的结构化剪辑脚本。

4. **剪辑脚本格式化处理**  
   校验并强制将 LLM 返回的数据格式化为我们剪辑库（MoviePy）所要求的严格 JSON 结构，并确保其中的时间码符合秒级（Float）切分规范。

5. **基于源视频的自动剪辑**  
   基于格式化好的剪辑脚本，底层的 MoviePy 渲染器加载原始视频，利用 `subclip` 与拼接能力自动化合成最终的二创视频文件。

---

## 🔍 各阶段核心细节分析

### 1. 音频提取阶段：基于 FFmpeg 的预处理
在所有流处理开始前，需要将源视频文件转化为纯音频流，这是确保 ASR 服务识别成功率与稳定性的核心前置步骤。

*   **执行方式**：通过本地 `ffmpeg-python` 调用二进制，**不依赖任何 API Key**。
*   **输入**：源视频文件（MP4 / MOV 等）。
*   **强制输出格式**：
    *   **格式**：`WAV` (避免有损压缩导致声学特征丢失)。
    *   **采样率**：`16000 Hz` (16kHz)，匹配大部分 ASR 模型的最佳识别频率。
    *   **声道**：`单声道 (mono)`，减少体积提升上传速度。
*   **代码位置**：[`backend/services/media/ffmpeg_service.py`](backend/services/media/ffmpeg_service.py)

### 2. 音频生成与 ASR 格式清洗
该阶段负责将第三方不稳定的返回数据，转化为系统内部可信的标准时序数据。

*   **接口调用**：通过预留内部接口将音频上传，获取 URL 后，传入 360 `volcengine/asr-turbo` 模型接口。
*   **原始数据结构**：接口会返回包含 `utterances` 数组的 JSON，内含 `start_time`、`end_time`（单位 ms）和 `text`。
*   **容错与清洗规则 (重要防线)**：
    1.  **空文本剔除**：如果文本为空或纯标点，直接丢弃。
    2.  **负值修正**：若 `start_time < 0` 则强制为 `0`。
    3.  **时长反转修正**：若 `end_time <= start_time`，优先使用内部词级 `words` 数组最后一个字的结束时间；若无词级数据，强制设定 `end_time = start_time + 300` (按最小 300ms 保底)。
*   **标准格式化 (转 SRT)**：
    清洗后的数据映射为系统的 `SubtitleSegment` 结构，再转化为**标准 SRT 文本**：
    *   序号从 1 递增，时间格式严格为 `HH:MM:SS,mmm`，使用 ` --> ` 连接。
*   **代码位置**：[`backend/services/asr/qihoo_asr_service.py`](backend/services/asr/qihoo_asr_service.py) 以及 [`backend/services/subtitle/subtitle_service.py`](backend/services/subtitle/subtitle_service.py)

### 3. LLM 剧情分析与脚本生成
利用清洗出的标准 SRT 文本与 LLM 交互，理解视频内容。

*   **输入**：上一步生成的纯净 SRT 文本。
*   **提示词 (System Prompt) 策略**：
    通过 Prompt 赋予 LLM "专业短剧剪辑师" 角色，要求其根据剧情张力和高潮，在给定时间轴中圈选出适合广告切片或二创的片段。
*   *待明确细节*：LLM 生成过程目前是否需要包含多轮交互（如先分析情感，再规划时间轴）？目前默认设计为单轮输出，若场景复杂可能需调整 Prompt 链路。

### 4. 剪辑脚本格式化处理
这一步是确保 LLM 的输出能无缝对接剪辑引擎的关键防线。

*   **输出提取与校验**：
    利用正则（剥离 markdown 代码块）结合 JSON Parser 提取返回内容。如有必要可结合 Pydantic 进⾏强制校验。
*   **MoviePy 目标格式要求**：
    必须包含以浮点数**秒 (Float)**表示的 `start_time` 和 `end_time`（例如 `3.61` 对应 `00:00:03,610`），而不是原先的毫秒。
    ```json
    {
      "timeline": [
        { "clip_index": 0, "start_time": 0.53, "end_time": 3.61, "reason": "高潮起手" }
      ]
    }
    ```
*   **代码位置**：[`backend/ai/video_analyzer.py`](backend/ai/video_analyzer.py) 以及后续脚本生成组件。

### 5. 视频剪辑执行阶段 (MoviePy)
这是全链路最后一步，基于编排好的 JSON 脚本自动合成。

*   **底层引擎**：`moviepy`
*   **执行逻辑**：
    1.  加载用户原始视频作为基底 `VideoFileClip`。
    2.  循环遍历格式化好的 `timeline` 数组，通过 `subclip(t_start, t_end)` 抽取精确片段。
    3.  利用 `concatenate_videoclips` 按顺序合并提取出的片段。
    4.  输出渲染为 `.mp4` 文件（使用 `libx264` 和 `aac` 编码）。
*   **异常防护**：在进行 `subclip` 前，需要对 `end_time` 进行边界保护 (`min(end_time, source_video.duration)`)，防止 LLM 生成的时间超出了原视频总长度导致 MoviePy 崩溃。
*   **代码位置**：[`backend/services/renderer/moviepy_renderer.py`](backend/services/renderer/moviepy_renderer.py)
