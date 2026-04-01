# JuCut Frontend

Vue3 + Pinia + Vite 前端架子。

## 技术栈

| 类别 | 选型 |
|------|------|
| 框架 | Vue 3 (Composition API) |
| 状态管理 | Pinia |
| 路由 | Vue Router 4 |
| HTTP | Axios |
| SSE 推送 | 原生 EventSource |
| 构建 | Vite |

## 目录结构

```
src/
├── api/
│   ├── client.js        # axios 实例，统一拦截器
│   ├── jobs.js          # Jobs 接口（createJob / listJobs / getJob / getJobResult）
│   └── files.js         # 文件访问 URL 拼接
├── stores/
│   ├── jobs.js          # 任务快照 + SSE 增量更新
│   └── ui.js            # 全局 UI 状态（loading / toast）
├── composables/
│   └── useJobSSE.js     # SSE 订阅封装（connect / disconnect / 断线重连）
├── views/
│   ├── UploadView.vue   # 视频上传页
│   ├── JobListView.vue  # 任务列表页
│   └── JobDetailView.vue # 任务详情页（进度 + 日志 + 成品展示）
├── components/
│   ├── ProgressStepper.vue  # 8 步进度条
│   ├── ScriptPanel.vue      # EditScript 脚本展示
│   └── ClipList.vue         # 片段列表表格
├── router/index.js      # 路由配置
├── App.vue              # 根组件（导航 + RouterView + Toast）
└── main.js              # Vue 应用入口
```

## 开发启动

```bash
npm install
npm run dev
```

## 环境变量

`.env.development`：

```
VITE_API_BASE_URL=http://localhost:8000
```

## API 接口预留

所有接口均已在 `src/api/jobs.js` 中定义 stub，对应后端路由：

| 方法 | 路径 | 用途 |
|------|------|------|
| POST | `/api/jobs` | 创建任务（multipart 上传视频）|
| GET | `/api/jobs` | 任务列表（分页）|
| GET | `/api/jobs/{job_id}` | 任务快照 |
| GET | `/api/jobs/{job_id}/events` | SSE 实时推送 |
| GET | `/api/jobs/{job_id}/result` | 成品结果 |
| GET | `/api/files/{job_id}/{filename}` | 文件访问 |
