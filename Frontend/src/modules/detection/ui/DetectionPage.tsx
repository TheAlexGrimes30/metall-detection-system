import '../../../styles/pages/inspections.css'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import type { InspectionApi, InspectionResult, InspectionStatus } from '../../../entities/inspection'
import { ApiError } from '../../../shared/api/http'
import { dateLabel, numberLabel, timeLabel } from '../../../shared/lib/format'

const pollInterval = 2_000

export function DetectionPage({ id, api }: { id: string; api: InspectionApi }) {
  const [status, setStatus] = useState<InspectionStatus | null>(null)
  const [result, setResult] = useState<InspectionResult | null>(null)
  const [imageUrl, setImageUrl] = useState('')
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    let timer: number | undefined
    let objectUrl: string | undefined

    async function refresh() {
      let readingStatus = true
      try {
        const { status: current } = await api.status(id, signal)
        if (signal.aborted) return
        readingStatus = false
        setStatus(current)
        setError('')

        if (current === 'Ожидание' || current === 'В работе') {
          timer = window.setTimeout(refresh, pollInterval)
        } else if (current === 'Завершено') {
          const data = await api.result(id, signal)
          if (signal.aborted) return
          if (data.image_out_id) {
            const image = await api.image(data.image_out_id, signal)
            if (signal.aborted) return
            objectUrl = URL.createObjectURL(image)
            setImageUrl(objectUrl)
          }
          setResult(data)
        }
      } catch (reason) {
        if (signal.aborted) return
        if (readingStatus && reason instanceof ApiError) {
          setNotFound(reason.status === 404)
          if (reason.status === 0 || reason.status >= 500) {
            timer = window.setTimeout(refresh, pollInterval)
          }
        }
        setError(reason instanceof Error ? reason.message : 'Не удалось загрузить инспекцию.')
      }
    }

    void refresh()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [id, api, attempt])

  const completed = result ? new Date(result.completed_at) : null

  return <>
    <header className="page-header">
      <h1>Инспекция № {id}</h1>
      <Link className="secondary" to="/inspections">К списку инспекций</Link>
    </header>
    <section className="card inspection-result" aria-label="Результат инспекции">
      {status && <p role="status">Статус <span className="pill">{status}</span></p>}
      {!status && !error && <p role="status">Загрузка инспекции…</p>}
      {status === 'Ошибка' && <p className="error-text" role="alert">Обработка изображения завершилась ошибкой.</p>}
      {error && <>
        <p className="error-text" role="alert">{error}</p>
        {!notFound && <button className="secondary" onClick={() => {
          setError('')
          setAttempt(previous => previous + 1)
        }}>Повторить</button>}
      </>}
      {status === 'Завершено' && !result && !error && <p role="status">Загрузка результата…</p>}
      {result && <>
        {completed && <p className="muted">Завершена {dateLabel.format(completed)} в {timeLabel.format(completed)}</p>}
        {imageUrl ? <img className="inspection-image" src={imageUrl} alt="Результат инспекции с рамками дефектов" />
          : <p>Изображение результата недоступно.</p>}
        {result.defects.length > 0 ? <section>
          <h2>Дефекты ({result.defects.length})</h2>
          <ul>{result.defects.map((defect, index) => <li key={index}>
            {defect.type} · {numberLabel.format(defect.confidence * 100)}%
          </li>)}</ul>
        </section> : <p>Дефекты не обнаружены.</p>}
      </>}
    </section>
  </>
}
