// SDD：提交规格并查看五阶段产出

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'
import { pollJob } from '../lib/jobs'

interface Stage { stage: string; status: string; output: Record<string, unknown> }
interface RunRow { run_id: string; status: string; current_stage: string | null; stage_results: Stage[] }

export function SddPage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [spec, setSpec] = useState('用户登录：支持邮箱与 OAuth')
  const [asyncRun, setAsyncRun] = useState(false)
  const [stages, setStages] = useState<Stage[]>([])
  const [runs, setRuns] = useState<RunRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState('')

  const load = useCallback(async () => {
    const data = await apiFetch<{ runs: RunRow[] }>('/sdd/runs', {}, opts)
    setRuns(data.runs)
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  return (
    <ResourcePage title={t('sdd.title')} subtitle={t('sdd.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void (async () => {
              setError(null)
              try {
                const started = await apiFetch<{ job_id?: string; status?: string; run_id: string; stages_completed?: number }>(
                  '/sdd/runs',
                  { method: 'POST', body: JSON.stringify({ spec_text: spec, async_run: asyncRun }) },
                  opts,
                )
                let runId = started.run_id
                if (started.job_id && started.status === 'pending') {
                  const job = await pollJob(started.job_id, opts)
                  setNote(`任务 ${job.status}`)
                  if (!runId) {
                    const result = job.result as { run_id?: string } | undefined
                    runId = result?.run_id || ''
                  }
                }
                if (runId) {
                  const detail = await apiFetch<RunRow>(`/sdd/runs/${runId}`, {}, opts)
                  setStages(detail.stage_results)
                }
                await load()
              } catch (e) {
                setError(e instanceof Error ? e.message : 'failed')
              }
            })()
          }}
        >
          <label>规格<textarea rows={6} value={spec} onChange={(e) => setSpec(e.target.value)} /></label>
          <label className="resource-check">
            <input type="checkbox" checked={asyncRun} onChange={(e) => setAsyncRun(e.target.checked)} />
            {t('common.async')}
          </label>
          <button type="submit">运行流水线</button>
          <p className="resource-note">{note}</p>
          <ol className="stage-list">
            {stages.map((stage) => (
              <li key={stage.stage}><strong>{stage.stage}</strong> · {stage.status}</li>
            ))}
          </ol>
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>运行</th><th>状态</th><th>阶段</th></tr></thead>
            <tbody>
              {runs.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : runs.map((run) => (
                <tr key={run.run_id} onClick={() => setStages(run.stage_results)}>
                  <td>{run.run_id.slice(0, 8)}</td>
                  <td>{run.status}</td>
                  <td>{run.current_stage || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
