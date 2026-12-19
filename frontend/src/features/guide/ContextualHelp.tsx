import './ContextualHelp.css'

export type ContextualHelpProps = {
  title: string
  summary: string
  steps: readonly string[]
  warning?: string
}

export default function ContextualHelp({ title, summary, steps, warning }: ContextualHelpProps) {
  return (
    <details className="contextual-help">
      <summary>
        <span className="contextual-help__icon" aria-hidden="true">?</span>
        <span><strong>{title}</strong><small>Afficher les étapes et les précautions</small></span>
      </summary>
      <div className="contextual-help__body">
        <p>{summary}</p>
        <ol>{steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
        {warning ? <p className="contextual-help__warning"><strong>À vérifier :</strong> {warning}</p> : null}
      </div>
    </details>
  )
}
