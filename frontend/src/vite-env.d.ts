// 引用 Vite 客户端类型定义，使 import.meta.env 等具备类型提示
/// <reference types="vite/client" />

// 声明 Vite 环境变量的 TypeScript 接口
interface ImportMetaEnv {
  // 后端 API 基础地址，只读字符串类型
  readonly VITE_API_BASE: string
}

// 扩展 ImportMeta 接口，挂载 env 属性
interface ImportMeta {
  // env 对象包含所有以 VITE_ 前缀暴露的环境变量
  readonly env: ImportMetaEnv
}
