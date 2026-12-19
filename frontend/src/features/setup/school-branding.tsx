import {
  createContext, useCallback, useContext, useEffect, useState,
  type CSSProperties, type PropsWithChildren,
} from 'react'

import { getSession } from '../auth/services/auth.storage'
import { apiRequest } from '../../shared/api/client'

export type SchoolBranding = {
  tenant_id: string
  display_name: string
  platform_name: string
  logo_url: string | null
  primary_color: string
  accent_color: string
}

export type SchoolBrandingValues = Omit<SchoolBranding, 'tenant_id'>

export const defaultSchoolBranding: SchoolBranding = {
  tenant_id: '',
  display_name: 'EduNova',
  platform_name: 'EduNova',
  logo_url: null,
  primary_color: '#284D43',
  accent_color: '#507866',
}

export const schoolPalettes = [
  { name: 'Forêt', primary_color: '#284D43', accent_color: '#507866' },
  { name: 'Océan', primary_color: '#184A73', accent_color: '#238393' },
  { name: 'Prune', primary_color: '#593B65', accent_color: '#916C96' },
  { name: 'Terre', primary_color: '#75432E', accent_color: '#A35C3D' },
]

export function mixHex(first: string, second: string, amount: number): string {
  const channels = [0, 2, 4].map((offset) => {
    const a = parseInt(first.slice(offset + 1, offset + 3), 16)
    const b = parseInt(second.slice(offset + 1, offset + 3), 16)
    return Math.round(a + (b - a) * amount).toString(16).padStart(2, '0')
  })
  return '#' + channels.join('').toUpperCase()
}

function luminance(hex: string): number {
  const channels = [0, 2, 4].map((offset) => {
    const value = parseInt(hex.slice(offset + 1, offset + 3), 16) / 255
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4
  })
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722
}

export function readablePrimary(color: string): string {
  let result = color
  for (let step = 0; step < 20 && luminance(result) > 0.18; step += 1) {
    result = mixHex(result, '#000000', 0.06)
  }
  return result
}

export function schoolTheme(branding: SchoolBrandingValues): CSSProperties {
  const primary = readablePrimary(branding.primary_color)
  return {
    '--color-primary': primary,
    '--color-primary-hover': mixHex(primary, '#000000', 0.18),
    '--color-primary-soft': mixHex(primary, '#FFFFFF', 0.9),
    '--color-accent': branding.accent_color,
    '--school-sidebar-bg': mixHex(primary, '#14231E', 0.55),
    '--school-sidebar-highlight': mixHex(branding.accent_color, '#FFFFFF', 0.48),
  } as CSSProperties
}

export function SchoolMark({ branding, className }: {
  branding: SchoolBrandingValues
  className: string
}) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  const initials = branding.display_name.trim().split(/\s+/).slice(0, 2)
    .map((word) => Array.from(word)[0] ?? '').join('').toLocaleUpperCase() || 'E'
  return (
    <span className={className} aria-hidden="true">
      {branding.logo_url && failedUrl !== branding.logo_url
        ? <img src={branding.logo_url} alt="" onError={() => setFailedUrl(branding.logo_url)} />
        : initials}
    </span>
  )
}

type BrandingState = {
  branding: SchoolBranding
  status: 'loading' | 'ready' | 'error'
  tenantId: string
  revision: number
}

type BrandingContextValue = {
  branding: SchoolBranding
  status: BrandingState['status']
  refresh: () => void
  acceptBranding: (value: SchoolBranding) => void
}

const BrandingContext = createContext<BrandingContextValue>({
  branding: defaultSchoolBranding,
  status: 'loading',
  refresh: () => undefined,
  acceptBranding: () => undefined,
})

export function SchoolBrandingProvider({ children }: PropsWithChildren) {
  const tenantId = getSession()?.tenantId ?? ''
  const [revision, setRevision] = useState(0)
  const [state, setState] = useState<BrandingState>({
    branding: defaultSchoolBranding, status: 'loading', tenantId: '', revision: -1,
  })

  useEffect(() => {
    if (!tenantId) return
    let current = true
    void apiRequest<SchoolBranding>('/school-profile/branding', { authenticated: true })
      .then((branding) => {
        if (current) setState({ branding, status: 'ready', tenantId, revision })
      })
      .catch(() => {
        if (current) setState({ branding: defaultSchoolBranding, status: 'error', tenantId, revision })
      })
    return () => { current = false }
  }, [tenantId, revision])

  const refresh = useCallback(() => setRevision((value) => value + 1), [])
  const acceptBranding = useCallback((branding: SchoolBranding) => {
    if (branding.tenant_id === getSession()?.tenantId) {
      setState({ branding, status: 'ready', tenantId: branding.tenant_id, revision })
    }
  }, [revision])

  const matches = state.tenantId === tenantId && state.revision === revision
  return (
    <BrandingContext.Provider value={{
      branding: matches ? state.branding : defaultSchoolBranding,
      status: matches ? state.status : 'loading',
      refresh,
      acceptBranding,
    }}>
      {children}
    </BrandingContext.Provider>
  )
}

export function useSchoolBranding(): BrandingContextValue {
  return useContext(BrandingContext)
}

export async function saveSchoolBranding(values: SchoolBrandingValues): Promise<SchoolBranding> {
  return apiRequest<SchoolBranding>('/school-profile/branding', {
    authenticated: true,
    method: 'PUT',
    body: JSON.stringify(values),
  })
}
