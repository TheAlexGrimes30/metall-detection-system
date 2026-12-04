import { useState } from 'react'
import type { FormEvent } from 'react'
import { demoUser, getProfile, login } from '../../entities/session'
import type { Session, User } from '../../entities/session'
import { ApiError } from '../../shared/api/http'

export function useLogin(onLogin: (session: Session, user: User) => void) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const data = new FormData(event.currentTarget)
    const name = String(data.get('username')).trim()
    if (!name) {
      setError('Введите корпоративную почту или логин.')
      return
    }

    setBusy(true)
    setError('')
    try {
      const token = await login(name, String(data.get('password')))
      onLogin({ mode: 'api', token }, await getProfile(token))
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 401
        ? 'Неверный логин или пароль.'
        : reason instanceof Error ? reason.message : 'Не удалось войти в систему.')
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, submit, enterDemo: () => onLogin({ mode: 'demo' }, demoUser) }
}
