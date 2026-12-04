import { Link } from 'react-router-dom'
import type { Inspection } from '../types'

export function InspectionLink({ item }: { item: Inspection }) {
  return <Link className="table-link" to={'/detection/' + item.id}>#{item.id}</Link>
}
