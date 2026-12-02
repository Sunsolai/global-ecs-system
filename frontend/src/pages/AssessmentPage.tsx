// 员工考核：创建会话、模拟一轮、查看报告

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'

interface SessionRow { session_id: string; trainee_id: string; status: string; turn_count: number }
interface Report { overall_score?: number; strengths?: string[]; improvements?: string[] }

export function AssessmentPage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [traineeId, setTraineeId] = useState('newbie')
  const [scenario, setScenario] = useState('跨境电商商品咨询场景')
  const [sessionId, setSessionId] = useState('')
  const [reply, setReply] = useState('这款背包采用防水面料，适合登机。')
  const [customer, setCustomer] = useState('')
  const [report, setReport] = useState<Report | null>(null)
  const [sessions, setSessions] = useState<SessionRow[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    const data = await apiFetch<{ sessions: SessionRow[] }>('/assessment/sessions', {}, opts)
    setSessions(data.sessions)
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  return (
    <ResourcePage title={t('assessment.title')} subtitle={t('assessment.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void (async () => {
              setError(null)
              try {
                const created = await apiFetch<{ session_id: string }>('/assessment/sessions', {
                  method: 'POST',
                  body: JSON.stringify({ trainee_id: traineeId, scenario }),
                }, opts)
                setSessionId(created.session_id)
                await load()
              } catch (e) {
                setError(e instanceof Error ? e.message : 'failed')
              }
            })()
          }}
        >
          <label>学员<input value={traineeId} onChange={(e) => setTraineeId(e.target.value)} /></label>
          <label>场景<input value={scenario} onChange={(e) => setScenario(e.target.value)} /></label>
          <button type="submit">创建会话</button>
          <label>回复<textarea rows={3} value={reply} onChange={(e) => setReply(e.target.value)} /></label>
          <button
            type="button"
            disabled={!sessionId}
            onClick={() => void (async () => {
              const result = await apiFetch<{ customer_reply: string }>(`/assessment/sessions/${sessionId}/simulate`, {
                method: 'POST',
                body: JSON.stringify({ trainee_response: reply }),
              }, opts)
              setCustomer(result.customer_reply)
              await load()
            })()}
          >
            模拟一轮
          </button>
          <button
            type="button"
            disabled={!sessionId}
            onClick={() => void (async () => {
              setReport(await apiFetch<Report>(`/assessment/sessions/${sessionId}/report`, {}, opts))
            })()}
          >
            查看报告
          </button>
          <p className="resource-note">{customer}</p>
          {report ? <p className="resource-note">综合分 {report.overall_score}</p> : null}
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>学员</th><th>状态</th><th>轮次</th></tr></thead>
            <tbody>
              {sessions.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : sessions.map((item) => (
                <tr key={item.session_id} onClick={() => setSessionId(item.session_id)}>
                  <td>{item.trainee_id}</td>
                  <td>{item.status}</td>
                  <td>{item.turn_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
