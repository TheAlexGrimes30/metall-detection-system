import '../../../styles/pages/detection.css'
import { Link } from 'react-router-dom'
import { DefectDetails, defectTone, inspectionIsSimulated } from '../../../entities/inspection'
import type { Defect, Inspection } from '../../../entities/inspection'
import { numberLabel, timeLabel } from '../../../shared/lib/format'
import { PageHeader } from '../../../shared/ui/PageHeader'
import { UploadButton } from '../../../shared/ui/UploadButton'
import { useDetection } from '../model'

function DefectSummary({ defects }: { defects?: Defect[] | null }) {
  if (!defects) return <p className="muted">Результаты появятся после анализа.</p>
  if (!defects.length) return <p className="muted">Дефекты не обнаружены.</p>
  return <ul className="list detection-summary">
    {[...new Set(defects.map(defect => defect.type))].map(type => {
      const matching = defects.filter(defect => defect.type === type)
      return matching.length > 0 && <li key={type}>
        <strong>{type}</strong> <span className="muted">{matching.length} шт. / {numberLabel.format(Math.max(...matching.map(defect => defect.confidence)))}</span>
      </li>
    })}
  </ul>
}

export function DetectionPage({ item }: { item: Inspection }) {
  const { busy, uploading, error, preview, run, uploadImage, exportDetections } = useDetection(item)
  const { image } = preview
  const { defects } = item
  const missingDemoPreview = item.imageName && !item.imageId && !image && Number(item.id.slice(2)) > 815
  const legacyImage = item.completedAt && !item.imageName
  const completedLabel = inspectionIsSimulated(item) ? 'Демоанализ завершён' : 'Анализ завершён'
  const imageShape = image ? { aspectRatio: image.width / image.height, maxWidth: 460 * image.width / image.height } : undefined

  return <>
    <PageHeader title="Детекция дефектов"><Link to="/inspections" className="secondary">К инспекциям</Link></PageHeader>
    <div className="card detection-grid">
      <section>
        <h2>Изображение изделия · #{item.id}</h2>
        <div className={'detection-preview' + (image ? ' has-image' : '')} style={imageShape}>
          {image && <img src={image.url} alt={'Изображение изделия ' + item.product} />}
          {!item.imageName && <span className="empty-image">{legacyImage ? 'Изображение отсутствует в хранилище' : 'Загрузите изображение изделия'}</span>}
          {preview.loading && <span className="empty-image" role="status">Загрузка изображения…</span>}
          {item.boxUnit !== 'px' && (!item.imageId || image) && defects?.map(({ type, box }, index) => <span key={index} className={'bounding-box defect-' + (defectTone[type] ?? 'blue')}
            style={{ left: box[0] + '%', top: box[1] + '%', width: box[2] + '%', height: box[3] + '%' }}>
            <span>{type}</span>
          </span>)}
        </div>
        {item.imageName && <p className="muted image-name">{item.imageName}
          {missingDemoPreview && ' · Предпросмотр доступен после повторной загрузки'}
        </p>}
        {preview.error && <div className="actions">
          <p className="error-text" role="alert">{preview.error}</p>
          <button className="secondary" onClick={preview.retry}>Повторить загрузку</button>
        </div>}
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="actions">
          <button className="primary" disabled={!item.imageName || busy || uploading} onClick={run}>{busy ? 'Анализ…' : 'Запустить анализ'}</button>
          <button className="primary" disabled={!defects || busy || uploading} onClick={exportDetections}>Экспорт CSV</button>
          <UploadButton disabled={busy} label={item.imageName ? 'Заменить изображение' : undefined} onUpload={uploadImage} />
        </div>
      </section>
      <div className="detection-side">
        <section>
          <h2>Результаты детекции</h2>
          <DefectSummary defects={defects} />
        </section>
        <section>
          <h2>Параметры модели</h2>
          {item.modelName && <p>Модель · {item.modelName}</p>}
          {item.simulated === undefined && <ul className="list">
            <li>Модель · YOLO v0.1.0</li>
            <li>Порог уверенности · 0,70</li>
            <li>Порог IoU · 0,45</li>
          </ul>}
          <p className={'pill' + (defects && !busy ? ' defect-green' : '')} role="status">
            {busy ? 'Анализ выполняется' : defects ? completedLabel : 'Ожидание анализа'}
          </p>
        </section>
      </div>
    </div>
    <section className="card processing-log">
      <h2>Журнал обработки</h2>
      {!item.imageName && !legacyImage && <p className="muted">Инспекция создана. Ожидается изображение.</p>}
      {(item.imageName || item.completedAt) && <ul className="list">
        {item.imageName && <li>Изображение загружено · {item.imageName}</li>}
        {item.completedAt && <li>{timeLabel.format(new Date(item.completedAt))} · {completedLabel} · {defects?.length} деф.</li>}
      </ul>}
      {defects && <><h2 className="defect-details-title">Обнаружения</h2><DefectDetails defects={defects} unit={item.boxUnit} /></>}
    </section>
  </>
}
