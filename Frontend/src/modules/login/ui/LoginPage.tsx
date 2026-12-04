import '../../../styles/pages/login.css'
import { Brand } from '../../../shared/ui/Brand'
import type { Session, User } from '../../../entities/session'
import { useLogin } from '../model'

export function LoginPage({ onLogin, message }: { onLogin: (session: Session, user: User) => void; message: string }) {
  const { busy, error, submit, enterDemo } = useLogin(onLogin)

  return <main className="login-layout">
    <section className="login-intro" aria-label="NovoForge AI">
      <Brand eyebrow="SYSTEM / INDUSTRIAL AI" />
      <div className="login-intro-card">
        <p className="eyebrow">УМНАЯ ИНСПЕКЦИЯ</p>
        <h1>Контроль качества металлопроката</h1>
        <p>Обнаружение дефектов, история проверок и аналитика в единой системе.</p>
        <div className="login-sample" aria-hidden="true">
          <span className="login-box defect-red">Трещина · 0.97</span>
          <span className="login-box defect-green">Царапина · 0.92</span>
        </div>
      </div>
      <p className="login-platform">Защищённая корпоративная платформа</p>
      <p className="login-copyright">© {new Date().getFullYear()} Metall Detection System</p>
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
        <div className="login-access">
          <strong>Доступ предоставляется администратором</strong>
          <p>Обратитесь к администратору предприятия, чтобы получить или восстановить доступ.</p>
        </div>
        <button type="button" className="secondary" disabled={busy} onClick={enterDemo}>
          Войти в деморежим
        </button>
      </form>
    </section>
  </main>
}
