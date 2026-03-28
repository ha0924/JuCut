<template>
  <el-card shadow="never" class="script-panel">
    <template #header>
      <div class="panel-header">
        <div class="panel-title">
          <el-icon size="18"><Document /></el-icon>
          <span>广告脚本</span>
        </div>
        <el-button size="small" @click="copyScript">
          <el-icon><CopyDocument /></el-icon>
          一键复制
        </el-button>
      </div>
    </template>

    <div v-if="script" class="script-content">
      {{ script }}
    </div>
    <el-empty v-else description="暂无脚本" />
  </el-card>
</template>

<script setup>
import { ElMessage } from 'element-plus'

const props = defineProps({
  script: { type: String, default: '' },
})

async function copyScript() {
  if (!props.script) return
  try {
    await navigator.clipboard.writeText(props.script)
    ElMessage.success('脚本已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}
</script>

<style scoped>
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.script-content {
  font-size: 15px;
  line-height: 1.8;
  white-space: pre-wrap;
  color: var(--el-text-color-primary);
}
</style>
