// 导入商品卡片数据类型
import type { ProductCardData } from '../types/agui'

// 单个 ProductCard 组件的 props
interface ProductCardProps {
  product: ProductCardData // 要展示的商品数据
}

// 各电商平台对应的主题色映射
const PLATFORM_COLORS: Record<string, string> = {
  amazon: '#ff9900', // 亚马逊橙色
  shopee: '#ee4d2d', // Shopee 红色
  temu: '#fb7701', // Temu 橙色
}

// 单张商品卡片 UI
export function ProductCard({ product }: ProductCardProps) {
  // 根据平台名取颜色，未知平台则用 CSS 变量 --accent
  const platformColor = PLATFORM_COLORS[product.platform?.toLowerCase() ?? ''] ?? 'var(--accent)'

  return (
    // 商品卡片语义化容器
    <article className="product-card">
      {/* 卡片头部：平台徽章与评分 */}
      <header className="product-card__header">
        {/* 平台名称徽章，背景色随平台变化 */}
        <span className="product-card__platform" style={{ backgroundColor: platformColor }}>
          {product.platform ?? 'globex'} {/* 无平台时默认 globex */}
        </span>
        {/* 有评分时显示星级与数值 */}
        {product.rating != null && (
          <span className="product-card__rating">★ {product.rating.toFixed(1)}</span>
        )}
      </header>
      {/* 商品标题 */}
      <h4 className="product-card__title">{product.title}</h4>
      {/* 有描述时渲染描述段落 */}
      {product.description && <p className="product-card__desc">{product.description}</p>}
      {/* 价格与材质等元信息 */}
      <div className="product-card__meta">
        {/* 价格：CNY 或无货币时显示 ¥，否则显示货币代码 */}
        <span className="product-card__price">
          {product.currency === 'CNY' || !product.currency ? '¥' : product.currency}
          {product.price.toFixed(0)} {/* 价格取整显示 */}
        </span>
        {/* 有材质列表时用 · 连接展示 */}
        {product.materials && product.materials.length > 0 && (
          <span className="product-card__material">{product.materials.join(' · ')}</span>
        )}
      </div>
      {/* 有标签时渲染标签列表 */}
      {product.tags && product.tags.length > 0 && (
        <div className="product-card__tags">
          {product.tags.map((tag) => (
            // 每个标签一个 span，key 为标签文本
            <span key={tag} className="product-card__tag">
              {tag}
            </span>
          ))}
        </div>
      )}
    </article>
  )
}

// ProductCardGrid 组件的 props：多张卡片
interface ProductCardGridProps {
  cards: ProductCardData[] // 商品卡片数组
}

// 商品卡片网格布局，横向/网格排列多张 ProductCard
export function ProductCardGrid({ cards }: ProductCardGridProps) {
  if (!cards.length) return null // 空数组不渲染任何内容
  return (
    // 网格容器
    <div className="product-grid">
      {cards.map((p) => (
        // 优先用 id 作 key，否则用 title
        <ProductCard key={p.id ?? p.title} product={p} />
      ))}
    </div>
  )
}
