// 模型微调：数据集与任务状态

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'
import { pollJob } from '../lib/jobs'

interface Dataset { dataset_id: string; name: string; format: string; record_count: number }
interface Job { job_id: string; status: string; dataset_id: string }

export function FinetunePage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [name, setName] = useState('sales-sft')
  const [datasetId, setDatasetId] = useState('')
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [asyncRun, setAsyncRun] = useState(false)
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    const [datasetBody, jobBody] = await Promise.all([
      apiFetch<{ datasets: Dataset[] }>('/finetune/datasets', {}, opts),
      apiFetch<{ jobs: Job[] }>('/finetune/jobs', {}, opts),
    ])
    setDatasets(datasetBody.datasets)
    setJobs(jobBody.jobs)
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  return (
    <ResourcePage title={t('finetune.title')} subtitle={t('finetune.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void (async () => {
              setError(null)
              try {
                const created = await apiFetch<Dataset>('/finetune/datasets', {
                  method: 'POST',
                  body: JSON.stringify({ name, format: 'sft' }),
                }, opts)
                setDatasetId(created.dataset_id)
                setNote(`数据集 ${created.dataset_id} · ${created.record_count} 条`)
                await load()
              } catch (e) {
                setError(e instanceof Error ? e.message : 'failed')
              }
            })()
          }}
        >
          <label>数据集名称<input value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="resource-check">
            <input type="checkbox" checked={asyncRun} onChange={(e) => setAsyncRun(e.target.checked)} />
            {t('common.async')}
          </label>
          <button type="submit">构建数据集</button>
          <label>数据集 ID<input value={datasetId} onChange={(e) => setDatasetId(e.target.value)} /></label>
          <button
            type="button"
            disabled={!datasetId}
            onClick={() => void (async () => {
              const job = await apiFetch<Job & { job_id?: string; finetune_job_id?: string }>('/finetune/jobs', {
                method: 'POST',
                body: JSON.stringify({
                  dataset_id: datasetId,
                  base_model: 'qwen2.5-7b',
                  lora_rank: 8,
                  async_run: asyncRun,
                }),
              }, opts)
              if (job.finetune_job_id && job.status === 'pending' && job.job_id) {
                const queued = await pollJob(job.job_id, opts)
                setNote(`微调 ${queued.status}`)
              } else {
                setNote(`任务 ${job.job_id} · ${job.status}`)
              }
              await load()
            })()}
          >
            启动微调
          </button>
          <p className="resource-note">{note}</p>
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>任务</th><th>数据集</th><th>状态</th></tr></thead>
            <tbody>
              {jobs.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : jobs.map((job) => (
                <tr key={job.job_id}>
                  <td>{job.job_id.slice(0, 8)}</td>
                  <td>{job.dataset_id.slice(0, 8)}</td>
                  <td>{job.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="resource-note">数据集 {datasets.length} 个</p>
        </section>
      </div>
    </ResourcePage>
  )
}
