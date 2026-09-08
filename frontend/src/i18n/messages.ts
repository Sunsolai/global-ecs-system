// 多语言文案表

export type Locale = 'zh-CN' | 'en-US'

export type Currency = 'CNY' | 'USD'

export const messages: Record<Locale, Record<string, string>> = {
  'zh-CN': {
    'nav.chat': '智能导购',
    'nav.console': '统一控制台',
    'nav.orders': '订单中心',
    'nav.cart': '购物车',
    'nav.login': '登录',
    'nav.logout': '退出',
    'login.title': '登录 Globex 控制台',
    'login.userId': '用户 ID',
    'login.tenantId': '租户 ID',
    'login.submit': '获取开发令牌并进入',
    'login.hint': 'dev 模式自动签发 JWT，strict 模式需已有令牌',
    'console.title': '十项目统一控制台',
    'console.agents': '已注册 Agent',
    'console.contexts': '限界上下文',
    'console.quotas': '租户配额',
    'orders.title': '订单中心',
    'orders.empty': '暂无订单',
    'orders.status': '状态',
    'orders.total': '总额',
    'cart.title': '购物车',
    'cart.empty': '购物车为空',
    'cart.checkout': '结账',
    'cart.clear': '清空',
    'cart.remove': '移除',
    'cart.subtotal': '小计',
    'tool_trace.title': '工具调用轨迹',
    'tool_trace.empty': '本轮暂无工具调用',
    'error.boundary': '页面发生错误',
    'error.retry': '重试',
    'lang.zh': '中文',
    'lang.en': 'English',
    'currency.cny': '人民币 ¥',
    'currency.usd': '美元 $',
  },
  'en-US': {
    'nav.chat': 'Concierge',
    'nav.console': 'Console',
    'nav.orders': 'Orders',
    'nav.cart': 'Cart',
    'nav.login': 'Login',
    'nav.logout': 'Logout',
    'login.title': 'Sign in to Globex Console',
    'login.userId': 'User ID',
    'login.tenantId': 'Tenant ID',
    'login.submit': 'Issue dev token & enter',
    'login.hint': 'Dev mode issues JWT automatically',
    'console.title': 'Unified Platform Console',
    'console.agents': 'Registered Agents',
    'console.contexts': 'Bounded Contexts',
    'console.quotas': 'Tenant Quotas',
    'orders.title': 'Order Center',
    'orders.empty': 'No orders yet',
    'orders.status': 'Status',
    'orders.total': 'Total',
    'cart.title': 'Shopping Cart',
    'cart.empty': 'Your cart is empty',
    'cart.checkout': 'Checkout',
    'cart.clear': 'Clear',
    'cart.remove': 'Remove',
    'cart.subtotal': 'Subtotal',
    'tool_trace.title': 'Tool Trace',
    'tool_trace.empty': 'No tool calls this turn',
    'error.boundary': 'Something went wrong',
    'error.retry': 'Retry',
    'lang.zh': '中文',
    'lang.en': 'English',
    'currency.cny': 'CNY ¥',
    'currency.usd': 'USD $',
  },
}

// 简易汇率展示（与后端 mock 汇率一致量级）
const USD_RATE = 0.14

export function formatMoney(amount: number, currency: Currency, locale: Locale): string {
  const value = currency === 'USD' ? amount * USD_RATE : amount
  const code = currency === 'USD' ? 'USD' : 'CNY'
  return new Intl.NumberFormat(locale, { style: 'currency', currency: code }).format(value)
}

export function t(locale: Locale, key: string): string {
  return messages[locale][key] ?? key
}
