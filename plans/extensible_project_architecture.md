# 爆款短剧剪辑广告Agent - 高扩展性项目架构设计文档

## 1. 架构设计核心思想

本项目的**核心竞争力**在于**“剧情分析与脚本生成”**（即**AI剪辑大脑**）。其他环节（音视频处理、语音识别等）多属于工程化基础设施，技术壁垒较低。

因此，在架构设计上，必须遵循**“高内聚、低耦合、接口化、插件化”**的原则，重点为“剧情分析”模块预留极强的扩展能力，以便未来可以快速引入微调模型、更复杂的Prompt策略、甚至多模态模型（如直接分析视频画面）。

---

## 2. 系统模块划分 (Modular Breakdown)

整个系统可以划分为以下 **5大核心模块 (Modules)**，各模块间通过定义好的数据结构（如 Pydantic Models）或事件总线进行通信。

### 2.1 基础设施层 (Infrastructure & Utils)
- **`app/utils/ffmpeg_wrapper.py`**: 封装 FFmpeg 底层指令。
- **`app/utils/storage.py`**: 文件存储抽象（本地、AWS S3、阿里云 OSS）。

### 2.2 媒体预处理模块 (Media Processing Module)
- **职能**: 负责音视频轨道的拆分与基础处理。
- **子组件**:
  - `AudioExtractor`: 从视频中无损或压缩提取音频。
  - `VideoSplitter`/`VideoMerger`: 视频切割与合并的基础执行单元。

### 2.3 语音与文本服务模块 (Speech & Text Module)
- **职能**: 负责将非结构化音频转化为结构化文本，支持无缝切换不同供应商。
- **子组件**:
  - `ASREngine`: 抽象接口。
  - `WhisperProvider`, `AliyunProvider`: 具体的实现类。
  - `SubtitleFormatter`: 将识别结果转换为带有精确时间戳（SRT/VTT）的格式化对象。

### 2.4 核心算法模块：AI剪辑大脑 (Core AI Brain) —— ⭐核心竞争力
- **职能**: 接收带时间戳的文本、视觉特征，进行深度分析，最终输出“剪辑指令脚本”。
- **如何保证扩展性**:
  - **策略模式 (Strategy Pattern)**: 针对不同类型的短剧（战神、霸总、甜宠），加载不同的分析策略。
  - **流水线架构 (Pipeline)**: 将复杂的剧情分析拆分为多个微小节点的流水线：`清洗 -> 语义分段 -> 情感高低点计算 -> 提炼爆款三要素 -> 组装剪辑脚本`。
  - **提示词工程中心 (Prompt Hub)**: 独立管理和版本化 Prompt，不要硬编码在业务逻辑中。
  - **多模态预留**: 接口设计时，输入不仅包含 `Text/Subtitle`，还要预留 `VideoFrames` 参数，为日后引入多模态大模型（如 Gemini 1.5 Pro / GPT-4o 视频流分析）做准备。

### 2.5 渲染引擎模块 (Rendering Engine Module)
- **职能**: 解释“AI剪辑大脑”输出的标准化 JSON 脚本，将其物理转化为最终视频。
- **子组件**:
  - `ScriptParser`: 解析 JSON 剪辑指令。
  - `TransitionApplier`: 处理转场、特效、字幕叠加。
  - `TimelineBuilder`: 构建剪辑时间线并调用底层的 FFmpeg 或 MoviePy 执行渲染。

---

## 3. 核心算法层 (剧情分析) 的高扩展性设计

为了保证未来能够不断迭代“爆款公式”，我们需要抽象出 `IAnalyzer` 接口和 `Strategy`。

### 3.1 抽象类与接口设计示例 (Python)

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from pydantic import BaseModel

# 1. 定义标准化的输入和输出结构
class SubtitleSegment(BaseModel):
    start_time: float
    end_time: float
    text: str

class VideoContext(BaseModel):
    video_id: str
    subtitles: List[SubtitleSegment]
    video_frames: Optional[List[str]] = None # 预留给未来多模态：关键帧图片路径

class ClipInstruction(BaseModel):
    start_time: float
    end_time: float
    reason: str        # 为什么选这段？(例如：情绪爆发点)
    transition: str    # 转场方式

# 2. 剧情分析器基类
class BasePlotAnalyzer(ABC):
    @abstractmethod
    def analyze(self, context: VideoContext) -> List[ClipInstruction]:
        pass

# 3. 具体的策略实现 (方便未来无限扩展)
class DominantPresidentAnalyzer(BasePlotAnalyzer):
    """霸总类短剧的分析策略：寻找'打脸'和'反转'的关键词"""
    def analyze(self, context: VideoContext) -> List[ClipInstruction]:
        # 实现具体的 LLM Prompt 调用或本地微调模型推理
        pass

class SuspenseAnalyzer(BasePlotAnalyzer):
    """悬疑类短剧的分析策略：寻找'伏笔'和'惊悚音乐点'"""
    def analyze(self, context: VideoContext) -> List[ClipInstruction]:
        pass

# 4. 分析器工厂 (通过配置动态加载)
class AnalyzerFactory:
    @staticmethod
    def get_analyzer(genre: str) -> BasePlotAnalyzer:
        if genre == "霸总":
            return DominantPresidentAnalyzer()
        # ...
```

### 3.2 大模型 (LLM) 抽象层
剧情分析高度依赖 LLM，必须通过类似于 `LiteLLM` 的代理层，避免绑定单一模型（如只用 OpenAI）。
设计 `LLMGateway`：
- **故障转移 (Fallback)**: GPT-4o 失败时，无缝切换到 Claude 3.5 或 Qwen。
- **中间件 (Middleware)**: 统一处理输入 Prompt 的组装、输出 JSON 的格式修复与校验（Retry机制）。

## 4. 目录结构规范建议 (Directory Structure)

```text
NarratoAI_Ad_Agent/
├── app/
│   ├── core/                  # 全局配置、异常定义、DI容器
│   ├── models/                # Pydantic 数据模型 (输入/输出/通信协议)
│   ├── modules/               # 业务模块划分
│   │   ├── media_processor/   # 音视频基础处理 (提音/切割/合并)
│   │   ├── speech_to_text/    # 语音识别 (支持多Provider)
│   │   ├── ai_brain/          # ⭐ 核心算法：剧情分析与脚本生成
│   │   │   ├── analyzers/     # 不同流派的分析策略 (霸总/战神/甜宠)
│   │   │   ├── prompts/       # 提示词模板中心 (jinja2或yaml)
│   │   │   └── llm_gateway/   # 大模型统一调用网关
│   │   └── rendering/         # 视频渲染与导出
│   ├── api/                   # FastAPI 路由层
│   └── utils/                 # 通用工具类
├── tests/                     # 单元与集成测试 (核心算法必须有大量对比测试)
└── webui/                     # Gradio/Streamlit 交互界面
```

## 5. 核心算法未来演进路径 (Evolution Path)

1. **v1.0 (纯文本启发)**: 仅依赖 ASR 输出的带有时间戳的 SRT，通过精心设计的 Prompt 喂给 LLM，让 LLM 根据文本语义找出高潮、钩子，生成剪辑脚本。
2. **v2.0 (多模态感知)**: 除了文本，额外抽取视频的**关键帧(Keyframes)**，利用 Vision-LLM（如 GPT-4V / Qwen-VL）分析画面内容（如人物表情是愤怒还是哭泣，是否有肢体冲突），结合文本做**双重打分**，进一步提高剪辑片段的准确度。
3. **v3.0 (数据驱动微调)**: 积累了大量“爆款短剧广告”的人工剪辑数据后，不再依赖通用 LLM 的零样本能力。利用这些数据微调专属的 **Reward Model (奖励模型)** 或专有的小参数 LLM，实现真正的技术护城河。