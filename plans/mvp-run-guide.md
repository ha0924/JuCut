# 短剧广告剪辑 Agent —— 开发者上手与 MVP 运行指南

这份文档专为有 Java/Go 背景的开发者编写，帮助你快速理解当前 Python 项目的架构，并梳理出要让当前 MVP（最小可行性产品）跑起来所需的环境配置与执行步骤。

## 1. 架构映射 (Java/Go vs Python)

本项目采用 **DDD（领域驱动设计）思想的 6 层架构**，如果你熟悉 Java 的 Spring Boot 或是 Go 的标准分层架构，可以通过以下映射快速理解：

| 概念/职责 | Java (Spring Boot) | Go (Gin/Kratos 等) | 本项目 (Python FastAPI) |
| :--- | :--- | :--- | :--- |
| **Web 框架** | Spring Boot Web | Gin / Fiber | **FastAPI** (自带 Swagger，基于 Pydantic 做强类型校验) |
| **持久层 (ORM)** | Hibernate / MyBatis | GORM / Ent | **SQLAlchemy 2.0** + asyncpg (完全异步) |
| **数据库迁移** | Flyway / Liquibase | golang-migrate | **Alembic** |
| **路由层 (Controller)** | `@RestController` | HTTP Handlers | `api/routers/` (Layer 1 接入层) |
| **应用编排层 (Manager)** | Facade / Manager | Usecase / Manager | `orchestration/` (Layer 2，负责组装核心流程) |
| **领域层 (Service)** | `@Service` | Service | `domain/` (Layer 3，处理 Job 状态机流转等核心业务) |
| **基础设施层 (Repository)** | `JpaRepository` / Mapper | Repository | `db/repositories/` + `services/` (Layer 5/6) |
| **数据传输对象 (DTO)** | DTO Class | Structs | `schemas/` (基于 Pydantic 定义请求和响应) |

### 核心工作流引擎
该项目最核心的工作流在 `JobOrchestrator` (`backend/orchestration/job_orchestrator.py`) 中，采用异步流水线设计，状态机流转如下：
1. **AUDIO_EXTRACTING**: `FFmpeg` 从视频提取音频。
2. **ASR_PROCESSING**: 调用 `OpenAI Whisper API` 提取字幕时间线。
3. **ANALYZING**: LLM (如 GPT-4o) 进行剧情分析。
4. **SCRIPT_GENERATING**: LLM 生成剪辑脚本 (MoviePy EditScript JSON 格式)。
5. **RENDERING**: `MoviePy 2.x` 根据脚本渲染输出最终成片。

---

## 2. 完善与运行 MVP 需要做的准备工作

要让这个项目成功跑起来，你需要在本地（或服务器）准备以下环境和依赖。

### 2.1 系统级前置依赖
1. **Python 3.10+**: 后端依赖类型提示和异步特性。
2. **Node.js 18+**: 前端 Vue 3 + Vite 的运行环境。
3. **PostgreSQL 15+**: 核心关系型数据库，无需额外的 Redis 等中间件。
4. **FFmpeg**: 必须在操作系统层面安装并加入系统环境变量（用于音频提取和 MoviePy 视频处理）。
   - macOS: `brew install ffmpeg`
   - Linux: `sudo apt install ffmpeg`

### 2.2 后端配置与启动
后端代码主要集中在 `backend/` 目录下。

**步骤 1: 准备 Python 虚拟环境**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

**步骤 2: 环境变量配置**
在 `backend/` 目录下创建一个 `.env` 文件，内容参考 `backend/.env.example`，你必须填写以下关键配置：
```env
# 数据库连接 (替换为你的 PG 用户名密码及库名)
DATABASE_URL=postgresql+asyncpg://<user>:<password>@localhost:5432/drama_agent

# LLM 相关的 API Key (核心依赖)
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
OPENAI_API_KEY=sk-你的OpenAI_API_KEY  # 必须提供，用于 Whisper 和 GPT-4o
```

**步骤 3: 数据库初始化**
确保你的 PostgreSQL 已经建好了 `drama_agent` 这个库，然后执行数据库迁移：
```bash
# 在 backend 目录下执行
alembic upgrade head
```

**步骤 4: 启动后端服务**
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
访问 `http://localhost:8000/docs` 即可查看自动生成的 Swagger API 文档。

---

### 2.3 前端配置与启动
前端代码在 `frontend/` 目录下，是一个标准的 Vue 3 项目。

**步骤 1: 安装依赖**
```bash
cd frontend
npm install
```

**步骤 2: 配置环境变量**
检查 `frontend/.env` 文件，确保后端 API 地址正确（默认应当是 `VITE_API_BASE_URL=http://localhost:8000`）。

**步骤 3: 启动前端**
```bash
npm run dev
```
访问控制台输出的本地地址（通常是 `http://localhost:5173`），即可进入前端操作界面。

---

## 3. 下一步：目前还需要完善的代码或配置

虽然项目骨架和核心流程已经搭建完毕，但在你第一次运行 MVP 前，请检查并可能需要补齐以下内容：

1. **依赖检查与字体文件**：
   - 检查 `MoviePy` 中使用到的字幕字体是否存在。在 `moviepy_renderer.py` 中写死了 `assets/fonts/NotoSansSC-Bold.ttf`，你需要在 `backend/assets/fonts/` 目录下放置该中文字体文件，否则渲染视频叠字幕时会报错。
   
2. **LLM Prompt 的实现**：
   - 检查 `backend/ai/video_analyzer.py` 和 `backend/ai/script_generator.py` 中的提示词（Prompt）是否已经实现和调试到位。这决定了视频被分析的准确度以及生成的广告脚本质量，是业务的"核心大脑"。

3. **创建默认存储目录**：
   - 确保 `backend/storage/` 目录存在或者程序具备创建该目录的权限，所有的中间文件（音频、字幕、最终视频）都会存储在这里。

4. **SSE (Server-Sent Events) 的超时问题**：
   - 前端通过 SSE 监听任务进度。如果视频较长，渲染和大模型分析可能需要几分钟，需要确保你的前端请求库以及中间如有 Nginx 代理，没有设置过短的超时时间。

准备好上述步骤后，你就可以通过前端界面上传一个测试短剧视频，观察后端的控制台日志，体验整个 "视频提取 -> ASR -> LLM 脚本生成 -> 自动混剪输出" 的完整闭环了！