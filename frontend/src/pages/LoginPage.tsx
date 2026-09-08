// 登录页：dev 模式 JWT 签发

import { FormEvent, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'

export function LoginPage() {
  const { login, isAuthenticated } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [userId, setUserId] = useState('default')
  const [tenantId, setTenantId] = useState('default')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  if (isAuthenticated) return <Navigate to="/chat" replace />

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      await login(userId, tenantId)
      navigate('/chat')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={onSubmit}>
        <h1>{t('login.title')}</h1>
        <p className="login-card__hint">{t('login.hint')}</p>
        <label>
          {t('login.userId')}
          <input value={userId} onChange={(e) => setUserId(e.target.value)} />
        </label>
        <label>
          {t('login.tenantId')}
          <input value={tenantId} onChange={(e) => setTenantId(e.target.value)} />
        </label>
        {error && <p className="login-card__error">{error}</p>}
        <button type="submit" disabled={loading}>{t('login.submit')}</button>
      </form>
    </div>
  )
}
