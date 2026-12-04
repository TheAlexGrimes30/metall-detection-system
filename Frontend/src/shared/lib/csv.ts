export function csvDownload(filename: string, rows: (string | number)[][]) {
  const csv = rows.map(row => row.map(value => {
    let field = String(value)
    if (typeof value === 'string' && /^[\s]*[=+\-@\t\r]/.test(field)) field = "'" + field
    return '"' + field.replaceAll('"', '""') + '"'
  }).join(';')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
