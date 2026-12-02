// 应用壳：侧边导航 + i18n/鉴权控件

import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { useIndustry } from '../hooks/useIndustry'

export function AppShell() {
  const { ui } = useIndustry()
  const { userId, tenantId, logout, isAuthenticated } = useAuth()
  const { locale, currency, setLocale, setCurrency, t } = useI18n()

  const nav = [
    { to: '/chat', label: t('nav.chat') },
    { to: '/console', label: t('nav.console') },
    { to: '/console/eval', label: t('nav.eval') },
    { to: '/orders', label: t('nav.orders') },
    { to: '/cart', label: t('nav.cart') },
    { to: '/data', label: t('nav.data') },
    { to: '/knowledge', label: t('nav.knowledge') },
    { to: '/creative', label: t('nav.creative') },
    { to: '/assessment', label: t('nav.assessment') },
    { to: '/video', label: t('nav.video') },
    { to: '/finetune', label: t('nav.finetune') },
    { to: '/sdd', label: t('nav.sdd') },
  ]

  return (
    <div className="platform-shell">
      <aside className="platform-nav">
        <div className="platform-nav__brand">
          <span className="platform-nav__logo">{ui.brand_name}</span>
          <span className="platform-nav__badge">v3.0</span>
        </div>
        <nav className="platform-nav__links">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `platform-nav__link${isActive ? ' platform-nav__link--active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="platform-nav__meta">
          <label className="platform-nav__field">
            <span>{t('lang.zh')}/{t('lang.en')}</span>
            <select value={locale} onChange={(e) => setLocale(e.target.value as 'zh-CN' | 'en-US')}>
              <option value="zh-CN">中文</option>
              <option value="en-US">English</option>
            </select>
          </label>
          <label className="platform-nav__field">
            <span>CNY/USD</span>
            <select value={currency} onChange={(e) => setCurrency(e.target.value as 'CNY' | 'USD')}>
              <option value="CNY">{t('currency.cny')}</option>
              <option value="USD">{t('currency.usd')}</option>
            </select>
          </label>
          {isAuthenticated && (
            <>
              <p className="platform-nav__user">{userId} @ {tenantId}</p>
              <button type="button" className="platform-nav__logout" onClick={logout}>
                {t('nav.logout')}
              </button>
            </>
          )}
        </div>
      </aside>
      <div className="platform-main">
        <Outlet />
      </div>
    </div>
  )
}
