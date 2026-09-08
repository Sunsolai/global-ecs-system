// i18n 上下文：语言与币种

import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import { formatMoney, t, type Currency, type Locale } from '../i18n/messages'

interface I18nState {
  locale: Locale
  currency: Currency
  setLocale: (l: Locale) => void
  setCurrency: (c: Currency) => void
  t: (key: string) => string
  formatMoney: (amount: number) => string
}

const I18nContext = createContext<I18nState | null>(null)

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(() =>
    (localStorage.getItem('globex_locale') as Locale) || 'zh-CN',
  )
  const [currency, setCurrencyState] = useState<Currency>(() =>
    (localStorage.getItem('globex_currency') as Currency) || 'CNY',
  )

  const setCurrency = (c: Currency) => {
    localStorage.setItem('globex_currency', c)
    setCurrencyState(c)
  }

  const setLocalePersist = (l: Locale) => {
    localStorage.setItem('globex_locale', l)
    setLocale(l)
  }

  const value = useMemo<I18nState>(
    () => ({
      locale,
      currency,
      setLocale: setLocalePersist,
      setCurrency,
      t: (key) => t(locale, key),
      formatMoney: (amount) => formatMoney(amount, currency, locale),
    }),
    [locale, currency],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n(): I18nState {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
