const paths = {
  attention: 'M12 3 2.5 20h19L12 3Zm0 6v5m0 3v.2',
  students: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m6-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm10 9v-2a4 4 0 0 0-3-3.9M16 4.2a4 4 0 0 1 0 7.6',
  classes: 'M3 5h18v5H3Zm0 8h8v7H3Zm11 0h7v7h-7Z',
  finance: 'M3 6h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6Zm0 0a2 2 0 0 1 2-2h13m3 9h-5a2 2 0 0 0 0 4h5',
  calendar: 'M4 6h16v15H4Zm3-3v5m10-5v5M4 11h16',
  arrow: 'M4 12h15m-6-6 6 6-6 6',
  chart: 'M4 20h16M7 16v-5m5 5V5m5 11V8',
} as const

export type DashboardGlyphName = keyof typeof paths

export function DashboardGlyph({ name, className }: { name: DashboardGlyphName; className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  )
}
