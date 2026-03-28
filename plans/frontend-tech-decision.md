# 前端技术选型决策文档

## 1. 决策结论

| 项目 | 选择 | 备注 |
|------|------|------|
| MVP 前端框架 | **Vue 3 + Vite** | 生态成熟，后期扩展性强 |
| UI 组件库 | **Element Plus** | Vue 3 最流行的组件库，表单/上传/进度条开箱即用 |
| 后端 API | **FastAPI** | Python 异步高性能，与核心算法同语言栈 |
| 前后端通信 | **RESTful + 轮询** | MVP 不做 SSE/WebSocket |
| 不做 | 登录注册、权限系统、多租户 | 仅内部使用，后期扩展时再加 |

---

## 2. 选型依据

### 2.1 团队约束
- 团队无前端开发经验，但选择 Vue 是因为：
  - 学习曲线在主流框架中最平缓
  - 中文社区资源最丰富
  - AI 辅助写 Vue 代码的成功率高
  - 后期扩展不受限（对比 Streamlit/Gradio）
- 仅内部使用，单机运行
- 不需要登录、权限、多租户

### 2.2 项目文档支持
- `mvp-first-roadmap.md`：明确 MVP 不做复杂前端，先跑通闭环
- `short_drama_agent_architecture.md`：后端已确定 FastAPI
- `system-layered-architecture-detailed.md`：接入层设计预留 WebUI Backend Adapter，不绑定具体前端

### 2.3 为什么选 Vue 而不是 Streamlit/Gradio
- 用户明确后期可能扩展为正式产品
- Vue 是正式前端栈，扩展时不需要推倒重来
- Streamlit/Gradio 在"仅 Demo"场景很好，但在增加复杂交互（如视频时间轴编辑、拖拽排序等）时会受限
- Vue + Element Plus 的文件上传、视频播放、表格展示等组件直接可用

---

## 3. MVP 前端功能范围

### 3.1 只做这些（最小闭环）

| 功能 | 说明 |
|------|------|
| 视频上传 | 支持选择本地视频文件上传 |
| 参数配置 | 可选：目标时长、广告风格（有默认值即可） |
| 提交任务 | 上传视频并创建处理任务 |
| 进度展示 | 显示当前任务所处阶段与进度 |
| 结果查看 | 视频播放 + 下载成片 |
| 任务列表 | 简单列出历史任务与状态 |

### 3.2 不做这些

- 登录注册
- 用户体系与权限
- 计费系统
- 多人协作
- 复杂仪表盘
- 视频在线编辑器

---

## 4. 任务进度方案

### 4.1 MVP 方案：前端轮询（最简，推荐）

**原理**：前端每 2-3 秒调用 `GET /api/jobs/{job_id}` 查询任务状态，根据返回的 `stage` 字段更新进度条。

**状态机（最小集合）**：

```
CREATED → AUDIO_EXTRACTING → ASR_PROCESSING
    → ANALYZING → SCRIPT_GENERATING → RENDERING → SUCCEEDED
                                                 → FAILED
```
> 注：ASR_PROCESSING 阶段同时完成字幕解析入库，无独立 SUBTITLE_GENERATING 状态。

**前端伪代码**：

```javascript
// 提交任务后开始轮询
const pollJob = async (jobId) => {
  const timer = setInterval(async () => {
    const res = await fetch(`/api/jobs/${jobId}`)
    const job = await res.json()
    
    // 更新进度条
    progress.value = job.progress        // 0-100
    currentStage.value = job.stage       // 当前阶段名称
    stageMessage.value = job.message     // 阶段描述文案
    
    if (job.stage === 'SUCCEEDED' || job.stage === 'FAILED') {
      clearInterval(timer)
      if (job.stage === 'SUCCEEDED') {
        videoUrl.value = job.result.video_url
      }
    }
  }, 3000) // 每3秒轮询
}
```

### 4.2 为什么不用 SSE/WebSocket

| 方案 | 复杂度 | 实时性 | MVP 适合度 |
|------|--------|--------|------------|
| **轮询** | ⭐ | 3秒延迟 | ✅ 完全够用 |
| SSE | ⭐⭐⭐ | 实时 | ❌ 过度设计 |
| WebSocket | ⭐⭐⭐⭐ | 实时 | ❌ 过度设计 |

视频处理本身就要几十秒到几分钟，3 秒轮询延迟完全可以忽略。

### 4.3 后端怎么知道任务状态

不需要复杂监控。后端任务执行是串行流程，每完成一个阶段就更新数据库（或内存字典）中的状态：

```python
# FastAPI 后端 - 任务执行伪代码
async def process_job(job_id: str, video_path: str):
    try:
        update_job(job_id, stage="AUDIO_EXTRACTING", progress=10)
        audio = extract_audio(video_path)
        
        update_job(job_id, stage="ASR_PROCESSING", progress=25)
        transcript = run_asr(audio)
        subtitle = build_subtitle(transcript)   # 字幕解析入库合并在本阶段完成

        update_job(job_id, stage="ANALYZING", progress=55)
        analysis = analyze_plot(subtitle)
        
        update_job(job_id, stage="SCRIPT_GENERATING", progress=70)
        script = generate_script(analysis)
        
        update_job(job_id, stage="RENDERING", progress=85)
        video = render_video(script)
        
        update_job(job_id, stage="SUCCEEDED", progress=100, result=video)
    except Exception as e:
        update_job(job_id, stage="FAILED", error=str(e))
```

MVP 阶段 `update_job` 可以直接写内存字典，后续再换成数据库。

---

## 5. 后端 API 契约（最小集合）

### 5.1 创建任务

```
POST /api/jobs
Content-Type: multipart/form-data

参数:
  - video: File (必填，视频文件)
  - target_duration: int (可选，目标时长秒数，默认30)
  - ad_style: string (可选，广告风格，默认"default")

响应:
{
  "job_id": "abc123",
  "status": "CREATED",
  "created_at": "2026-03-24T18:00:00Z"
}
```

### 5.2 查询任务状态

```
GET /api/jobs/{job_id}

响应:
{
  "job_id": "abc123",
  "stage": "ANALYZING",
  "progress": 55,
  "message": "正在进行剧情分析...",
  "created_at": "2026-03-24T18:00:00Z",
  "updated_at": "2026-03-24T18:01:30Z",
  "result": null
}
```

### 5.3 获取任务结果

```
GET /api/jobs/{job_id}/result

响应:
{
  "job_id": "abc123",
  "video_url": "/api/files/abc123/final_video.mp4",
  "script": { ... },           // 剪辑脚本 JSON
  "analysis_summary": "...",   // 剧情分析摘要
  "duration": 28.5
}
```

### 5.4 任务列表

```
GET /api/jobs

响应:
{
  "jobs": [
    {
      "job_id": "abc123",
      "stage": "SUCCEEDED",
      "progress": 100,
      "created_at": "2026-03-24T18:00:00Z"
    },
    ...
  ]
}
```

### 5.5 文件下载

```
GET /api/files/{job_id}/{filename}

响应: 文件流（视频/字幕/脚本等）
```

---

## 6. 前端项目结构

```
frontend/
├── index.html
├── package.json
├── vite.config.js
├── src/
│   ├── App.vue                    # 根组件
│   ├── main.js                    # 入口
│   ├── api/
│   │   └── jobs.js                # API 调用封装
│   ├── views/
│   │   ├── UploadView.vue         # 视频上传与任务提交
│   │   ├── ProgressView.vue       # 任务进度展示
│   │   └── ResultView.vue         # 结果查看（视频播放+下载）
│   ├── components/
│   │   ├── VideoUploader.vue      # 上传组件
│   │   ├── ProgressTracker.vue    # 进度条组件
│   │   ├── VideoPlayer.vue        # 视频播放器
│   │   └── JobList.vue            # 任务列表
│   └── router/
│       └── index.js               # Vue Router 路由
```

---

## 7. MVP 前端页面交互流程

```mermaid
flowchart TD
    A[打开页面] --> B[上传视频区域]
    B --> C{选择视频文件}
    C --> D[可选配置参数]
    D --> E[点击开始处理]
    E --> F[POST /api/jobs 创建任务]
    F --> G[跳转到进度页面]
    G --> H[每3秒轮询 GET /api/jobs/id]
    H --> I{任务完成?}
    I -->|否| J[更新进度条与阶段文案]
    J --> H
    I -->|是 成功| K[跳转结果页面]
    I -->|是 失败| L[显示错误信息与重试按钮]
    K --> M[播放成片视频]
    K --> N[下载成片]
    K --> O[查看剪辑脚本与分析]
```

---

## 8. 技术栈完整清单

| 层级 | 技术 | 版本建议 |
|------|------|----------|
| 前端框架 | Vue 3 | 3.4+ |
| 构建工具 | Vite | 5+ |
| UI 组件库 | Element Plus | 最新 |
| 路由 | Vue Router | 4+ |
| HTTP 客户端 | Axios 或 fetch | - |
| 后端框架 | FastAPI | 0.100+ |
| 后端任务 | BackgroundTasks 或线程池 | 内置 |
| 数据存储（MVP） | 内存字典 + 本地文件系统 | - |
| 数据存储（后续） | SQLite → PostgreSQL | - |

---

## 9. 开发启动命令

```bash
# 前端
cd frontend
npm install
npm run dev
# 默认 http://localhost:5173

# 后端
cd backend
pip install fastapi uvicorn python-multipart
uvicorn main:app --reload
# 默认 http://localhost:8000

# Vite 开发代理配置（vite.config.js）
# 将 /api 请求代理到后端 8000 端口
```

---

## 10. 迁移与扩展路径

```
当前 MVP:
  Vue 3 (上传+进度+结果) ─── HTTP 轮询 ──→ FastAPI ──→ 串行执行

后续扩展（按需选择）:
  ┌─ 加登录权限 → 增加 JWT + 用户表
  ├─ 加多任务并发 → FastAPI BackgroundTasks → Celery
  ├─ 加实时推送 → 轮询升级为 SSE
  ├─ 加视频编辑 → 引入时间轴组件
  └─ 加多人协作 → 引入 WebSocket
```

每一步扩展都不需要推翻现有架构，只需在现有基础上叠加。

---

## 11. 与现有文档的关系

- `short_drama_agent_architecture.md`：定义总体业务链路与技术方向
- `mvp-first-roadmap.md`：定义 MVP 优先落地路线
- `system-layered-architecture-detailed.md`：定义完整系统分层架构
- `project-flow-diagrams.md`：定义项目流程图集
- `ai-video-editing-analysis.md`：定义 AI 剪辑模块实现分析
- **本文档**：定义前端技术选型、交互设计、API 契约与进度方案
