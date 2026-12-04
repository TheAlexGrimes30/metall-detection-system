import '../../../styles/pages/history.css'
import { Link } from 'react-router-dom'
import { InspectionLink, inspectionIsSimulated, statuses } from '../../../entities/inspection'
import { dateLabel, timeLabel } from '../../../shared/lib/format'
import { PageHeader } from '../../../shared/ui/PageHeader'
import { Table } from '../../../shared/ui/Table'
import { useHistory } from '../model'

export function HistoryPage() {
  const { days, setDays, status, setStatus, filtered, recent, exportHistory } = useHistory()

  return <>
    <PageHeader title="История проверок">
      <button className="primary" disabled={!filtered.length} onClick={exportHistory}>Экспорт в CSV</button>
    </PageHeader>
    <section className="card history-table">
      <div className="card-heading">
        <h2>Архив инспекций</h2>
        <div className="actions">
          <label className="inline-field">Период
            <select aria-label="Период" value={days} onChange={event => setDays(event.target.value)}>
              <option value="0">За всё время</option><option value="7">7 дней</option><option value="30">30 дней</option>
            </select>
          </label>
          <label className="inline-field">Статус
            <select aria-label="Статус" value={status} onChange={event => setStatus(event.target.value)}>
              <option value="">Все статусы</option>
              {statuses.slice(2).map(value => <option key={value}>{value}</option>)}
            </select>
          </label>
        </div>
      </div>
      {filtered.length ? <Table headers={['ID', 'Дата', 'Изделие', 'Оператор', 'Статус', 'Дефекты']}>
        {filtered.map(item => <tr key={item.id}>
          <td><InspectionLink item={item} /></td><td>{dateLabel.format(new Date(item.createdAt))}</td>
          <td>{item.product}</td><td>{item.operator}</td><td>{item.status}</td><td>{item.defects?.length ?? '—'}</td>
        </tr>)}
      </Table> : <p className="muted empty-message">Нет проверок по выбранным фильтрам.</p>}
    </section>
    <section className="card history-summary">
      <div>
        <h2>Последние отчёты</h2>
        {!recent.length && <p className="muted">Нет сформированных отчётов.</p>}
        <ul className="list">{recent.map(item => <li key={item.id}>
          <Link to={'/history/' + item.id + '/report'}>#{item.id} · Отчёт PDF</Link>
        </li>)}</ul>
      </div>
      <div>
        <h2>Журнал событий</h2>
        {!recent.length && <p className="muted">Событий пока нет.</p>}
        <ul className="list">{recent.map(item => <li key={item.id}>
          {timeLabel.format(new Date(item.completedAt!))} · Демоанализ #{item.id} завершён
        </li>)}</ul>
      </div>
    </section>
  </>
}
