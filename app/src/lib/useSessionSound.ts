// The "session" sound way (his log, 2026-12-03): the sound stays on while a session screen
// is open, so no countdown has to start it. The screen lets it go when it closes, after the
// sound playing has ended, and at once when the app goes to the background; the next tap
// starts it again (lib/sounds.ts, unlockAudio). Every other way lets the sound go by itself.
import { useEffect } from 'react'
import { letGoSessionSound } from './sounds'

export function useSessionSound(): void {
  useEffect(() => {
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') letGoSessionSound('the app went to the background', true)
    }
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      document.removeEventListener('visibilitychange', onVisibility)
      letGoSessionSound('the session screen closed')
    }
  }, [])
}
