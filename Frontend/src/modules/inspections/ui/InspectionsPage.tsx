import '../../../styles/pages/inspections.css'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { Inspection, InspectionApi } from '../../../entities/inspection'
import { dateLabel, timeLabel } from '../../../shared/lib/format'

export function InspectionsPage({ api }: { api: InspectionApi }) {
  const [items, setItems] = useState<Inspection[] | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    api.list(controller.signal).then(result => {
      if (!controller.signal.aborted) setItems(result)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) {
        setError(reason instanceof Error ? reason.message : 'Не удалось загрузить список.')
      }
    })
    return () => controller.abort()
  }, [api, attempt])

  return <>
    <header className="page-header">
      <h1>Инспекции</h1>
      <Link to="/upload" className="primary">Новая инспекция</Link>
    </header>
    <section className="card">
      {error ? <>
        <p className="error-text" role="alert">{error}</p>
        <button className="secondary" onClick={() => {
          setError('')
          setAttempt(previous => previous + 1)
        }}>Повторить</button>
      </> : items === null ? <p role="status">Загрузка инспекций…</p>
        : items.length === 0 ? <p>Инспекций пока нет. Загрузите изображение, чтобы создать первую.</p>
          : <div className="table-scroll">
            <table aria-label="Список инспекций">
              <thead><tr>
                <th scope="col">Инспекция</th>
                <th scope="col">Статус</th>
                <th scope="col">Создана</th>
                <th scope="col">Оператор</th>
              </tr></thead>
              <tbody>{items.map(item => {
                const created = new Date(item.created_at)
                return <tr key={item.id}>
                  <td><Link className="table-link" to={String(item.id)}>№ {item.id}</Link></td>
                  <td><span className="pill">{item.status}</span></td>
                  <td><time dateTime={item.created_at}>{dateLabel.format(created)} {timeLabel.format(created)}</time></td>
                  <td>{item.operator}</td>
                </tr>
              })}</tbody>
            </table>
          </div>}
    </section>
  </>
}

export function UploadPage({ api }: { api: InspectionApi }) {
  const navigate = useNavigate()
  const request = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => () => request.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (request.current) return
    const file = new FormData(event.currentTarget).get('file')
    if (!(file instanceof File) || !file.size) {
      setError('Выберите непустое изображение.')
      return
    }

    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setError('')
    try {
      const { inspection_id } = await api.create(file, controller.signal)
      if (!controller.signal.aborted) navigate('/inspections/' + inspection_id, { replace: true })
    } catch (reason) {
      if (!controller.signal.aborted) {
        setError(reason instanceof Error ? reason.message : 'Не удалось загрузить изображение.')
      }
    } finally {
      request.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return <>
    <h1>Новая инспекция</h1>
    <form className="card inspection-upload" onSubmit={submit}>
      <label>Изображение (JPEG, PNG или BMP)
        <input type="file" name="file" accept=".jpg,.jpeg,.png,.bmp,image/jpeg,image/png,image/bmp" required disabled={busy} />
      </label>
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>{busy ? 'Загрузка…' : 'Создать инспекцию'}</button>
        <Link to="/inspections" className="secondary">К списку инспекций</Link>
      </div>
    </form>
  </>
}
