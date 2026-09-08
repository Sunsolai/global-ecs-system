// 十项目统一控制台（P3 增强：健康度 / mock-live 比例 / 成本）

import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'

interface ContextMeta {
  name: string
  prefix: string
  llm_wired: boolean
  live_features: string[]
}

interface Overview {
  agents: Record<string, unknown>
  contexts: ContextMeta[]
  governance: Record<string, unknown>
  event_bus: string
  platform?: {
    llm_mode: string
    asr_mode: string
    ffmpeg_mode: string
    embedding_mode: string
  }
  health?: { status: string; database: string; event_bus: string }
  llm_usage_ratio?: Record<string, { mock: number; live: number; live_pct: number }>
  cost?: { total_cost_usd?: number }
  cost_by_tenant?: Record<string, number>
}

const CONTEXT_LABELS: Record<string, string> = {
  advisory: '① 商品咨询',
  dataplatform: '② 数据中台',
  knowledge: '③ 知识平台',
  creative: '④ 素材生成',
  assessment: '⑤ 员工考核',
  videoclip: '⑥ 视频切片',
  finetune: '⑦ 模型微调',
  sdd: '⑧ SDD 效能',
}

export function ConsolePage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const [overview, setOverview] = useState<Overview | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    apiFetch<Overview>('/console/overview', {}, { token, locale, currency })
      .then(setOverview)
      .catch((e) => setError(e instanceof Error ? e.message : 'load failed'))
  }, [token, locale, currency])

  if (error) return <div className="page-error">{error}</div>
  if (!overview) return <div className="page-loading">Loading…</div>

  const agentCount = Object.keys(overview.agents || {}).length
  const plat = overview.platform

  return (
    <div className="console-page">
      <header className="page-header">
        <h1>{t('console.title')}</h1>
        <p className="page-header__sub">
          {overview.health?.status ?? 'unknown'} · DB {overview.health?.database ?? '-'}
          {plat ? ` · LLM ${plat.llm_mode} · ASR ${plat.asr_mode}` : ''}
        </p>
      </header>
      <div className="console-grid">
        <section className="console-card">
          <h2>{t('console.agents')}</h2>
          <p className="console-stat">{agentCount}</p>
          <ul className="console-list">
            {Object.entries(overview.agents).map(([name, meta]) => (
              <li key={name}>
                <strong>{name}</strong>
                <span>{String((meta as { description?: string }).description ?? '')}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="console-card">
          <h2>Platform Modes</h2>
          {plat && (
            <ul className="console-list">
              <li>LLM: <code>{plat.llm_mode}</code></li>
              <li>ASR: <code>{plat.asr_mode}</code></li>
              <li>FFmpeg: <code>{plat.ffmpeg_mode}</code></li>
              <li>Embedding: <code>{plat.embedding_mode}</code></li>
            </ul>
          )}
          <p className="console-meta">EventBus: {overview.event_bus}</p>
          {overview.cost?.total_cost_usd != null && (
            <p className="console-meta">Total cost: ${overview.cost.total_cost_usd.toFixed(4)}</p>
          )}
        </section>
        <section className="console-card">
          <h2>{t('console.contexts')}</h2>
          <ul className="context-grid">
            {overview.contexts.map((ctx) => (
              <li key={ctx.name} className="context-chip">
                <span>{CONTEXT_LABELS[ctx.name] ?? ctx.name}</span>
                <code>{ctx.prefix}</code>
                {ctx.llm_wired && <span className="context-chip__live">LLM</span>}
              </li>
            ))}
          </ul>
        </section>
        {overview.llm_usage_ratio && Object.keys(overview.llm_usage_ratio).length > 0 && (
          <section className="console-card">
            <h2>Mock / Live 比例</h2>
            <ul className="console-list">
              {Object.entries(overview.llm_usage_ratio).map(([ctx, r]) => (
                <li key={ctx}>
                  <strong>{ctx}</strong>
                  <span>live {r.live_pct}% ({r.live}/{r.mock + r.live})</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  )
}
