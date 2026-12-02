// 数据中台：接入、管道、血缘与导出

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch, apiUrl, authHeaders } from '../lib/api'
import { pollJob } from '../lib/jobs'

interface DataRecord {
  id: string
  layer: string
  record_type: string
  parent_id?: string | null
  payload: Record<string, unknown>
}

export function DataPage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [sourceName, setSourceName] = useState('店内样本')
  const [payloadText, setPayloadText] = useState('[{"sku":"BAG-1","_type":"product"}]')
  const [layer, setLayer] = useState('dwd')
  const [records, setRecords] = useState<DataRecord[]>([])
  const [asyncSynth, setAsyncSynth] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState('')

  const load = useCallback(async () => {
    const data = await apiFetch<{ records: DataRecord[] }>(`/dataplatform/records?layer=${layer}`, {}, opts)
    setRecords(data.records)
  }, [layer, token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  async function run(task: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await task()
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <ResourcePage title={t('data.title')} subtitle={t('data.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void run(async () => {
              const payloads = JSON.parse(payloadText) as Record<string, unknown>[]
              const result = await apiFetch<{ ingested: number }>('/dataplatform/ingest', {
                method: 'POST',
                body: JSON.stringify({ source_name: sourceName, payloads }),
              }, opts)
              setNote(`已接入 ${result.ingested} 条`)
            })
          }}
        >
          <label>数据源<input value={sourceName} onChange={(e) => setSourceName(e.target.value)} /></label>
          <label>载荷 JSON<textarea rows={5} value={payloadText} onChange={(e) => setPayloadText(e.target.value)} /></label>
          <button type="submit" disabled={busy}>接入 ODS</button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(async () => {
              const result = await apiFetch<{ status: string }>('/dataplatform/pipeline/run', {
                method: 'POST',
                body: JSON.stringify({}),
              }, opts)
              setNote(`管道 ${result.status}`)
            })}
          >
            运行清洗
          </button>
          <label className="resource-check">
            <input type="checkbox" checked={asyncSynth} onChange={(e) => setAsyncSynth(e.target.checked)} />
            {t('common.async')}
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(async () => {
              const result = await apiFetch<{ job_id?: string; status?: string; generated?: number }>('/dataplatform/synthesize', {
                method: 'POST',
                body: JSON.stringify({ count: 5, record_type: 'dialogue', async_run: asyncSynth }),
              }, opts)
              if (result.job_id && result.status === 'pending') {
                const job = await pollJob(result.job_id, opts)
                setNote(`合成任务 ${job.status}`)
              } else {
                setNote(`已合成 ${result.generated ?? 0} 条`)
              }
            })}
          >
            合成样本
          </button>
          <p className="resource-note">{busy ? t('common.loading') : note}</p>
        </form>
        <section className="resource-panel">
          <div className="resource-toolbar">
            <select value={layer} onChange={(e) => setLayer(e.target.value)}>
              <option value="ods">ODS</option>
              <option value="dwd">DWD</option>
              <option value="dws">DWS</option>
            </select>
            <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
            <button
              type="button"
              onClick={() => void run(async () => {
                const response = await fetch(apiUrl(`/dataplatform/export/${layer}`), { headers: authHeaders(opts) })
                if (!response.ok) throw new Error(await response.text())
                const blob = await response.blob()
                const url = URL.createObjectURL(blob)
                const link = document.createElement('a')
                link.href = url
                link.download = `dataplatform_${layer}.json`
                link.click()
                URL.revokeObjectURL(url)
              })}
            >
              导出
            </button>
          </div>
          <table className="data-table">
            <thead>
              <tr><th>ID</th><th>类型</th><th>parent_id</th></tr>
            </thead>
            <tbody>
              {records.length === 0 ? (
                <tr><td colSpan={3}>{t('common.empty')}</td></tr>
              ) : records.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td>
                  <td>{row.record_type}</td>
                  <td>{row.parent_id || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
