import '../../../styles/pages/profile.css'
import type { Session, User } from '../../../entities/session'
import { PageHeader } from '../../../shared/ui/PageHeader'
import { profileModeLabel } from '../model'

export function ProfilePage({ user, mode, onLogout }: { user: User; mode: Session['mode']; onLogout: () => void }) {
  return <>
    <PageHeader title="Личный кабинет" />
    <section className="card profile-card">
      <h2>Профиль пользователя</h2>
      <dl>
        <div><dt>Имя</dt><dd>{user.name}</dd></div>
        <div><dt>Режим входа</dt><dd>{mode === 'demo' ? 'Демонстрационный' : 'Корпоративная учётная запись'}</dd></div>
      </dl>
      <button className="secondary" onClick={onLogout}>Выйти из системы</button>
    </section>
  </>
}
