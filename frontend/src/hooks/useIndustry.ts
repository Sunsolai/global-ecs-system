// 从 react 导入副作用与本地 state
import { useEffect, useState } from 'react'
// 行业 UI 类型
import type { IndustryUi } from '../types/industry'

// 默认兜底 UI（后端未就绪时使用）
const FALLBACK: IndustryUi = {
  industry_id: 'travel_gear',
  display_name: '旅行装备',
  brand_name: 'Globex',
  welcome_title: 'Globex CommerceConcierge',
  welcome_message: '跨境电商智能导购 — 搜索商品、比价、下单，一句话搞定。',
  assistant_avatar: 'G',
  quick_questions: [
    '帮我找 300 元以内抗摔旅行装备',
    '推荐钛合金户外餐具',
    '查一下我的订单状态',
  ],
}

// 从后端加载当前行业 UI 配置
export function useIndustry() {
  const [ui, setUi] = useState<IndustryUi>(FALLBACK)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/industry/ui')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((data: IndustryUi) => setUi({ ...FALLBACK, ...data }))
      .catch(() => setUi(FALLBACK))
      .finally(() => setLoading(false))
  }, [])

  return { ui, loading }
}
