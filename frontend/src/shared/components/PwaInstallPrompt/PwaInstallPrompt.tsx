import { useEffect, useState } from 'react'
import './PwaInstallPrompt.css'

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

export function PwaInstallPrompt() {
  const [promptEvent, setPromptEvent] = useState<InstallPromptEvent | null>(null)

  useEffect(() => {
    const handleBeforeInstall = (event: Event) => {
      event.preventDefault()
      setPromptEvent(event as InstallPromptEvent)
    }
    window.addEventListener('beforeinstallprompt', handleBeforeInstall)
    return () => window.removeEventListener('beforeinstallprompt', handleBeforeInstall)
  }, [])

  if (!promptEvent) return null

  async function install() {
    await promptEvent?.prompt()
    await promptEvent?.userChoice
    setPromptEvent(null)
  }

  return (
    <aside className="pwa-install-prompt" aria-label="Installer EduNova">
      <div>
        <strong>Installer EduNova</strong>
        <p>Ajoutez l’application à votre écran d’accueil pour un accès plus rapide.</p>
      </div>
      <button type="button" onClick={() => void install()}>
        Installer
      </button>
    </aside>
  )
}
