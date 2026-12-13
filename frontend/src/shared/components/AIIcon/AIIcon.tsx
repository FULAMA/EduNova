type AIIconName = 'lightbulb' | 'sparkles' | 'star' | 'scale' | 'target' | 'bot' | 'check'

type AIIconProps = {
  name: AIIconName
  size?: number
}

export function AIIcon({ name, size = 18 }: AIIconProps) {
  const common = {
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
  }

  return (
    <svg
      aria-hidden="true"
      focusable="false"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      {...common}
    >
      {name === 'lightbulb' && (
        <>
          <path d="M9 18h6M10 21h4M8.5 14.5A7 7 0 1 1 15.5 14.5c-.8.7-1.2 1.5-1.3 2.5h-4.4c-.1-1-.5-1.8-1.3-2.5Z" />
          <path d="M12 2v2M4.9 4.9l1.4 1.4M19.1 4.9l-1.4 1.4" />
        </>
      )}
      {name === 'sparkles' && (
        <>
          <path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" />
          <path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" />
        </>
      )}
      {name === 'star' && <path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z" />}
      {name === 'scale' && (
        <>
          <path d="M12 3v18M7 21h10M5 7h14M7 7l-4 7h8L7 7Zm10 0-4 7h8l-4-7Z" />
        </>
      )}
      {name === 'target' && (
        <>
          <circle cx="12" cy="12" r="9" />
          <circle cx="12" cy="12" r="5" />
          <circle cx="12" cy="12" r="1" />
        </>
      )}
      {name === 'bot' && (
        <>
          <rect x="4" y="7" width="16" height="13" rx="3" />
          <path d="M12 3v4M9 13h.01M15 13h.01M9 17h6M2 11v5M22 11v5" />
        </>
      )}
      {name === 'check' && <path d="m5 12 4 4L19 6" />}
    </svg>
  )
}
