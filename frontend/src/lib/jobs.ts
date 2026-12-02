// 轮询平台异步任务，直到完成或失败

import { apiFetch, type ApiOptions } from './api'

export interface JobView {
  job_id: string
  status: string
  result?: unknown
  error?: string
  attempts?: number
}

export async function pollJob(jobId: string, opts: ApiOptions): Promise<JobView> {
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const job = await apiFetch<JobView>(`/jobs/${jobId}`, {}, opts)
    if (job.status === 'completed' || job.status === 'failed') return job
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  throw new Error('任务仍在执行')
}
