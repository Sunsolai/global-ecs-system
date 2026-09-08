// HTTP API 客户端：统一鉴权、i18n 头与 URL 拼接

const API_BASE = import.meta.env.VITE_API_BASE || '/api'

export interface ApiOptions {
  token?: string | null
  locale?: string
  currency?: string
  shippingCountry?: string
}

export function apiUrl(path: string): string {
  const base = API_BASE.replace(/\/$/, '')
  return `${base}${path.startsWith('/') ? path : `/${path}`}`
}

export function authHeaders(opts: ApiOptions = {}): HeadersInit {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (opts.token) headers.Authorization = `Bearer ${opts.token}`
  if (opts.locale) headers['X-Locale'] = opts.locale
  if (opts.currency) headers['X-Currency'] = opts.currency
  if (opts.shippingCountry) headers['X-Shipping-Country'] = opts.shippingCountry
  return headers
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  opts: ApiOptions = {},
): Promise<T> {
  const res = await fetch(apiUrl(path), {
    ...init,
    headers: { ...authHeaders(opts), ...(init.headers as Record<string, string> | undefined) },
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(body || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export function wsUrl(sessionId: string, token?: string | null): string {
  const base = API_BASE.replace(/\/$/, '')
  const qs = token ? `?token=${encodeURIComponent(token)}` : ''
  if (base.startsWith('http')) {
    const url = new URL(base)
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
    url.pathname = `/ws/${sessionId}`
    url.search = token ? `token=${encodeURIComponent(token)}` : ''
    return url.toString()
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws/${sessionId}${qs}`
}
