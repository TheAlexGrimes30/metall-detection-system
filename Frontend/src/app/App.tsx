import '../styles/layout.css'
import { lazy, Suspense, useState } from 'react'
import type { ReactNode } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation, useParams } from 'react-router-dom'
import { InspectionProvider, useInspections } from '../entities/inspection'
import type { Inspection } from '../entities/inspection'
import type { Session, User } from '../entities/session'
import { DetectionPage } from '../modules/detection'
import { HistoryPage, Report } from '../modules/history'
import { InspectionsPage } from '../modules/inspections'
import { LoginPage } from '../modules/login'
import { ProfilePage } from '../modules/profile'
import { Brand } from '../shared/ui/Brand'
import { useSession } from './useSession'

const Analytics = lazy(() => import('../modules/analytics'))

function InspectionData({ children }: { children: ReactNode }) {
  const { pending, error, retry } = useInspections()
  if (pending) return <p className="card" role="status">Загрузка инспекций…</p>
  if (error) return <section className="card">
    <p className="error-text" role="alert">{error}</p>
    <button className="secondary" onClick={retry}>Повторить</button>
  </section>
  return children
}

function InspectionRoute({ children }: { children: (item: Inspection) => ReactNode }) {
  const { id } = useParams()
  const { items } = useInspections()
  const item = items.find(inspection => inspection.id === id)
  return <InspectionData>{item ? children(item) : <section className="card">
    <h1>Инспекция не найдена</h1>
    <NavLink to="/inspections">Перейти к списку инспекций</NavLink>
  </section>}</InspectionData>
}

function Workspace({ user, mode, onLogout }: { user: User; mode: Session['mode']; onLogout: () => void }) {
  const { pathname } = useLocation()
  return <div className="workspace">
    <aside className="sidebar">
      <Brand />
      <nav aria-label="Основная навигация">
        <NavLink to="/inspections" className={({ isActive }) => isActive || pathname.startsWith('/detection/') ? 'active' : undefined}>Инспекции</NavLink>
        <NavLink to="/analytics">Аналитика</NavLink>
        <NavLink to="/history">История проверок</NavLink>
        <NavLink to="/profile">Личный кабинет</NavLink>
      </nav>
      <p className="demo-notice">{mode === 'demo' ? 'Демонстрационные данные инспекций' : 'Демонстрационная детекция'}</p>
    </aside>
    <main className="workspace-main">
      <Routes>
        <Route path="/inspections" element={<InspectionData><InspectionsPage /></InspectionData>} />
        <Route path="/detection/:id" element={<InspectionRoute>{item => <DetectionPage key={item.id} item={item} />}</InspectionRoute>} />
        <Route path="/analytics" element={<InspectionData><Suspense fallback={<p role="status">Загрузка аналитики…</p>}><Analytics /></Suspense></InspectionData>} />
        <Route path="/history" element={<InspectionData><HistoryPage /></InspectionData>} />
        <Route path="/history/:id/report" element={<InspectionRoute>{item => <Report item={item} />}</InspectionRoute>} />
        <Route path="/profile" element={<ProfilePage user={user} mode={mode} onLogout={onLogout} />} />
        <Route path="*" element={<Navigate to="/inspections" replace />} />
      </Routes>
    </main>
  </div>
}

export function App() {
  const { session, user, message, restoreError, setRestoreError, setRestoreAttempt, start, end, unauthorized } = useSession()
  const location = useLocation()
  const [signedOut, setSignedOut] = useState(false)

  function logout() {
    setSignedOut(true)
    end()
  }

  if (session?.mode === 'api' && !user) {
    if (!restoreError) return <p className="loading-screen" role="status">Проверяем сессию…</p>
    return <main className="loading-screen restore-session">
      <p className="error-text" role="alert">{restoreError}</p>
      <div className="actions">
        <button className="primary" onClick={() => {
          setRestoreError('')
          setRestoreAttempt(attempt => attempt + 1)
        }}>Повторить</button>
        <button className="secondary" onClick={logout}>Вернуться ко входу</button>
      </div>
    </main>
  }
  if (!session || !user) {
    if (location.pathname !== '/login') {
      return <Navigate to="/login" replace state={signedOut ? null : { from: location.pathname + location.search }} />
    }
    return <LoginPage onLogin={(nextSession, nextUser) => {
      setSignedOut(false)
      start(nextSession, nextUser)
    }} message={message} />
  }
  if (location.pathname === '/login') return <Navigate to={location.state?.from ?? '/inspections'} replace />
  return <InspectionProvider key={session.mode + user.id} session={session} user={user} onUnauthorized={unauthorized}>
    <Workspace user={user} mode={session.mode} onLogout={logout} />
  </InspectionProvider>
}
