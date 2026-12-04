import { Link } from 'react-router-dom'
import { DefectDetails, inspectionIsSimulated } from '../../../entities/inspection'
import type { Inspection } from '../../../entities/inspection'
import { dateLabel } from '../../../shared/lib/format'
import { PageHeader } from '../../../shared/ui/PageHeader'

export function Report({ item }: { item: Inspection }) {
  return <>
    <PageHeader title={'Отчёт · #' + item.id}><Link to="/history" className="secondary">К истории проверок</Link></PageHeader>
    <article className="card report">
      <h2>{item.product}</h2>
      <dl>
        <div><dt>Дата</dt><dd>{dateLabel.format(new Date(item.createdAt))}</dd></div>
        <div><dt>Линия</dt><dd>{item.line ?? '?'}</dd></div>
        <div><dt>Оператор</dt><dd>{item.operator}</dd></div>
        <div><dt>Статус</dt><dd>{item.status}</dd></div>
      </dl>
      <h2>Результаты демоанализа</h2>
      {item.defects ? <DefectDetails defects={item.defects} unit={item.boxUnit} /> : <p className="muted">Результаты ещё недоступны.</p>}
    </article>
    <button className="primary print-button" onClick={() => window.print()}>Печать / Сохранить PDF</button>
  </>
}
