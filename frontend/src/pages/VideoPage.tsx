// 视频切片：创建项目、按平台切片、列表

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'

interface ProjectRow {
  project_id: string
  title: string
  status: string
  transcript_segments: number
  clips: { clip_id: string; platform: string }[]
}

export function VideoPage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [title, setTitle] = useState('开箱短片')
  const [sourceUri, setSourceUri] = useState('mock://videos/unbox.mp4')
  const [platform, setPlatform] = useState('douyin')
  const [projectId, setProjectId] = useState('')
  const [projects, setProjects] = useState<ProjectRow[]>([])
  const [detail, setDetail] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    const data = await apiFetch<{ projects: ProjectRow[] }>('/videoclip/projects', {}, opts)
    setProjects(data.projects)
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  return (
    <ResourcePage title={t('video.title')} subtitle={t('video.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void (async () => {
              setError(null)
              try {
                const created = await apiFetch<{ project_id: string; status: string }>('/videoclip/projects', {
                  method: 'POST',
                  body: JSON.stringify({ title, source_uri: sourceUri }),
                }, opts)
                setProjectId(created.project_id)
                setDetail(`${created.project_id} · ${created.status}`)
                await load()
              } catch (e) {
                setError(e instanceof Error ? e.message : 'failed')
              }
            })()
          }}
        >
          <label>标题<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label>源视频<input value={sourceUri} onChange={(e) => setSourceUri(e.target.value)} /></label>
          <button type="submit">创建并分析</button>
          <label>
            平台
            <select value={platform} onChange={(e) => setPlatform(e.target.value)}>
              <option value="douyin">douyin</option>
              <option value="xiaohongshu">xiaohongshu</option>
              <option value="youtube_shorts">youtube_shorts</option>
            </select>
          </label>
          <button
            type="button"
            disabled={!projectId}
            onClick={() => void (async () => {
              const clip = await apiFetch<{ clip_id: string; output_path: string }>(`/videoclip/projects/${projectId}/clip`, {
                method: 'POST',
                body: JSON.stringify({ platform }),
              }, opts)
              setDetail(`${clip.clip_id} · ${clip.output_path}`)
              await load()
            })()}
          >
            生成切片
          </button>
          <p className="resource-note">{detail}</p>
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>标题</th><th>状态</th><th>切片</th></tr></thead>
            <tbody>
              {projects.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : projects.map((item) => (
                <tr key={item.project_id} onClick={() => setProjectId(item.project_id)}>
                  <td>{item.title}</td>
                  <td>{item.status}</td>
                  <td>{item.clips.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
