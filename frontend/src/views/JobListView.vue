<template>
  <div class="job-list-view">
    <div class="page-header">
      <h2>任务列表</h2>
      <el-button type="primary" @click="$router.push('/')">
        <el-icon><Plus /></el-icon>
        新建任务
      </el-button>
    </div>

    <!-- 刷新提示 -->
    <el-alert
      v-if="store.pendingJobs.length > 0"
      :title="`有 ${store.pendingJobs.length} 个任务正在处理中`"
      type="info"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <!-- 任务表格 -->
    <el-card shadow="never">
      <el-table
        v-loading="store.isLoading"
        :data="store.jobs"
        stripe
        row-cursor="pointer"
        @row-click="(row) => $router.push(`/jobs/${row.id}`)"
      >
        <el-table-column prop="original_filename" label="文件名" min-width="200">
          <template #default="{ row }">
            <div class="filename-cell">
              <el-icon><VideoCamera /></el-icon>
              <span>{{ row.original_filename }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="状态" width="160">
          <template #default="{ row }">
            <JobStatusBadge :status="row.status" :progress="row.progress_pct" />
          </template>
        </el-table-column>

        <el-table-column label="进度" width="140">
          <template #default="{ row }">
            <el-progress
              v-if="!['SUCCEEDED', 'FAILED'].includes(row.status)"
              :percentage="row.progress_pct"
              :color="progressColor(row.status)"
              :stroke-width="6"
            />
            <span v-else-if="row.status === 'SUCCEEDED'" class="text-success">完成</span>
            <span v-else class="text-danger">失败</span>
          </template>
        </el-table-column>

        <el-table-column label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              type="primary"
              link
              @click.stop="$router.push(`/jobs/${row.id}`)"
            >
              查看
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="store.total"
          layout="total, prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useJobsStore } from '../stores/jobs'
import JobStatusBadge from '../components/JobStatusBadge.vue'

const store = useJobsStore()
const currentPage = ref(1)
const pageSize = ref(20)

onMounted(() => loadJobs())

async function loadJobs() {
  await store.fetchJobs(pageSize.value, (currentPage.value - 1) * pageSize.value)
}

function handlePageChange(page) {
  currentPage.value = page
  loadJobs()
}

function progressColor(status) {
  const map = {
    AUDIO_EXTRACTING: '#409eff',
    ASR_PROCESSING: '#67c23a',
    ANALYZING: '#e6a23c',
    SCRIPT_GENERATING: '#f56c6c',
    RENDERING: '#909399',
  }
  return map[status] ?? '#409eff'
}

function formatTime(iso) {
  if (!iso) return '-'
  return new Date(iso).toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}
</script>

<style scoped>
.job-list-view {
  max-width: 1100px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}

.filename-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}

.text-success { color: var(--el-color-success); font-weight: 500; }
.text-danger  { color: var(--el-color-danger);  font-weight: 500; }

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
