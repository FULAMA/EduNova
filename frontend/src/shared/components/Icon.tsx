import type { CSSProperties } from 'react'

type IconName = 'check' | 'arrow-left' | 'arrow-right' | 'close' | 'document' | 'help'

const paths: Record<IconName, string> = {
  check: 'm5 12 4 4L19 6',
  'arrow-left': 'M19 12H5m7-7-7 7 7 7',
  'arrow-right': 'M5 12h14m-7-7 7 7-7 7',
  close: 'm6 6 12 12M18 6 6 18',
  document: 'M6 3h8l5 5v13H6zM14 3v5h5M9 12h7M9 16h7',
  help: 'M9 8a3 3 0 0 1 6 0c0 2-3 3-3 5m0 4h.01',
}

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const style: CSSProperties = { display: 'inline-block', verticalAlign: 'middle', flexShrink: 0 }
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true" focusable="false" style={style}>
      <path d={paths[name]} />
    </svg>
  )
}
