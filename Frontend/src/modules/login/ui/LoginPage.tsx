import '../../../styles/pages/login.css'
import { Brand } from '../../../shared/ui/Brand'
import type { Session, User } from '../../../entities/session'
import { useLogin } from '../model'

export function LoginPage({ onLogin, message }: { onLogin: (session: Session, user: User) => void; message: string }) {
  const { busy, error, submit } = useLogin(onLogin)

  return <main className="login-layout">
    <section className="login-intro" aria-label="NovoForge AI">
      <Brand eyebrow="SYSTEM / INDUSTRIAL AI" />
      <div className="login-intro-card">
        <h1>Контроль качества металлопроката</h1>
      </div>
    </section>
    <section className="login-side">
      <form className="login-card" onSubmit={submit}>
        <h2>Вход в систему</h2>
        <p className="muted">Используйте учётные данные, выданные администратором вашего предприятия.</p>
        <label>Корпоративная почта или логин
          <input name="username" placeholder="name@company.ru" autoComplete="username" required />
        </label>
        <label>Пароль
          <input name="password" type="password" placeholder="••••••••••" autoComplete="current-password" required />
        </label>
        {(error || message) && <p className="error-text" role="alert">{error || message}</p>}
        <button type="submit" className="primary" disabled={busy}>{busy ? 'Вход…' : 'Войти в систему'}</button>
      </form>
    </section>
  </main>
}
