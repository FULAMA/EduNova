/** Format the internal tool results already stored in conversation messages. */
export function formatAssistantMessage(content: string): string {
  const start = content.indexOf('\n\n{')
  if (start < 0) return content
  let data: Record<string, unknown>
  try {
    const parsed: unknown = JSON.parse(content.slice(start + 2))
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return content
    data = parsed as Record<string, unknown>
  } catch {
    return content
  }
  const sections: string[] = []
  const overview = data['school.overview.read'] as Record<string, unknown> | undefined
  if (overview && typeof overview.active_students === 'number') {
    const classes = Array.isArray(overview.headcount_by_class) ? overview.headcount_by_class : []
    sections.push('Effectifs\n• Élèves actifs : ' + overview.active_students +
      (classes.length ? '\n' + classes.map((item: { class_name?: string; active_students?: number }) =>
        '• ' + (item.class_name ?? 'Classe') + ' : ' + (item.active_students ?? 'indisponible')).join('\n')
        : '\nAucun effectif par classe disponible.'))
    delete data['school.overview.read']
  }
  const finance = data['school.finance.summary.read'] as Record<string, unknown> | undefined
  if (finance && typeof finance === 'object') {
    const labels: Record<string, string> = { expected_amounts: 'Attendu', paid_amounts: 'Encaissé', remaining_amounts: 'Restant', recovery_rates: 'Taux de recouvrement' }
    const lines: string[] = []
    for (const [key, label] of Object.entries(labels)) {
      const rows = finance[key]
      if (Array.isArray(rows)) {
        for (const row of rows as Array<{ currency?: string; amount?: string; rate_percent?: string | null }>) {
          const value = key === 'recovery_rates' ? (row.rate_percent == null ? 'indisponible' : row.rate_percent + ' %') : row.amount ?? 'indisponible'
          lines.push('• ' + label + ' (' + (row.currency ?? '—') + ') : ' + value)
        }
      }
    }
    sections.push('Finances\n' + (lines.join('\n') || 'Aucun montant disponible.'))
    delete data['school.finance.summary.read']
  }
  if (!sections.length) return content
  if (Object.keys(data).length) sections.push('Autres données\n' + JSON.stringify(data, null, 2))
  return content.slice(0, start).trim() + '\n\n' + sections.join('\n\n')
}
