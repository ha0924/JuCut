![img.png](img.png)
![img_1.png](img_1.png)
![img_2.png](img_2.png)
# 视频处理工作流技术选型文档

## 1. 项目概述

本项目是一个**视频智能剪辑平台**，核心流程包括：用户上传视频 → 音频提取 → ASR（语音识别）转写 → LLM 分析并生成剪辑脚本 → 脚本格式化 → 视频渲染。整个流程采用**多阶段任务队列**，后端需实时推送任务进度至前端。本技术选型文档基于 Python 生态，兼顾开发效率、系统稳定性与未来可扩展性。

---

## 2. 技术栈总览

| 层级               | 技术选型                   | 版本建议         |
|--------------------|----------------------------|------------------|
| **语言**           | Python                     | 3.10+            |
| **Web 框架**       | FastAPI                    | 0.100+           |
| **任务队列**       | Celery                     | 5.3+             |
| **消息 Broker**    | Redis (同时作为缓存/PubSub)| 7.0+             |
| **数据库**         | PostgreSQL                 | 15+              |
| **缓存与事件**     | Redis (复用)               | 7.0+             |
| **实时推送**       | SSE (Server-Sent Events)   | -                |
| **视频处理库**     | FFmpeg + MoviePy           | FFmpeg 5+ / MoviePy 1.0+ |
| **ASR 集成**       | 火山引擎 ASR (volcengine SDK) | 最新            |
| **LLM 集成**       | OpenAI SDK (或其他)        | 1.0+             |
| **部署**           | Docker + Docker Compose    | Docker 24+       |
| **监控**           | Flower (Celery监控) + Prometheus (可选) | Flower 1.2+ |
| **日志**           | structlog + Sentry         | -                |

---

## 3. 核心组件详细说明

### 3.1 Web 框架：FastAPI

- **理由**：
  - 原生异步支持，可轻松实现 SSE 流式响应。
  - 自动生成 OpenAPI 文档，便于前后端协作。
  - 性能高（基于 Starlette + Pydantic），开发体验好。
- **关键用途**：
  - 提供 REST API（任务提交、快照查询、健康检查）。
  - 提供 SSE 推送接口 `/api/task/stream/{task_id}`。
  - 支持依赖注入、中间件（日志、认证等）。

### 3.2 任务队列：Celery

- **理由**：
  - 成熟的分布式任务队列，支持重试、超时、任务路由、结果存储。
  - 与 Python 生态无缝集成，可直接调用现有视频处理代码。
  - 提供监控工具 Flower，方便运维。
- **设计**：
  - 为每个工作流阶段创建独立队列：`audio_queue`、`asr_queue`、`llm_queue`、`format_queue`、`render_queue`。
  - 每个阶段封装为一个 Celery 任务，任务完成后通过 `.delay()` 触发下一阶段。
  - 任务结果不依赖 Celery Result Backend（避免存储臃肿），改用数据库 + Redis 缓存存储状态。

### 3.3 消息 Broker 与缓存：Redis

- **角色**：
  - **Celery Broker**：存储待执行任务。
  - **状态缓存**：缓存任务最新快照（Hash 结构），供前端快照 API 查询。
  - **事件总线**：通过 Pub/Sub 机制，Worker 更新状态时发布事件到 `task:events:{task_id}`，SSE 连接订阅该频道。
- **持久化**：开启 AOF 持久化（`appendonly yes`），避免 Redis 重启导致任务丢失（虽然任务状态已在数据库保存，但丢失 Broker 中的任务会影响队列）。
- **并发**：单机 Redis 足以支撑中小规模并发；若业务增长，可迁移至 Redis Cluster。

### 3.4 数据库：PostgreSQL

- **理由**：
  - 关系型数据库保证数据一致性，支持事务。
  - 原生支持枚举类型（`job_status`）和 JSONB（存储字幕、脚本等半结构化数据）。
  - 生态完善，备份、监控工具丰富。
- **表结构**（核心字段）：

```sql
CREATE TABLE tasks (
    id BIGSERIAL PRIMARY KEY,
    task_id UUID UNIQUE NOT NULL,
    status job_status NOT NULL DEFAULT 'CREATED',
    current_stage job_status,          -- 当前执行的阶段
    input_video_url TEXT,
    audio_path TEXT,
    subtitle_json JSONB,
    script_json JSONB,
    output_video_url TEXT,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

- **索引**：为 `task_id`、`status` 创建索引，提升查询效率。

### 3.5 实时推送：SSE

- **理由**：
  - 单向推送，实现简单，基于 HTTP，无需 WebSocket 的复杂协议。
  - 浏览器原生支持 `EventSource`，自动重连。
  - 与 Redis Pub/Sub 结合，实现事件驱动的实时更新。
- **实现要点**：
  - 每个 SSE 连接订阅 Redis 中对应任务的专属频道。
  - 通过心跳保持连接（每 30 秒发送一次 `:` 注释行）。
  - 前端采用“快照 + SSE”模式：初始化时获取任务当前状态，然后建立 SSE 接收后续更新。

### 3.6 视频处理库

- **FFmpeg**：音频提取、格式转换（通过 `subprocess` 或 `ffmpeg-python` 封装）。
- **MoviePy**：视频剪辑、拼接、渲染，可读取标准 JSON 脚本并生成最终视频。

### 3.7 AI 集成

- **ASR**：火山引擎 `volcengine/asr-turbo`（通过 SDK 调用），返回 JSON 格式字幕，后处理为标准 SRT JSON。
- **LLM**：可使用 OpenAI API 或本地部署模型（如 LLaMA），用于分析字幕并生成剪辑脚本 JSON。

---

## 4. 系统架构图

### 4.1 整体架构

```mermaid
graph TB
    subgraph 前端
        FE[React/Vue]
    end

    subgraph 后端API
        API[FastAPI]
    end

    subgraph 消息与缓存
        Redis[(Redis)]
    end

    subgraph 数据库
        PG[(PostgreSQL)]
    end

    subgraph 任务处理
        Celery[Celery Workers]
        subgraph 队列
            Q_Audio[audio_queue]
            Q_ASR[asr_queue]
            Q_LLM[llm_queue]
            Q_Format[format_queue]
            Q_Render[render_queue]
        end
    end

    FE -->|1.上传视频| API
    FE -->|2.获取快照| API
    FE -->|3.SSE连接| API
    API -->|创建任务| PG
    API -->|发布任务| Redis
    Redis -->|分发任务| Celery
    Celery -->|更新状态| PG
    Celery -->|更新缓存/发布事件| Redis
    Redis -->|事件推送| API
    API -->|SSE| FE
```

### 4.2 数据流

1. **任务提交**：前端上传视频 → API 生成 `task_id` → 写入数据库（状态 `CREATED`）→ 将任务放入 `audio_queue`（通过 Celery）。
2. **Worker 处理**：各 Worker 依次消费队列 → 处理完成后更新数据库、Redis 快照，并发布事件到 Redis Pub/Sub。
3. **状态推送**：Redis 将事件推送给 API 的 SSE 连接管理器 → API 通过 SSE 将增量更新推送到前端。
4. **页面初始化**：前端调用快照 API → API 优先从 Redis 读取快照（未命中则查库）→ 返回当前状态，初始化 UI → 若非终态则建立 SSE 连接。

---

## 5. 开发与部署建议

### 5.1 开发环境

- **本地开发**：使用 Docker Compose 编排 PostgreSQL、Redis、Celery Worker、FastAPI。
- **环境变量管理**：使用 `pydantic-settings` 加载配置，支持 `.env` 文件。

### 5.2 部署方式

- **容器化**：所有组件打包为 Docker 镜像。
- **编排**：生产环境使用 Docker Compose 或迁移至 Kubernetes（k8s）实现高可用与自动扩缩。
- **网络**：内部服务通过 Docker 网络互联；对外暴露 FastAPI 端口（如 8000）。

### 5.3 监控与运维

- **Celery 监控**：部署 Flower（`celery flower`），查看队列长度、任务成功率、Worker 状态。
- **应用监控**：使用 Prometheus + Grafana 采集 FastAPI 指标（通过 `starlette-prometheus`）。
- **日志**：使用 `structlog` 输出 JSON 格式日志，集中收集至 ELK 或 Loki。
- **异常追踪**：集成 Sentry，捕获未处理的异常。

### 5.4 高可用与扩展性

- **数据库**：PostgreSQL 主从复制 + 自动故障转移（如 Patroni）。
- **Redis**：主从 + 哨兵，或使用 Redis Cluster。
- **Celery**：Worker 可横向扩展，通过增加容器实例提高处理能力。
- **API**：无状态设计，可多实例部署，前置负载均衡（Nginx）。

---

## 6. 开发工作流

1. **定义任务模型**：创建 PostgreSQL 表及枚举。
2. **实现 Celery 任务**：将各阶段逻辑封装为任务，并使用链式调用（`chain`）或显式 `.delay` 串联。
3. **实现 API**：使用 FastAPI 提供上传、快照、SSE 接口。
4. **实现缓存与事件**：Worker 中更新状态时同步更新 Redis 快照并发布事件。
5. **前端集成**：按“快照 + SSE”模式编写前端代码。
6. **测试**：编写单元测试（`pytest`）和集成测试（`TestClient`）。
7. **部署**：编写 Dockerfile 和 docker-compose.yml，准备生产环境配置。

---

## 7. 备选方案说明

- **如果未来需要更高的任务可靠性**：可将 Celery Broker 从 Redis 切换为 RabbitMQ（支持持久化、确认机制）。
- **如果 SSE 连接数极高（>10k）**：可考虑使用 WebSocket 替代（连接开销更小），但会增加复杂度；也可以将 SSE 迁移至专用推送服务（如 Centrifugo）。
- **如果视频处理量巨大**：可引入对象存储（如 MinIO / S3）存放中间文件（音频、字幕、渲染结果），避免本地磁盘瓶颈。

---

## 8. 总结

本选型围绕 **Python + FastAPI + Celery + Redis + PostgreSQL** 构建，充分利用各组件优势：

- **FastAPI** 提供高效异步 API 与 SSE 支持。
- **Celery** 简化多阶段任务编排与分布式执行。
- **Redis** 作为消息队列、缓存和事件总线，实现实时推送。
- **PostgreSQL** 作为最终状态存储，保证数据一致性。

整体架构清晰、开发成本低、易于维护，可支撑视频处理业务从 MVP 到规模化扩展。

## 9.代码架构 
video_processor/
├── .env.example                 # 环境变量模板
├── .gitignore
├── docker-compose.yml           # 开发/测试环境编排（postgres, redis, api, worker）
├── Dockerfile                   # API 镜像
├── Dockerfile.worker            # Celery Worker 镜像
├── requirements.txt
├── README.md

├── alembic/                     # 数据库迁移
│   ├── versions/
│   └── alembic.ini

├── app/                         # 主应用代码
│   ├── __init__.py
│   ├── main.py                  # FastAPI 应用入口
│   ├── config.py                # 配置管理（pydantic-settings）
│   │
│   ├── api/                     # API 路由层
│   │   ├── __init__.py
│   │   ├── deps.py              # 公共依赖（如数据库会话）
│   │   ├── v1/                  # 版本化 API
│   │   │   ├── __init__.py
│   │   │   ├── tasks.py         # 任务相关路由（提交、快照、SSE）
│   │   │   └── health.py        # 健康检查
│   │   │   └── ...
│   │   └── ...
│   │
│   ├── core/                    # 核心业务逻辑
│   │   ├── __init__.py
│   │   ├── task_state.py        # 任务状态更新（数据库+Redis+事件）
│   │   ├── exceptions.py        # 自定义异常
│   │   └── ...
│   │
│   ├── models/                  # 数据库模型（SQLAlchemy）
│   │   ├── __init__.py
│   │   ├── base.py              # Base 类
│   │   ├── task.py              # Task 模型 + 枚举
│   │   └── ...
│   │
│   ├── schemas/                 # Pydantic 模型（请求/响应）
│   │   ├── __init__.py
│   │   ├── task.py              # Task 相关 schemas
│   │   └── ...
│   │
│   ├── services/                # 业务服务层（被 API 和 Worker 调用）
│   │   ├── __init__.py
│   │   ├── redis_client.py      # Redis 操作封装（快照+Pub/Sub）
│   │   ├── task_service.py      # 任务记录创建、查询
│   │   └── media_service.py     # 文件存储（本地/OSS）
│   │
│   ├── workers/                 # Celery 任务定义
│   │   ├── __init__.py
│   │   ├── celery_app.py        # Celery 实例与配置
│   │   ├── audio.py             # 音频提取任务
│   │   ├── asr.py               # ASR 转写任务
│   │   ├── llm.py               # LLM 脚本生成任务
│   │   ├── format.py            # 脚本格式化任务
│   │   └── render.py            # 视频渲染任务
│   │
│   ├── utils/                   # 工具函数（不依赖框架）
│   │   ├── __init__.py
│   │   ├── ffmpeg.py            # FFmpeg 调用封装
│   │   ├── asr_client.py        # 火山引擎/Whisper SDK 封装
│   │   ├── llm_client.py        # OpenAI 等 LLM 客户端封装
│   │   └── moviepy_utils.py     # MoviePy 渲染封装
│   │
│   └── db/                      # 数据库会话管理
│       ├── __init__.py
│       ├── session.py           # SessionLocal 创建
│       └── base.py              # 导入所有模型供 Alembic 使用
│
├── worker_entrypoint.py         # Celery Worker 启动脚本（可选）
├── scripts/                     # 运维脚本
│   ├── start_dev.sh
│   └── ...
└── tests/                       # 测试
    ├── conftest.py
    ├── test_api/
    ├── test_workers/
    └── ...