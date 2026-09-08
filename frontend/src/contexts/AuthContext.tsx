// 鉴权上下文：dev 令牌签发与持久化

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { apiFetch } from '../lib/api'

const TOKEN_KEY = 'globex_token'
const USER_KEY = 'globex_user_id'
const TENANT_KEY = 'globex_tenant_id'

export interface AuthState {
  token: string | null
  userId: string
  tenantId: string
  isAuthenticated: boolean
  login: (userId: string, tenantId: string) => Promise<void>
  logout: () => void
  setToken: (token: string, userId: string, tenantId: string) => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY))
  const [userId, setUserId] = useState(() => localStorage.getItem(USER_KEY) || 'default')
  const [tenantId, setTenantId] = useState(() => localStorage.getItem(TENANT_KEY) || 'default')

  const persist = useCallback((t: string, u: string, ten: string) => {
    localStorage.setItem(TOKEN_KEY, t)
    localStorage.setItem(USER_KEY, u)
    localStorage.setItem(TENANT_KEY, ten)
    setTokenState(t)
    setUserId(u)
    setTenantId(ten)
  }, [])

  const login = useCallback(async (uid: string, tid: string) => {
    const data = await apiFetch<{ access_token: string }>('/auth/token', {
      method: 'POST',
      body: JSON.stringify({ user_id: uid, tenant_id: tid, roles: ['user'] }),
    })
    persist(data.access_token, uid, tid)
  }, [persist])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setTokenState(null)
  }, [])

  const value = useMemo<AuthState>(
    () => ({
      token,
      userId,
      tenantId,
      isAuthenticated: Boolean(token),
      login,
      logout,
      setToken: persist,
    }),
    [token, userId, tenantId, login, logout, persist],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
