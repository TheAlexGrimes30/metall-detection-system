import { useCallback, useEffect, useState } from 'react'
import { demoUser, getProfile, readSession, tokenExpiry, writeSession } from '../entities/session'
import type { Session, User } from '../entities/session'
import { ApiError } from '../shared/api/http'

export function useSession() {
  const [session, setSession] = useState(readSession)
  const [user, setUser] = useState<User | null>(() => session?.mode === 'demo' ? demoUser : null)
  const [message, setMessage] = useState('')
  const [restoreError, setRestoreError] = useState('')
  const [restoreAttempt, setRestoreAttempt] = useState(0)
  const token = session?.mode === 'api' ? session.token : null

  useEffect(() => {
    if (!token || user) return
    const controller = new AbortController()
    getProfile(token, controller.signal).then(setUser).catch((error: unknown) => {
      if (controller.signal.aborted) return
      if (error instanceof ApiError && error.status === 401) {
        writeSession(null)
        setSession(null)
        setMessage('Сессия недействительна. Войдите снова.')
      } else {
        setRestoreError(error instanceof Error ? error.message : 'Не удалось восстановить сессию.')
      }
    })
    return () => controller.abort()
  }, [token, user, restoreAttempt])

  useEffect(() => {
    if (!token) return
    const expiry = tokenExpiry(token)
    if (expiry === null) return
    const timer = window.setTimeout(() => {
      writeSession(null)
      setSession(null)
      setUser(null)
      setMessage('Срок действия сессии истёк. Войдите снова.')
    }, Math.max(0, expiry - Date.now()))
    return () => window.clearTimeout(timer)
  }, [token])

  function start(nextSession: Session, nextUser: User) {
    writeSession(nextSession)
    setMessage('')
    setRestoreError('')
    setSession(nextSession)
    setUser(nextUser)
  }

  const end = useCallback((reason = '') => {
    writeSession(null)
    setSession(null)
    setUser(null)
    setMessage(reason)
    setRestoreError('')
  }, [])
  const unauthorized = useCallback(() => end('Сессия недействительна. Войдите снова.'), [end])
  return { session, user, message, restoreError, setRestoreError, setRestoreAttempt, start, end, unauthorized }
}
