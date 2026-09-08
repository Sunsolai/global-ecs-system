// 订单中心

import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'

interface Order {
  id: string
  product_title: string
  status: string
  total?: number
  amount?: number
  currency: string
  created_at?: string
}

export function OrdersPage() {
  const { token } = useAuth()
  const { t, locale, currency, formatMoney } = useI18n()
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ orders: Order[] }>('/orders', {}, { token, locale, currency })
      setOrders(data.orders)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'failed')
    }
  }, [token, locale, currency])

  useEffect(() => { load() }, [load])

  return (
    <div className="orders-page">
      <header className="page-header">
        <h1>{t('orders.title')}</h1>
        <button type="button" onClick={load}>↻</button>
      </header>
      {error && <p className="page-error">{error}</p>}
      {orders.length === 0 ? (
        <p className="page-empty">{t('orders.empty')}</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>{t('orders.status')}</th>
              <th>商品</th>
              <th>{t('orders.total')}</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <td><code>{o.id.slice(0, 8)}</code></td>
                <td><span className={`status-pill status-pill--${o.status}`}>{o.status}</span></td>
                <td>{o.product_title}</td>
                <td>{formatMoney(o.total ?? o.amount ?? 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
