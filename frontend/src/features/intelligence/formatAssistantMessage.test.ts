import { describe, expect, it } from 'vitest'
import { formatAssistantMessage } from './formatAssistantMessage'

describe('formatAssistantMessage', () => {
  it('formats an empty school overview without inventing data', () => {
    const message = 'Résultat interne.\n\n' + JSON.stringify({
      'school.overview.read': { active_students: 0, headcount_by_class: [] },
    })
    expect(formatAssistantMessage(message)).toContain('Élèves actifs : 0')
    expect(formatAssistantMessage(message)).toContain('Aucun effectif par classe disponible.')
    expect(formatAssistantMessage(message)).not.toContain('school.overview.read')
  })
  it('preserves ordinary messages', () => {
    expect(formatAssistantMessage('Bonjour')).toBe('Bonjour')
  })
})
