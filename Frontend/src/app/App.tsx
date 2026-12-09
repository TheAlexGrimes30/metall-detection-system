import '../styles/layout.css'
import { useMemo, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation, useParams } from 'react-router-dom'
import { inspectionApi } from '../entities/inspection'
import type { InspectionApi } from '../entities/inspection'
import type { User } from '../entities/session'
import { DetectionPage } from '../modules/detection'
import { InspectionsPage, UploadPage } from '../modules/inspections'
import { LoginPage } from '../modules/login'
import { Brand } from '../shared/ui/Brand'
import { useSession } from './useSession'

function InspectionRoute({ api }: { api: InspectionApi }) {
  const { id } = useParams()
  if (!id || !/^\d+$/.test(id)) return <section className="card">
    <h1>Инспекция не найдена</h1>
    <NavLink to="/inspections">К списку инспекций</NavLink>
  </section>
  return <DetectionPage key={id} id={id} api={api} />
}

function Workspace({ user, api, onLogout }: { user: User; api: InspectionApi; onLogout: () => void }) {
  return <div className="workspace">
    <aside className="sidebar">
      <Brand />
      <nav aria-label="Основная навигация">
        <NavLink to="/inspections">Инспекции</NavLink>
        <NavLink to="/upload">Новая инспекция</NavLink>
      </nav>
      <div className="workspace-account">
        <span>{user.name}</span>
        <button className="secondary" onClick={onLogout}>Выйти</button>
      </div>
    </aside>
    <main className="workspace-main">
      <Routes>
        <Route path="/inspections" element={<InspectionsPage api={api} />} />
        <Route path="/inspections/:id" element={<InspectionRoute api={api} />} />
        <Route path="/detection/:id" element={<InspectionRoute api={api} />} />
        <Route path="/upload" element={<UploadPage api={api} />} />
        <Route path="*" element={<Navigate to="/inspections" replace />} />
      </Routes>
    </main>
  </div>
}

export function App() {
  const { session, user, message, restoreError, setRestoreError, setRestoreAttempt, start, end, unauthorized } = useSession()
  const location = useLocation()
  const [signedOut, setSignedOut] = useState(false)
  const token = session?.token
  const api = useMemo(() => token ? inspectionApi(token, unauthorized) : null, [token, unauthorized])

  function logout() {
    setSignedOut(true)
    end()
  }

  if (session && !user) {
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
  if (!api || !user) {
    if (location.pathname !== '/login') {
      return <Navigate to="/login" replace state={signedOut ? null : { from: location.pathname + location.search }} />
    }
    return <LoginPage onLogin={(nextSession, nextUser) => {
      setSignedOut(false)
      start(nextSession, nextUser)
    }} message={message} />
  }
  if (location.pathname === '/login') return <Navigate to={location.state?.from ?? '/inspections'} replace />
  return <Workspace user={user} api={api} onLogout={logout} />
}
