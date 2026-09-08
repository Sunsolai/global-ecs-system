// 购物车页

import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'

interface CartLine {
  product_id: string
  title: string
  quantity: number
  unit_price: number
  line_total: number
}

interface CartData {
  lines: CartLine[]
  subtotal: number
  item_count: number
}

export function CartPage() {
  const { token } = useAuth()
  const { t, locale, currency, formatMoney } = useI18n()
  const [cart, setCart] = useState<CartData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const opts = { token, locale, currency }

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<CartData>('/cart', {}, opts)
      setCart(data)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'failed')
    }
  }, [token, locale, currency])

  useEffect(() => { load() }, [load])

  const remove = async (productId: string) => {
    setBusy(true)
    try {
      const data = await apiFetch<CartData>(`/cart/items/${productId}`, { method: 'DELETE' }, opts)
      setCart(data)
    } finally {
      setBusy(false)
    }
  }

  const clear = async () => {
    setBusy(true)
    try {
      const data = await apiFetch<CartData>('/cart', { method: 'DELETE' }, opts)
      setCart(data)
    } finally {
      setBusy(false)
    }
  }

  const checkout = async () => {
    setBusy(true)
    try {
      await apiFetch('/cart/checkout', {
        method: 'POST',
        body: JSON.stringify({ idempotency_key: crypto.randomUUID() }),
      }, opts)
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'checkout failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cart-page">
      <header className="page-header">
        <h1>{t('cart.title')}</h1>
        <div className="page-header__actions">
          <button type="button" onClick={clear} disabled={busy}>{t('cart.clear')}</button>
          <button type="button" className="btn-primary" onClick={checkout} disabled={busy || !cart?.lines.length}>
            {t('cart.checkout')}
          </button>
        </div>
      </header>
      {error && <p className="page-error">{error}</p>}
      {!cart || cart.lines.length === 0 ? (
        <p className="page-empty">{t('cart.empty')}</p>
      ) : (
        <>
          <ul className="cart-list">
            {cart.lines.map((line) => (
              <li key={line.product_id} className="cart-line">
                <div>
                  <strong>{line.title}</strong>
                  <span>× {line.quantity}</span>
                </div>
                <div className="cart-line__right">
                  <span>{formatMoney(line.line_total)}</span>
                  <button type="button" onClick={() => remove(line.product_id)} disabled={busy}>
                    {t('cart.remove')}
                  </button>
                </div>
              </li>
            ))}
          </ul>
          <p className="cart-subtotal">{t('cart.subtotal')}: {formatMoney(cart.subtotal)}</p>
        </>
      )}
    </div>
  )
}
