// 素材生成：文案、合规与历史

import { useCallback, useEffect, useState } from 'react'
import { ResourcePage } from '../components/ResourcePage'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { apiFetch } from '../lib/api'

interface Variant { variant_id: string; text: string }
interface CopyItem { request_id: string; product_name: string; template: string; variants: Variant[] }

export function CreativePage() {
  const { token } = useAuth()
  const { t, locale, currency } = useI18n()
  const opts = { token, locale, currency }
  const [productName, setProductName] = useState('防摔旅行背包')
  const [template, setTemplate] = useState('product_desc')
  const [text, setText] = useState('全网最低价，绝对第一')
  const [variants, setVariants] = useState<Variant[]>([])
  const [copies, setCopies] = useState<CopyItem[]>([])
  const [compliance, setCompliance] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    const data = await apiFetch<{ copies: CopyItem[] }>('/creative/copies', {}, opts)
    setCopies(data.copies)
  }, [token, locale, currency])

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : 'failed'))
  }, [load])

  return (
    <ResourcePage title={t('creative.title')} subtitle={t('creative.subtitle')} error={error}>
      <div className="resource-grid">
        <form
          className="resource-form"
          onSubmit={(event) => {
            event.preventDefault()
            void (async () => {
              setError(null)
              try {
                const result = await apiFetch<{ variants: Variant[] }>('/creative/generate', {
                  method: 'POST',
                  body: JSON.stringify({ product_name: productName, template }),
                }, opts)
                setVariants(result.variants)
                await load()
              } catch (e) {
                setError(e instanceof Error ? e.message : 'failed')
              }
            })()
          }}
        >
          <label>商品<input value={productName} onChange={(e) => setProductName(e.target.value)} /></label>
          <label>
            模板
            <select value={template} onChange={(e) => setTemplate(e.target.value)}>
              <option value="product_desc">product_desc</option>
              <option value="promo_banner">promo_banner</option>
              <option value="social_post">social_post</option>
            </select>
          </label>
          <button type="submit">生成文案</button>
          {variants.map((item) => <p key={item.variant_id}>{item.variant_id}: {item.text}</p>)}
          <label>合规检查<textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <button
            type="button"
            onClick={() => void (async () => {
              const result = await apiFetch<{ passed: boolean; violations: string[] }>('/creative/compliance-check', {
                method: 'POST',
                body: JSON.stringify({ text }),
              }, opts)
              setCompliance(result.passed ? '通过' : `未通过：${result.violations.join('、')}`)
            })()}
          >
            检查合规
          </button>
          <p className="resource-note">{compliance}</p>
        </form>
        <section className="resource-panel">
          <button type="button" onClick={() => void load()}>{t('common.refresh')}</button>
          <table className="data-table">
            <thead><tr><th>商品</th><th>模板</th><th>变体</th></tr></thead>
            <tbody>
              {copies.length === 0 ? <tr><td colSpan={3}>{t('common.empty')}</td></tr> : copies.map((item) => (
                <tr key={item.request_id}>
                  <td>{item.product_name}</td>
                  <td>{item.template}</td>
                  <td>{item.variants.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </ResourcePage>
  )
}
