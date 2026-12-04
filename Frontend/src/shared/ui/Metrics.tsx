export function Metrics({ values }: { values: [string, string | number][] }) {
  return <dl className="card metrics">
    {values.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>
}
