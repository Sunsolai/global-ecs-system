// 从 vite 导入 defineConfig，用于提供类型安全的配置对象
import { defineConfig } from 'vite'
// 导入 React 插件，支持 JSX/TSX 与 Fast Refresh
import react from '@vitejs/plugin-react'

// 导出 Vite 默认配置
export default defineConfig({
  // 启用的 Vite 插件列表
  plugins: [react()],
  // 开发服务器相关配置
  server: {
    // 本地开发服务器监听端口
    port: 5173,
    // 反向代理规则，将前端请求转发到后端
    proxy: {
      // 将以 /api 开头的 HTTP 请求代理到后端
      '/api': {
        // 后端 HTTP 服务地址
        target: 'http://localhost:8000',
        // 修改请求头 Origin 为目标地址，避免跨域问题
        changeOrigin: true,
        // 重写路径：去掉 /api 前缀再转发给后端
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      // 将以 /ws 开头的 WebSocket 请求代理到后端
      '/ws': {
        // 后端 WebSocket 服务地址
        target: 'ws://localhost:8000',
        // 启用 WebSocket 代理
        ws: true,
        // 重写路径：保持 /ws 前缀转发
        rewrite: (path) => path.replace(/^\/ws/, '/ws'),
      },
    },
  },
})
