// 根应用：路由、鉴权、i18n 与错误边界

import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { ErrorBoundary } from './components/ErrorBoundary'
import { RequireAuth } from './components/RequireAuth'
import { AuthProvider } from './contexts/AuthContext'
import { I18nProvider } from './contexts/I18nContext'
import { AssessmentPage } from './pages/AssessmentPage'
import { CartPage } from './pages/CartPage'
import { ChatPage } from './pages/ChatPage'
import { ConsolePage } from './pages/ConsolePage'
import { CreativePage } from './pages/CreativePage'
import { DataPage } from './pages/DataPage'
import { EvalPage } from './pages/EvalPage'
import { FinetunePage } from './pages/FinetunePage'
import { KnowledgePage } from './pages/KnowledgePage'
import { LoginPage } from './pages/LoginPage'
import { OrdersPage } from './pages/OrdersPage'
import { SddPage } from './pages/SddPage'
import { VideoPage } from './pages/VideoPage'

export default function App() {
  return (
    <ErrorBoundary>
      <I18nProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route element={<RequireAuth />}>
                <Route element={<AppShell />}>
                  <Route index element={<Navigate to="/chat" replace />} />
                  <Route path="chat" element={<ChatPage />} />
                  <Route path="console" element={<ConsolePage />} />
                  <Route path="console/eval" element={<EvalPage />} />
                  <Route path="orders" element={<OrdersPage />} />
                  <Route path="cart" element={<CartPage />} />
                  <Route path="data" element={<DataPage />} />
                  <Route path="knowledge" element={<KnowledgePage />} />
                  <Route path="creative" element={<CreativePage />} />
                  <Route path="assessment" element={<AssessmentPage />} />
                  <Route path="video" element={<VideoPage />} />
                  <Route path="finetune" element={<FinetunePage />} />
                  <Route path="sdd" element={<SddPage />} />
                </Route>
              </Route>
              <Route path="*" element={<Navigate to="/chat" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </I18nProvider>
    </ErrorBoundary>
  )
}
