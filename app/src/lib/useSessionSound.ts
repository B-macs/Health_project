// The sound stays on while a session screen is open (his log, 2026-12-03), so no countdown
// has to start it. When the app goes to the background the screen lets it go at once; the
// next tap starts it again (lib/sounds.ts, unlockAudio). When the last session screen
// closes, the sound is closed once the sound playing has ended: outside a session the app
// holds no sound the phone could start by itself (his report, 2026-12-04).
import { useEffect } from 'react'
import { letGoSessionSound, sessionScreenClosed, sessionScreenOpened } from './sounds'

export function useSessionSound(): void {
  useEffect(() => {
    sessionScreenOpened()
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') letGoSessionSound('the app went to the background', true)
    }
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      document.removeEventListener('visibilitychange', onVisibility)
      sessionScreenClosed()
    }
  }, [])
}
