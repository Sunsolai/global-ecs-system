// 知识平台：登记、审核、向量化

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'
import { pollJob } from '../lib/jobs'

interface Asset {
  id: string
  title: string
  modality: string
  review_status: string
  vector_id: string | null
}

export function KnowledgePage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [title, setTitle] = useState('旅行装备手册')
  const [modality, setModality] = useState('text')
  const [contentUri, setContentUri] = useState('mock://knowledge/guide.md')
  const [asyncVector, setAsyncVector] = useState(false)
  const [assets, setAssets] = useState<Asset[]>([])
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState('')

  const load = useCallback(async () => {
    setAssets(await apiFetch<Asset[]>('/knowledge/assets', {}, opts))
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  async function run(task: () => Promise<void>) {
    setError(null)
    try {
      await task()
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'failed')
    }
  }

  return (
    <ResourcePage title={t('knowledge.title')} subtitle={t('knowledge.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void run(async () => {
              await apiFetch('/knowledge/assets', {
                method: 'POST',
                body: JSON.stringify({ title, modality, content_uri: contentUri }),
              }, opts)
              setNote('已登记')
            })
          }}
        >
          <label>标题<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label>
            模态
            <select value={modality} onChange={(e) => setModality(e.target.value)}>
              <option value="text">text</option>
              <option value="image">image</option>
              <option value="video">video</option>
            </select>
          </label>
          <label>内容 URI<input value={contentUri} onChange={(e) => setContentUri(e.target.value)} /></label>
          <button type="submit">登记资产</button>
          <label className="resource-check">
            <input type="checkbox" checked={asyncVector} onChange={(e) => setAsyncVector(e.target.checked)} />
            {t('common.async')}
          </label>
          <p className="resource-note">{note}</p>
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>标题</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              {assets.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : assets.map((asset) => (
                <tr key={asset.id}>
                  <td>{asset.title}</td>
                  <td>{asset.review_status}{asset.vector_id ? ` · ${asset.vector_id}` : ''}</td>
                  <td className="resource-actions">
                    <button type="button" onClick={() => void run(async () => {
                      await apiFetch(`/knowledge/assets/${asset.id}/approve`, { method: 'POST' }, opts)
                    })}>审核</button>
                    <button type="button" onClick={() => void run(async () => {
                      const path = `/knowledge/assets/${asset.id}/vectorize${asyncVector ? '?async_run=true' : ''}`
                      const result = await apiFetch<{ job_id?: string; status?: string }>(path, { method: 'POST' }, opts)
                      if (result.job_id && result.status === 'pending') {
                        const job = await pollJob(result.job_id, opts)
                        setNote(`向量化 ${job.status}`)
                      }
                    })}>向量化</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
