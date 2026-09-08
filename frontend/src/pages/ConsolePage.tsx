// 十项目统一控制台（P3 增强：健康度 / mock-live 比例 / 成本）

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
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
    eval_suite?: string
  }
  health?: { status: string; database: string; event_bus: string }
  llm_usage_ratio?: Record<string, { mock: number; live: number; live_pct: number }>
  cost?: { total_cost_usd?: number }
  cost_by_tenant?: Record<string, number>
  eval_summary?: {
    pass_rate?: number
    total?: number
    passed?: number
    suite_mode?: string
    regression?: { regressed?: boolean; delta_pass_rate?: number | null }
  }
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
        <section className="console-card">
          <h2>{t('nav.eval')}</h2>
          {overview.eval_summary ? (
            <>
              <p className="console-stat">{overview.eval_summary.pass_rate?.toFixed(1) ?? '-'}%</p>
              <p className="console-meta">
                {overview.eval_summary.passed}/{overview.eval_summary.total} · {overview.eval_summary.suite_mode}
                {overview.eval_summary.regression?.regressed ? ' · regressed' : ''}
              </p>
            </>
          ) : (
            <p className="console-meta">{t('eval.no_jobs')}</p>
          )}
          <Link to="/console/eval" className="eval-link-card">{t('console.eval_link')}</Link>
        </section>
      </div>
    </div>
  )
}
