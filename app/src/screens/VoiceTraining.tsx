// The voice training (2026-12-02): its tile on Training and its page (/training/voice). The
// owner, of the voice app's Training tab: "it is actual training, currently we only have the
// recording part added"; to the plan of that day: "All else is as recommended".
//
// - Where he stands is the engine's (GET /api/voice/training, services/voice_training.py):
//   his own range first, then the VHI-10, then "Is your voice worse today?", then the plan
//   day by day (the check first, then the cards in order), then the VHI-10 after day 10.
// - A day's list shows what this phone did before the engine's answer has it: a card sent,
//   and the check once every take of it is recorded (lib/voiceTraining.ts). Only the engine
//   counts a day.
// - The library opens with day 1: every card, to practise any time; it records nothing.
// - Voice training is not training load: it never marks a day trained and never counts in
//   strain.
import { useLiveQuery } from 'dexie-react-hooks'
import { useEffect, useState } from 'react'
import { KEYS, getSetting } from '../db/schema'
import { localDay } from '../lib/api'
import { useApp } from '../lib/appState'
import { useCached } from '../lib/cache'
import {
  VOICE_TRAINING, cardOf, forgetWrites, keepPending, nextItem, readPending, readWaiting, sendReadiness, settledWrites,
  stillPending, withPending, type Readiness, type TrainingItem, type VoiceTraining,
} from '../lib/voiceTraining'
import { S } from '../strings'
import { Freshness } from '../ui/Freshness'
import { Spinner } from '../ui/parts'
import { Head } from './Extras'

/** The training as this phone shows it: the engine's answer for today, with what this phone
 *  did and the engine has not answered yet. Undefined while nothing for today is at hand. */
export function useVoiceTraining() {
  const { store, ctx } = useApp()
  const view = useCached<VoiceTraining>(store, VOICE_TRAINING, null, ctx, { today: true })
  const today = localDay()
  const data = view.data && view.data.date === today ? view.data : undefined
  const pending = useLiveQuery(() => readPending(store), [store]) ?? []
  const recordedOn = useLiveQuery(() => getSetting<string | null>(store, KEYS.voiceCheckRecorded, null), [store]) ?? null
  // Drop what the engine's answer has: a card it counted, an earlier day's entries.
  useEffect(() => {
    if (!data) return
    const keep = stillPending(data, pending)
    if (keep.length !== pending.length) void keepPending(store, keep)
  }, [data, pending, store])
  // A write reaching the engine does not make a screen read again: read again once each of
  // this page's writes has its answer, so an answer or a card moves the page on.
  const waiting = useLiveQuery(() => readWaiting(store), [store]) ?? []
  const settled = useLiveQuery(() => settledWrites(store, waiting), [store, waiting.join(',')]) ?? []
  const { again } = view
  useEffect(() => {
    if (!settled.length) return
    void forgetWrites(store, settled).then(again)
  }, [settled.join(','), store, again])
  return { view, data, shown: data ? withPending(data, pending, recordedOn) : undefined }
}

/** The tile's line: where the training stands today. */
export function tileLine(t: VoiceTraining | undefined): string {
  if (!t) return S.voice.tileOpen
  switch (t.stage) {
    case 'range': {
      const days = t.ranges.reduce((sum, r) => sum + Math.min(r.days, r.needed), 0)
      const needed = t.ranges.reduce((sum, r) => sum + r.needed, 0)
      return S.voiceTraining.tileRange(days, needed)
    }
    case 'vhi10_before': return S.voiceTraining.tileVhi
    case 'readiness': return S.voiceTraining.tileReady
    case 'day': return t.day ? S.voiceTraining.tileDay(t.day.number, t.plan_days, t.day.about_minutes) : S.voiceTraining.title
    case 'done_today': return S.voiceTraining.tileDoneToday(t.days_done)
    case 'vhi10_after': return S.voiceTraining.tileAfter
    case 'complete': return S.voiceTraining.tileComplete
  }
}

/** The third tile of Training, under the two session tiles. */
export function VoiceTile() {
  const { go } = useApp()
  const { shown } = useVoiceTraining()
  return (
    <button className="card tile tile--button tile--wide" data-testid="tile-voice" onClick={() => go('/training/voice')}>
      <span className="eyebrow">{S.voiceTraining.title}</span>
      <span className="tile__line">{tileLine(shown)}</span>
    </button>
  )
}

function itemTitle(t: VoiceTraining, item: TrainingItem): string {
  if (item.kind === 'check') return S.voiceTraining.check
  return cardOf(t, item.card_id ?? '')?.title ?? item.card_id ?? ''
}

function itemLine(t: VoiceTraining, item: TrainingItem): string {
  if (item.kind === 'check') return S.voiceTraining.checkLine
  const card = cardOf(t, item.card_id ?? '')
  return card ? `${card.group} · ${S.voiceTraining.minutes(card.seconds)}` : ''
}

function DayList({ t, onOpen }: { t: VoiceTraining; onOpen: (item: TrainingItem) => void }) {
  const day = t.day!
  return (
    <ol className="voice__plan" data-testid="voice-training-items">
      {day.items.map((item, i) => (
        <li key={`${item.kind}-${item.card_id ?? i}`} data-state={item.state}>
          <span className="voice__plan-name">
            <span>{itemTitle(t, item)}</span>
            <span className="caption">{itemLine(t, item)}</span>
          </span>
          {item.state === 'next'
            ? <button className="btn btn--primary" data-testid="voice-training-start" onClick={() => onOpen(item)}>{S.voiceTraining.start}</button>
            : <span className="caption">{S.voiceTraining.states[item.state]}</span>}
        </li>
      ))}
    </ol>
  )
}

function Readiness({ t }: { t: VoiceTraining }) {
  const { store } = useApp()
  const [sent, setSent] = useState<Readiness | null>(null)
  const answer = async (a: Readiness) => {
    setSent(a)
    await sendReadiness(store, a)
  }
  const worse = t.readiness_today === 'worse' || sent === 'worse'
  return (
    <section className="card group" data-testid="voice-training-ready">
      <h3 className="voice__title">{S.voiceTraining.readyTitle}</h3>
      <p>{S.voiceTraining.readyQuestion}</p>
      {worse
        ? <p className="caption" data-testid="voice-training-ready-line">{S.voiceTraining.readyTomorrow}</p>
        : sent === 'not_worse'
          ? <p className="caption sending"><Spinner />{S.voiceTraining.readySending}</p>
          : (
            <div className="pair">
              <button className="btn btn--glass btn--gym" data-testid="voice-training-worse" onClick={() => void answer('worse')}>
                {S.voiceTraining.readyWorse}
              </button>
              <button className="btn btn--primary btn--gym" data-testid="voice-training-go" onClick={() => void answer('not_worse')}>
                {S.voiceTraining.readyGo}
              </button>
            </div>
          )}
    </section>
  )
}

function VhiCard({ when }: { when: 'before' | 'after' }) {
  const { go } = useApp()
  return (
    <section className="card group" data-testid="voice-training-vhi">
      <h3 className="voice__title">{when === 'before' ? S.voiceTraining.vhiBeforeTitle : S.voiceTraining.vhiAfterTitle}</h3>
      <p className="caption">{S.voiceTraining.vhiLine}</p>
      <button className="btn btn--primary btn--gym" data-testid="voice-training-vhi-open"
        onClick={() => go(`/training/voice/vhi10/${when}`)}>{S.voiceTraining.vhiOpen}</button>
    </section>
  )
}

export function VhiTotals({ totals }: { totals: VoiceTraining['vhi10'] }) {
  if (!totals.length) return null
  return (
    <section className="card group" data-testid="voice-vhi-totals">
      <h3 className="eyebrow">{S.voiceTraining.vhiTotals}</h3>
      {totals.map((v) => <p key={v.when} className="caption">{S.voiceTraining.vhiTotal(v.when, v.total)}</p>)}
    </section>
  )
}

export function StageBody({ t }: { t: VoiceTraining }) {
  const { go } = useApp()
  const open = (item: TrainingItem) => {
    if (item.kind === 'check') go('/training/voice/check')
    else if (t.day && item.card_id) go(`/training/voice/day/${t.day.number}/${item.card_id}`)
  }
  switch (t.stage) {
    case 'range':
      return (
        <section className="card group" data-testid="voice-training-range">
          <h3 className="voice__title">{S.voiceTraining.rangeTitle}</h3>
          {t.ranges.map((r) => <p key={r.code}>{S.voiceTraining.rangeLine(r.language, r.days, r.needed)}</p>)}
          <p className="caption">{S.voiceTraining.rangeNote}</p>
          <button className="btn btn--primary btn--gym" data-testid="voice-training-check"
            onClick={() => go('/training/voice/check')}>{S.voiceTraining.toCheck}</button>
        </section>
      )
    case 'vhi10_before':
      return <VhiCard when="before" />
    case 'readiness':
      return <Readiness t={t} />
    case 'day': {
      const day = t.day!
      return (
        <section className="card group" data-testid="voice-training-day">
          <h3 className="voice__title">{S.voiceTraining.dayTitle(day.number, t.plan_days)}</h3>
          <p className="caption">{S.voiceTraining.dayLine(day.about_minutes, day.check_language)}</p>
          <DayList t={t} onOpen={open} />
          {!nextItem(t) && <p className="note" data-testid="voice-training-all-sent">{S.voiceTraining.allSent(day.number)}</p>}
        </section>
      )
    }
    case 'done_today':
      return (
        <section className="card group" data-testid="voice-training-done-today">
          <h3 className="voice__title">{S.voiceTraining.doneTodayTitle(t.days_done)}</h3>
          <p className="caption">{S.voiceTraining.doneTodayLine}</p>
        </section>
      )
    case 'vhi10_after':
      return (
        <>
          <section className="card group">
            <h3 className="voice__title">{S.voiceTraining.afterTitle}</h3>
          </section>
          <VhiCard when="after" />
        </>
      )
    case 'complete':
      return (
        <section className="card group" data-testid="voice-training-complete">
          <h3 className="voice__title">{S.voiceTraining.completeTitle}</h3>
          <p className="caption">{S.voiceTraining.completeLine}</p>
        </section>
      )
  }
}

function Library({ t }: { t: VoiceTraining }) {
  const { go } = useApp()
  if (!t.library.length) return null
  return (
    <details className="card group" data-testid="voice-training-library">
      <summary className="tapline">{`${S.voiceTraining.library} · ${S.voiceTraining.libraryCount(t.cards.length)}`}</summary>
      <p className="caption">{S.voiceTraining.libraryNote}</p>
      {t.library.map((group) => (
        <div key={group.group} className="group">
          <h3 className="eyebrow">{group.group}</h3>
          <ul className="voice__plan">
            {group.card_ids.map((id) => (
              <li key={id}>
                <button className="tapline" data-testid={`voice-library-${id}`} onClick={() => go(`/training/voice/practice/${id}`)}>
                  {cardOf(t, id)?.title ?? id}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </details>
  )
}

export function VoiceTrainingScreen() {
  const { go } = useApp()
  const { view, shown } = useVoiceTraining()
  return (
    <div className="screen train" data-testid="voice-training">
      <div className="sky" aria-hidden="true" />
      <Head title={S.voiceTraining.title} back={S.voiceTraining.back} onBack={() => go('/training')} />
      <Freshness view={view} />
      {shown
        ? (
          <>
            <StageBody t={shown} />
            {(shown.stage === 'complete' || shown.stage === 'vhi10_after') && <VhiTotals totals={shown.vhi10} />}
            <Library t={shown} />
          </>
        )
        : view.state !== 'loading' && <p className="caption" data-testid="voice-training-needs-engine">{S.voiceTraining.needsEngine}</p>}
    </div>
  )
}

