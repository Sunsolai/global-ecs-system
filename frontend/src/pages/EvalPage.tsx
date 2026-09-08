// Harness 评测中心：触发任务、趋势、明细与历史

import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../lib/api'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'

type JobSuite = 'smoke' | 'full' | 'industry' | 'advisory'

interface TrendResponse {
  latest_run_id?: string
  latest_pass_rate?: number
  baseline_pass_rate?: number | null
  delta_pass_rate?: number | null
  regressed?: boolean
  by_context?: Record<string, { pass_rate?: number; delta_pass_rate?: number | null; regressed?: boolean }>
}

interface EvalResultRow {
  case_id: string
  context: string
  passed: boolean
  severity?: string
  judge_score?: number | null
  checks?: Record<string, boolean>
}

interface EvalReport {
  run_id: string
  pass_rate: number
  total: number
  passed: number
  suite_mode?: string
  duration_ms?: number
  results?: EvalResultRow[]
  by_context?: Record<string, { pass_rate: number; passed: number; total: number }>
}

interface EvalJob {
  id: string
  status: string
  suite: string
  pass_rate?: number
  total?: number
  passed?: number
  run_id?: string
  created_at?: string
  error?: string
}

interface OverviewEvalSummary {
  pass_rate?: number
  total?: number
  passed?: number
  suite_mode?: string
  regression?: { regressed?: boolean; delta_pass_rate?: number | null }
}

export function EvalPage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const apiOpts = { token, locale, currency }

  const [trend, setTrend] = useState<TrendResponse | null>(null)
  const [report, setReport] = useState<EvalReport | null>(null)
  const [jobs, setJobs] = useState<EvalJob[]>([])
  const [summary, setSummary] = useState<OverviewEvalSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setError(null)
    try {
      const [overviewRes, trendRes, reportRes, jobsRes] = await Promise.allSettled([
        apiFetch<{ eval_summary?: OverviewEvalSummary }>('/console/overview', {}, apiOpts),
        apiFetch<TrendResponse>('/eval/trend', {}, apiOpts),
        apiFetch<EvalReport>('/eval/reports/latest', {}, apiOpts),
        apiFetch<{ jobs: EvalJob[] }>('/eval/jobs?limit=10', {}, apiOpts),
      ])

      if (overviewRes.status === 'fulfilled') {
        setSummary(overviewRes.value.eval_summary ?? null)
      }
      if (trendRes.status === 'fulfilled') {
        setTrend(trendRes.value)
      }
      if (reportRes.status === 'fulfilled') {
        setReport(reportRes.value)
      } else {
        setReport(null)
      }
      if (jobsRes.status === 'fulfilled') {
        setJobs(jobsRes.value.jobs)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'load failed')
    } finally {
      setLoading(false)
    }
  }, [token, locale, currency])

  useEffect(() => {
    refresh()
    const timer = window.setInterval(refresh, 8000)
    return () => window.clearInterval(timer)
  }, [refresh])

  const triggerJob = async (suite: JobSuite) => {
    setRunning(suite)
    setMessage(null)
    setError(null)
    try {
      const res = await apiFetch<EvalJob & { job_id?: string; status?: string }>(
        '/eval/jobs',
        { method: 'POST', body: JSON.stringify({ suite, async_run: true }) },
        apiOpts,
      )
      const jobId = res.id ?? res.job_id
      setMessage(`${t('eval.job_started')}: ${jobId ?? res.status}`)
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'trigger failed')
    } finally {
      setRunning(null)
    }
  }

  const saveBaseline = async () => {
    setRunning('baseline')
    setError(null)
    try {
      await apiFetch('/eval/baseline', { method: 'POST', body: JSON.stringify({}) }, apiOpts)
      setMessage(t('eval.baseline_saved'))
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'baseline failed')
    } finally {
      setRunning(null)
    }
  }

  if (loading) return <div className="page-loading">{t('eval.loading')}</div>

  const passRate = report?.pass_rate ?? summary?.pass_rate ?? trend?.latest_pass_rate ?? 0
  const delta = trend?.delta_pass_rate ?? summary?.regression?.delta_pass_rate
  const regressed = trend?.regressed ?? summary?.regression?.regressed

  return (
    <div className="eval-page">
      <header className="page-header">
        <div>
          <h1>{t('eval.title')}</h1>
          <p className="page-header__sub">
            {t('eval.subtitle')} · {report?.suite_mode ?? summary?.suite_mode ?? 'full'}
          </p>
        </div>
        <Link to="/console" className="eval-link-back">{t('eval.back_console')}</Link>
      </header>

      {error && <div className="page-error eval-banner eval-banner--error">{error}</div>}
      {message && <div className="eval-banner eval-banner--ok">{message}</div>}

      <section className="eval-summary-grid">
        <div className="console-card eval-stat-card">
          <h2>{t('eval.pass_rate')}</h2>
          <p className="console-stat">{passRate.toFixed(1)}%</p>
          {delta != null && (
            <p className={`eval-delta${(delta ?? 0) < 0 ? ' eval-delta--down' : ' eval-delta--up'}`}>
              Δ {delta > 0 ? '+' : ''}{delta}% {regressed ? t('eval.regressed') : t('eval.stable')}
            </p>
          )}
          <p className="console-meta">
            {report?.passed ?? summary?.passed ?? '-'} / {report?.total ?? summary?.total ?? '-'} {t('eval.cases')}
          </p>
        </div>

        <div className="console-card">
          <h2>{t('eval.actions')}</h2>
          <div className="eval-actions">
            {(['smoke', 'full', 'advisory', 'industry'] as JobSuite[]).map((suite) => (
              <button
                key={suite}
                type="button"
                className="eval-action-btn"
                disabled={running !== null}
                onClick={() => triggerJob(suite)}
              >
                {running === suite ? '…' : t(`eval.suite.${suite}`)}
              </button>
            ))}
            <button
              type="button"
              className="eval-action-btn eval-action-btn--secondary"
              disabled={running !== null}
              onClick={saveBaseline}
            >
              {running === 'baseline' ? '…' : t('eval.save_baseline')}
            </button>
          </div>
        </div>
      </section>

      {report?.by_context && Object.keys(report.by_context).length > 0 && (
        <section className="console-card eval-context-section">
          <h2>{t('eval.by_context')}</h2>
          <ul className="eval-bars">
            {Object.entries(report.by_context).map(([ctx, stats]) => (
              <li key={ctx} className="eval-bar-row">
                <span className="eval-bar-label">{ctx}</span>
                <div className="eval-bar-track">
                  <div className="eval-bar-fill" style={{ width: `${stats.pass_rate}%` }} />
                </div>
                <span className="eval-bar-value">{stats.pass_rate}%</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {report?.results && report.results.length > 0 && (
        <section className="eval-table-section">
          <h2>{t('eval.case_details')}</h2>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t('eval.col.context')}</th>
                <th>{t('eval.col.case')}</th>
                <th>{t('eval.col.status')}</th>
                <th>{t('eval.col.severity')}</th>
                <th>{t('eval.col.judge')}</th>
              </tr>
            </thead>
            <tbody>
              {report.results.map((row) => (
                <tr key={`${row.context}-${row.case_id}`} className={row.passed ? '' : 'eval-row--fail'}>
                  <td><code>{row.context}</code></td>
                  <td>{row.case_id}</td>
                  <td>{row.passed ? t('eval.pass') : t('eval.fail')}</td>
                  <td>{row.severity ?? '-'}</td>
                  <td>{row.judge_score != null ? row.judge_score.toFixed(1) : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <section className="eval-table-section">
        <h2>{t('eval.job_history')}</h2>
        {jobs.length === 0 ? (
          <p className="console-meta">{t('eval.no_jobs')}</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>{t('eval.col.suite')}</th>
                <th>{t('eval.col.status')}</th>
                <th>{t('eval.pass_rate')}</th>
                <th>{t('eval.col.created')}</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td><code>{job.id.slice(-12)}</code></td>
                  <td>{job.suite}</td>
                  <td>{job.status}</td>
                  <td>{job.pass_rate != null ? `${job.pass_rate}%` : '-'}</td>
                  <td>{job.created_at ? new Date(job.created_at).toLocaleString() : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  )
}
