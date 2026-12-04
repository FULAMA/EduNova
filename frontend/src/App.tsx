import { AppRouter } from './app/router/AppRouter'
import { PwaInstallPrompt } from './shared/components/PwaInstallPrompt/PwaInstallPrompt'

function App() {
  return (
    <>
      <AppRouter />
      <PwaInstallPrompt />
    </>
  )
}

export default App
