// A voice training card (2026-12-02): /training/voice/day/<n>/<card> in the plan, and
// /training/voice/practice/<card> from the library. The card's words are the engine's
// (services/voice/training_content.py): its four steps, the text to read when it has one,
// and its countdown.
//
// - The countdown is the session's own (lib/timers.ts): on timestamps, so a locked phone or a
//   hidden app cannot make it drift, with the session's 3-2-1 ticks and its end bell, and the
//   screen kept on while it runs.
// - In the plan, Done and Skip each send the card through the outbox and open the next card
//   of the day, or the day's page after the last one. A skip is stored as a skip; it moves
//   the day on, as the voice app's Skip did. From the library, Done goes back and records
//   nothing.
import { useEffect, useRef, useState } from 'react'
import { useApp } from '../lib/appState'
import { WAKE_AHEAD_MS, bell, tick, unlockAudio, wakeAhead } from '../lib/sounds'
import { useSessionSound } from '../lib/useSessionSound'
import {
  endsAt, hasEnded, isRunning, nextSoundInMs, pauseTimer, remainingMs, resumeTimer, shownSeconds, startTimer,
  ticksCrossed, type Timer,
} from '../lib/timers'
import { afterCard, cardOf, sendCard, withPending, type Outcome, type PendingCard } from '../lib/voiceTraining'
import { S } from '../strings'
import { clock, useWakeLock } from '../ui/hooks'
import { useVoiceTraining } from './VoiceTraining'
import { Head } from './Extras'

/** The digits turn to the page's strongest shade in a card's last 30 seconds, as an
 *  activity's do in the session. */
const LAST_MS = 30_000

/** A clock that ticks while the countdown runs and whenever the app comes back. */
function useNow(active: boolean): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const update = () => setNow(Date.now())
    const visible = () => {
      if (document.visibilityState === 'visible') update()
    }
    document.addEventListener('visibilitychange', visible)
    const id = active ? window.setInterval(update, 200) : undefined
    return () => {
      document.removeEventListener('visibilitychange', visible)
      if (id) window.clearInterval(id)
    }
  }, [active])
  return now
}

export function VoiceCardScreen({ cardId, planDay }: { cardId: string; planDay: number | null }) {
  const { store, go } = useApp()
  const { view, data, shown } = useVoiceTraining()
  const [timer, setTimer] = useState<Timer | null>(null)
  const [sending, setSending] = useState(false)
  const running = !!timer && isRunning(timer)
  const now = useNow(running)
  useSessionSound()
  useWakeLock(running)
  const lastNow = useRef(now)
  const rang = useRef<Timer | null>(null)

  // The ticks of the last three seconds and the end bell, as the session plays them.
  useEffect(() => {
    const before = lastNow.current
    lastNow.current = now
    if (!timer || !isRunning(timer)) return
    for (const _ of ticksCrossed(timer, before, now)) tick()
    const ahead = nextSoundInMs(timer, 0, now)
    if (ahead !== null && ahead <= WAKE_AHEAD_MS && document.visibilityState === 'visible') wakeAhead(ahead)
    if (!hasEnded(timer, now) || rang.current === timer) return
    rang.current = timer
    const endedAt = endsAt(timer) ?? now
    if (document.visibilityState === 'visible' && now - endedAt <= 2000) bell('done')
  }, [now, timer])

  const back = () => go('/training/voice')
  const card = (data ?? shown) && cardOf((data ?? shown)!, cardId)
  if (!card) {
    return (
      <div className="screen train" data-testid="voice-card">
        <div className="sky" aria-hidden="true" />
        <Head title={S.voiceTraining.title} back={S.voiceTraining.title} onBack={back} />
        {view.state !== 'loading' && <p className="caption">{data ? S.voiceTraining.unknownCard : S.voiceTraining.needsEngine}</p>}
      </div>
    )
  }

  const inPlan = planDay !== null && shown?.day?.number === planDay
  const dayCards = inPlan ? shown!.day!.items.filter((i) => i.kind === 'card') : []
  const at = dayCards.findIndex((i) => i.card_id === cardId)
  const lengthMs = card.seconds * 1000
  const ended = !!timer && hasEnded(timer, now)
  const seconds = timer ? shownSeconds(timer, now) : card.seconds
  const fraction = timer ? Math.min(1, 1 - remainingMs(timer, now) / lengthMs) : 0
  const last = !!timer && running && !ended && remainingMs(timer, now) <= LAST_MS

  const start = () => {
    unlockAudio()
    rang.current = null
    setTimer(startTimer('duration', lengthMs, Date.now()))
  }
  const finish = async (outcome: Outcome) => {
    unlockAudio()
    if (!inPlan || !shown || sending) {
      back()
      return
    }
    setSending(true)
    try {
      const entry: PendingCard = await sendCard(store, planDay!, cardId, outcome)
      go(afterCard(withPending(shown, [entry], null), cardId))
    } finally {
      setSending(false)
    }
  }
  const nextOpen = inPlan && dayCards.slice(at + 1).some((i) => i.state === 'next' || i.state === 'upcoming')

  return (
    <div className="screen train" data-testid="voice-card">
      <div className="sky" aria-hidden="true" />
      <Head
        title={inPlan ? S.voiceTraining.dayTitle(planDay!, shown!.plan_days) : S.voiceTraining.practice}
        back={S.voiceTraining.title} onBack={back}
        caption={inPlan && at >= 0 ? S.voiceTraining.cardOf(at + 1, dayCards.length) : undefined} />

      <section className="card exercise">
        <h1 className="exercise__name" data-testid="voice-card-title">{card.title}</h1>
        <p className="caption">{`${card.group} · ${S.voiceTraining.minutes(card.seconds)}`}</p>
        {card.device && <span className="word" data-testid="voice-card-device">{S.voiceTraining.needs(card.device)}</span>}
      </section>

      <ol className="card voice__steps" data-testid="voice-card-steps">
        {card.steps.map((step) => <li key={step}>{step}</li>)}
      </ol>

      {card.text && (
        <section className="card group" data-testid="voice-card-text">
          <span className="eyebrow">{S.voiceTraining.readThis}</span>
          <p className="voice__text" lang={card.text_language ?? undefined}>{card.text}</p>
          <p className="caption">{S.voiceTraining.readHint}</p>
        </section>
      )}

      <div className="timer" role="timer" aria-live="off">
        <span className="timer__word">
          {ended ? S.voiceTraining.timerDone : timer ? S.voiceTraining.timerRunning : S.voiceTraining.timerReady}
        </span>
        <span className={`num timer__digits${last ? ' timer__digits--last' : ''}`} data-testid="voice-card-clock">
          {clock(seconds)}
        </span>
        {timer && (
          <div className="timer__bar" aria-hidden="true">
            <span className="timer__fill" style={{ width: `${(1 - fraction) * 100}%` }} />
          </div>
        )}
      </div>

      <div className="controls">
        {!timer && (
          <button className="btn btn--primary btn--gym" data-testid="voice-card-start" onClick={start}>
            {S.voiceTraining.startTimer(card.seconds)}
          </button>
        )}
        {timer && !ended && (
          running
            ? <button className="btn btn--glass btn--gym" data-testid="voice-card-pause"
              onClick={() => setTimer(pauseTimer(timer, Date.now()))}>{S.voiceTraining.pause}</button>
            : <button className="btn btn--glass btn--gym" data-testid="voice-card-resume"
              onClick={() => setTimer(resumeTimer(timer, Date.now()))}>{S.voiceTraining.resume}</button>
        )}
        {ended && (
          <button className="btn btn--glass btn--gym" data-testid="voice-card-again" onClick={start}>{S.voiceTraining.again}</button>
        )}
        <button className={`btn ${timer ? 'btn--primary' : 'btn--glass'} btn--gym`} data-testid="voice-card-done"
          disabled={sending} onClick={() => void finish('done')}>
          {inPlan ? (nextOpen ? S.voiceTraining.doneNext : S.voiceTraining.done) : S.voiceTraining.finish}
        </button>
      </div>

      {inPlan && (
        <button className="btn btn--glass" data-testid="voice-card-skip" disabled={sending}
          onClick={() => void finish('skipped')}>{S.voiceTraining.skip}</button>
      )}
    </div>
  )
}
