import type { ReactNode } from 'react'
import { useSchoolBranding } from '../../../features/setup/school-branding'
import './PageHeader.css'

type PageHeaderProps = {
  title: string
  description: string
  eyebrow?: string
  actions?: ReactNode
  titleId?: string
}

export function PageHeader({ title, description, eyebrow, actions, titleId }: PageHeaderProps) {
  const { branding } = useSchoolBranding()
  return (
    <header className="page-header">
      <div className="page-header__copy">
        <p className="page-header__eyebrow">{eyebrow ?? branding.platform_name + ' · Gestion scolaire'}</p>
        <h1 id={titleId} className="page-header__title">{title}</h1>
        <p className="page-header__description">{description}</p>
      </div>
      {actions ? <div className="page-header__actions">{actions}</div> : null}
    </header>
  )
}
