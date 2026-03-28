import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as jobsApi from '../api/jobs'

export const useJobsStore = defineStore('jobs', () => {
  // ── state ──────────────────────────────────────────────────────
  const jobs = ref([])
  const currentJob = ref(null)
  const currentResult = ref(null)
  const isLoading = ref(false)
  const total = ref(0)

  // ── getters ────────────────────────────────────────────────────
  const pendingJobs = computed(() =>
    jobs.value.filter((j) => !['SUCCEEDED', 'FAILED'].includes(j.status)),
  )

  const successJobs = computed(() =>
    jobs.value.filter((j) => j.status === 'SUCCEEDED'),
  )

  // ── actions ────────────────────────────────────────────────────
  async function fetchJobs(limit = 20, offset = 0) {
    isLoading.value = true
    try {
      const { data } = await jobsApi.fetchJobs(limit, offset)
      jobs.value = data.jobs
      total.value = data.total
    } finally {
      isLoading.value = false
    }
  }

  async function fetchJob(jobId) {
    isLoading.value = true
    try {
      const { data } = await jobsApi.fetchJob(jobId)
      currentJob.value = data
      // 更新列表中对应项
      const idx = jobs.value.findIndex((j) => j.id === jobId)
      if (idx >= 0) jobs.value[idx] = data
      return data
    } finally {
      isLoading.value = false
    }
  }

  async function uploadVideo(file, params, onProgress) {
    isLoading.value = true
    try {
      const { data } = await jobsApi.uploadJob(file, params, onProgress)
      // 插入列表头部
      jobs.value.unshift(data)
      currentJob.value = data
      total.value++
      return data
    } finally {
      isLoading.value = false
    }
  }

  async function fetchResult(jobId) {
    isLoading.value = true
    try {
      const { data } = await jobsApi.fetchResult(jobId)
      currentResult.value = data
      return data
    } finally {
      isLoading.value = false
    }
  }

  function updateJobStatus(jobId, patch) {
    // SSE 更新时调用，不发请求
    if (currentJob.value?.id === jobId) {
      Object.assign(currentJob.value, patch)
    }
    const idx = jobs.value.findIndex((j) => j.id === jobId)
    if (idx >= 0) Object.assign(jobs.value[idx], patch)
  }

  function clearCurrent() {
    currentJob.value = null
    currentResult.value = null
  }

  return {
    jobs,
    currentJob,
    currentResult,
    isLoading,
    total,
    pendingJobs,
    successJobs,
    fetchJobs,
    fetchJob,
    uploadVideo,
    fetchResult,
    updateJobStatus,
    clearCurrent,
  }
})
