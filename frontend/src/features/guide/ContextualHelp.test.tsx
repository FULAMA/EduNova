import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import ContextualHelp from './ContextualHelp'

describe('ContextualHelp', () => {
  it('renders accessible, expandable workflow instructions', () => {
    const markup = renderToStaticMarkup(
      <ContextualHelp
        title="Traiter une admission"
        summary="Une admission rattache un élève à une année et une classe."
        steps={['Vérifier le dossier.', 'Choisir une année active.']}
        warning="Ne pas créer un doublon."
      />,
    )
    expect(markup).toContain('<details')
    expect(markup).toContain('<summary>')
    expect(markup).toContain('Traiter une admission')
    expect(markup).toContain('Vérifier le dossier.')
    expect(markup).toContain('Ne pas créer un doublon.')
  })
})
