// 从 react 包导入 StrictMode，用于在开发模式下检测潜在问题
import { StrictMode } from 'react'
// 从 react-dom/client 导入 createRoot，用于在 React 18+ 中挂载根组件
import { createRoot } from 'react-dom/client'
// 导入根应用组件 App
import App from './App'
// 导入全局样式表
import './index.css'

// 获取 id 为 root 的 DOM 元素并创建 React 根，渲染应用（! 断言元素非空）
createRoot(document.getElementById('root')!).render(
  // 使用 StrictMode 包裹，启用额外的开发检查
  <StrictMode>
    {/* 渲染主应用组件 */}
    <App />
  </StrictMode>,
)
