import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { customModules, type LinkedRecord } from './customModuleApi'
import './customModules.css'

export function LinkedModulePanel({ target, recordId }: { target: string; recordId: string }) {
  const [items, setItems] = useState<LinkedRecord[]>([])
  useEffect(() => {
    let current = true
    setItems([])
    if (recordId) void customModules.links(target, recordId).then((r) => { if (current) setItems(r.items) })
      .catch(() => undefined)
    return () => { current = false }
  }, [target, recordId])
  if (!items.length) return null
  return <section className="custom-modules custom-modules__card"><h2>Fiches des modules associés</h2>
    <div className="custom-modules__links">{items.map((item) =>
      <Link key={item.module_id + item.record_id} to={'/app/custom-modules/' + item.module_id + '?record=' + item.record_id}>
        {item.module_name} · {item.label}</Link>)}</div>
  </section>
}
