import '../../../styles/pages/inspections.css'
import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { lines, defectTone, useInspectionImage, InspectionLink } from '../../../entities/inspection'
import type { Inspection } from '../../../entities/inspection'
import { PageHeader } from '../../../shared/ui/PageHeader'
import { Metrics } from '../../../shared/ui/Metrics'
import { UploadButton } from '../../../shared/ui/UploadButton'
import { Table } from '../../../shared/ui/Table'
import { useInspectionsPage } from '../model'

function NewInspection({ onCreate }: { onCreate: (product: string, line: string) => Promise<void> }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const data = new FormData(event.currentTarget)
    const product = String(data.get('product')).trim()
    if (!product) {
      setError('Введите название изделия.')
      return
    }
    setBusy(true)
    setError('')
    try {
      await onCreate(product, String(data.get('line')))
      dialog.current?.close()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Не удалось создать инспекцию.')
    } finally {
      setBusy(false)
    }
  }

  return <>
    <button className="primary" onClick={() => dialog.current?.showModal()}>+ Новая инспекция</button>
    <dialog ref={dialog} onCancel={event => { if (busy) event.preventDefault() }} onClose={() => {
      dialog.current?.querySelector('form')?.reset()
      setError('')
    }} aria-labelledby="create-title">
      <form className="dialog-form" onSubmit={submit}>
        <h2 id="create-title">Новая инспекция</h2>
        <label>Изделие <input name="product" placeholder="Например, стальной лист" required maxLength={100} /></label>
        <label>Линия <select name="line" aria-label="Линия">{lines.map(line => <option key={line}>{line}</option>)}</select></label>
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="actions">
          <button type="submit" className="primary" disabled={busy}>{busy ? 'Создаём…' : 'Создать инспекцию'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => dialog.current?.close()}>Отмена</button>
        </div>
      </form>
    </dialog>
  </>
}

function Thumbnail({ item }: { item: Inspection }) {
  const { image } = useInspectionImage(item)
  const type = item.defects?.[0]?.type
  return <Link className="thumbnail" to={'/detection/' + item.id}>
    {image && <img src={image.url} alt="" />}
    <span className={type ? 'pill defect-' + (defectTone[type] ?? 'blue') : 'pill'}>
      {type ?? (item.defects ? 'Без дефектов' : 'Ожидает анализа')}
    </span>
    <span className="thumbnail-id">#{item.id}</span>
  </Link>
}

export function InspectionsPage() {
  const { activeCount, current, recent, priority, metrics, createInspection, uploadImage } = useInspectionsPage()

  return <>
    <PageHeader title="Рабочие сессии" />
    <section className="card actions session-actions" aria-label="Действия с инспекциями">
      <NewInspection onCreate={createInspection} />
      <UploadButton onUpload={uploadImage} />
      <span className="pill">{activeCount} активных</span>
    </section>
    <Metrics values={metrics} />
    <section className="card session-grid">
      <div>
        <h2>Текущие инспекции</h2>
        {current.length > 0 ? <Table headers={['Сессия', 'Изделие', 'Линия', 'Статус']}>
          {current.map(item => <tr key={item.id}>
              <td><InspectionLink item={item} /></td><td>{item.product}</td><td>{item.line ?? '—'}</td><td>{item.status}</td>
            </tr>)}
        </Table> : <p className="muted">Создайте первую инспекцию.</p>}
      </div>
      <div>
        <h2>Приоритетные проверки</h2>
        {!priority.length && <p className="muted">Нет приоритетных проверок.</p>}
        <ul className="list priority-list">
          {priority.map((item, index) => <li key={item.id}>
            <Link className={index === 0 ? 'defect-red' : 'defect-amber'} to={'/detection/' + item.id}>
              #{item.id} · {index === 0 ? 'Критические дефекты' : 'Проверить классификацию'}
            </Link>
          </li>)}
        </ul>
      </div>
    </section>
    <section className="card">
      <h2>Последние изображения</h2>
      {!recent.length && <p className="muted">Нет загруженных изображений.</p>}
      <div className="thumbnails">
        {recent.map(item => <Thumbnail key={item.id} item={item} />)}
      </div>
    </section>
  </>
}
