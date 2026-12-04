import { numberLabel } from '../../../shared/lib/format'
import { Table } from '../../../shared/ui/Table'
import type { Defect } from '../types'

export function DefectDetails({ defects, unit = '%' }: { defects: Defect[]; unit?: string }) {
  if (!defects.length) return <p className="muted">Дефекты не обнаружены.</p>
  return <Table headers={['Класс', 'Уверенность', 'Координаты (' + unit + ')']}>
    {defects.map((defect, index) => <tr key={index}>
      <td>{defect.type}</td><td>{numberLabel.format(defect.confidence)}</td><td>{defect.box.map(value => numberLabel.format(value)).join(' / ')}</td>
    </tr>)}
  </Table>
}
