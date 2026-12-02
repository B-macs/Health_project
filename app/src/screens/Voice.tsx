// The voice check (2026-11-30): its page (/training/voice/check). Since 2026-12-02 it is the
// first item of each voice training day (screens/VoiceTraining.tsx, which holds the tile).
//
// The owner, on moving the voice app into Health: "within training it would be another tile
// to be performed similarly like Tendon training", and, on what comes first: "how to improve
// the stats and the input data". So this page is the input: short recordings (the room, a held
// "aah", then a reading in the everyday voice and the same reading in a carried voice), each
// sent to the engine the moment it ends. Which recordings a check has is the engine's list:
// since 2026-12-01 the reading is in English or in French, one language per check and the
// other one on the next check day ("French is where the issue is"; "One language per check
// and switch between each"); German before. The page shows the list it is given and names
// no recording.
//
// - What a check asks for, the words of each recording and where today's check stands are
//   the engine's (GET /api/voice/check). The phone holds no rule about a recording: the
//   engine answers usable, limited or rejected, with the reasons (POST /api/voice/takes).
// - A rejected recording is asked for again at once, while the phone is still held at its
//   distance. A limited one is stored; the owner keeps it or records it again.
// - A recording goes through the outbox with ids the phone mints, so one that could not be
//   sent waits on the phone and is sent later, once. The page says so as soon as a try to
//   send has failed, and goes on. Such a recording is listed as "not checked yet", never as
//   recorded: only the engine's answer says that. Its answer is taken up when it comes, also
//   after the page has gone on: a rejected one is then asked for again, with its reasons.
// - An answer belongs to one recording. The page keeps, for every recording still waiting,
//   its outbox item and its own id, and reads an answer only against those (the page once
//   read the room's answer as the verdict of the "aah" recorded after it).
// - The recorder itself is lib/recorder.ts. The sound level bar is a picture of the samples,
//   not a judgement.
// - A check ends with a question, "Did your throat stay easy?" (2026-12-01; the owner: "Yes,
//   add it"), with the voice app's own three answers. The answer goes through the outbox
//   behind the check's takes, and is shown as kept only once the engine has it. It decides
//   nothing: the check counts with or without it.
// - A voice check is not training: it never marks a day trained and never counts in strain.
// - The French grade ladder's own recordings (2026-12-02: the contrast, grade 8's paragraph)
//   are recorded on this same page from another source (RecordingSource): the engine sends
//   them in the check's own shape and judges them as it judges a check's take.
import { useLiveQuery } from 'dexie-react-hooks'
import { useEffect, useRef, useState } from 'react'
import type { HealthDB } from '../db/schema'
import { localDay } from '../lib/api'
import { useApp } from '../lib/appState'
import { useCached } from '../lib/cache'
import { markCheckRecorded } from '../lib/voiceTraining'
import { RecorderError, startRecording, type RecorderFault, type Recording } from '../lib/recorder'
import { ulid } from '../lib/ulid'
import {
  THROAT_ANSWERS, VOICE_ANSWERS, VOICE_CHECK, VOICE_TAKES, listStatus, nextTake, sendAnswer, sendTake, sessionIdFor,
  takeSent, throatQuestion, throatView, toRecordAgain, waitingCount, writeState,
  type Local, type RecordingPlan, type TakeKind, type TakeSent, type ThroatAnswer, type ThroatLine, type ThroatSent,
  type VoiceTakePlan, type VoiceVerdict, type Waiting,
} from '../lib/voice'
import { S } from '../strings'
import { Freshness } from '../ui/Freshness'
import { Spinner } from '../ui/parts'
import { Head } from './Extras'

/** How long the page waits for the engine's answer when no try to send has failed, before
 *  it says the recording is kept on the phone and goes on. A try that failed (no
 *  connection, the engine down) says so at once; this is for an answer that never comes. */
export const HELD_AFTER_MS = 30_000

/** The words of the page once every recording is made. */
export interface DoneTexts {
  title: string
  waitingTitle: string
  line: string
}

/** Where a recording page reads what to record, and where it sends: the voice check, or one of
 *  the French grade ladder's own recordings (2026-12-02), recorded the same way. */
export interface RecordingSource {
  read: string
  takes: string
  /** Where the answer to "Did your throat stay easy?" goes; null when it is not asked. */
  answers: string | null
  title: string
  back: string
  done: DoneTexts
  /** The voice check: the training's day counts it at once, and "Do another check" is offered. */
  isCheck: boolean
  /** After each write: the training page reads the engine again once it has its answer. */
  afterSend?: (store: HealthDB, outboxId: string) => Promise<unknown>
}

export const CHECK_SOURCE: RecordingSource = {
  read: VOICE_CHECK, takes: VOICE_TAKES, answers: VOICE_ANSWERS, title: S.voice.title, back: S.voice.back,
  done: { title: S.voice.doneTitle, waitingTitle: S.voice.doneWaitingTitle, line: S.voice.doneLine },
  isCheck: true,
}

export type Phase =
  | { at: 'ready' }
  | { at: 'recording'; seconds: number; level: number | null }
  | { at: 'checking'; kind: TakeKind }
  | { at: 'verdict'; verdict: VoiceVerdict }
  | { at: 'held'; kind: TakeKind }
  | { at: 'refused'; kind: TakeKind }
  | { at: 'fault'; fault: RecorderFault }

/** The sound level bar's fill, 0 to 1: silence to full scale over 60 dB. */
export function meterFill(level: number | null): number {
  if (level === null) return 0
  return Math.max(0, Math.min(1, (level + 60) / 60))
}

/** The recording a phase is about, when it names one: the page stays on that recording
 *  while its answer is waited for, shown or missing. */
export function phaseKind(phase: Phase): TakeKind | null {
  if (phase.at === 'verdict') return phase.verdict.kind
  if (phase.at === 'checking' || phase.at === 'held' || phase.at === 'refused') return phase.kind
  return null
}

/** What the page does with the news of one waiting recording.
 *  `mine`: the page is waiting for this recording now (its ring or its "kept on the phone"
 *  note is on screen). News of another recording is taken up only while the page is idle,
 *  never under a running recording or another recording's verdict. */
export type Step =
  | { do: 'nothing' }
  | { do: 'hold' }
  | { do: 'refused' }
  | { do: 'ask_engine'; next: Phase | null }
  | { do: 'verdict'; verdict: VoiceVerdict; next: Phase | null }

export function stepFor(sent: TakeSent | undefined, phase: Phase, kind: TakeKind): Step {
  if (!sent || sent.state === 'on_its_way') return { do: 'nothing' }
  const mine = (phase.at === 'checking' || phase.at === 'held') && phase.kind === kind
  if (!mine && phase.at !== 'ready') return { do: 'nothing' }
  if (sent.state === 'kept') return mine && phase.at === 'checking' ? { do: 'hold' } : { do: 'nothing' }
  if (sent.state === 'refused') return { do: 'refused' }
  const ready: Phase | null = mine ? { at: 'ready' } : null
  if (!sent.verdict) return { do: 'ask_engine', next: ready }
  const verdict = sent.verdict
  // A rejected recording is always shown with its reasons. A limited one asks "keep or record
  // again" only while the owner is still on it; taken up later, it is listed with its note.
  const shown = verdict.status === 'rejected' || (mine && verdict.status === 'limited')
  return { do: 'verdict', verdict, next: shown ? { at: 'verdict', verdict } : ready }
}

function Reasons({ lines, testId }: { lines: readonly string[]; testId: string }) {
  return (
    <ul className="voice__reasons" data-testid={testId}>
      {lines.map((line) => <li key={line}>{line.charAt(0).toUpperCase() + line.slice(1)}.</li>)}
    </ul>
  )
}

function TakeList({ check, local }: { check: RecordingPlan; local: Local }) {
  return (
    <ol className="voice__list" data-testid="voice-takes">
      {check.takes.map((take) => {
        const status = listStatus(take, local)
        return (
          <li key={take.kind} data-status={status}>
            <span>{take.title}</span>
            <span className="caption">{S.voice.status[status]}</span>
          </li>
        )
      })}
    </ol>
  )
}

/** The question at the end of the check as the page shows it: the answer shown as chosen,
 *  and the line under it (lib: throatView). */
export interface ThroatShown {
  chosen: ThroatAnswer | null
  line: ThroatLine
}

function Throat({ shown, onAnswer }: { shown: ThroatShown; onAnswer: (answer: ThroatAnswer) => void }) {
  return (
    <section className="card group" data-testid="voice-throat">
      <h3 className="voice__title">{S.voice.throatQuestion}</h3>
      <div className="group">
        {THROAT_ANSWERS.map((answer) => (
          <button
            key={answer}
            className={`btn btn--gym ${shown.chosen === answer ? 'btn--primary' : 'btn--glass'}`}
            aria-pressed={shown.chosen === answer}
            data-testid={`voice-throat-${answer}`}
            onClick={() => onAnswer(answer)}
          >
            {S.voice.throatAnswers[answer]}
          </button>
        ))}
      </div>
      {shown.line === 'sending' && <p className="caption sending" data-testid="voice-throat-line"><Spinner />{S.voice.throatSending}</p>}
      {shown.line === 'kept' && <p className="caption" data-testid="voice-throat-line">{S.voice.throatKept}</p>}
      {shown.line === 'held' && <p className="note" data-testid="voice-throat-line">{S.voice.throatHeld}</p>}
      {shown.line === 'refused' && <p className="alert" data-testid="voice-throat-line">{S.voice.throatRefused}</p>}
    </section>
  )
}

export interface VoiceBodyProps {
  check: RecordingPlan | undefined
  local: Local
  phase: Phase
  loading: boolean
  /** The question at the end of the check; null when it is not asked. */
  throat: ThroatShown | null
  onThroat: (answer: ThroatAnswer) => void
  onRecord: () => void
  onStop: () => void
  onKeep: () => void
  onAgain: (kind: TakeKind) => void
  onGoOn: () => void
  onDone: () => void
  /** "Do another check": the voice check only. */
  onAnother?: () => void
  /** The words once every recording is made; the voice check's by default. */
  done?: DoneTexts
}

function Controls({ take, phase, p }: { take: VoiceTakePlan; phase: Phase; p: VoiceBodyProps }) {
  const again = () => p.onAgain(take.kind)
  switch (phase.at) {
    case 'recording': {
      const left = Math.ceil(take.min_seconds - phase.seconds)
      return (
        <div className="group" data-testid="voice-recording">
          <p className="voice__clock" aria-live="off">{`${S.voice.recordingNow} · ${S.voice.seconds(Math.floor(phase.seconds))}`}</p>
          <div className="meter" role="img" aria-label={S.voice.meter}>
            <span style={{ width: `${Math.round(meterFill(phase.level) * 100)}%` }} />
          </div>
          {take.stops_itself
            ? <p className="caption">{S.voice.stopsItself}</p>
            : (
              <button className="btn btn--primary btn--gym" data-testid="voice-stop" disabled={left > 0} onClick={p.onStop}>
                {left > 0 ? S.voice.stopAfter(left) : S.voice.stop}
              </button>
            )}
        </div>
      )
    }
    case 'checking':
      return <p className="caption sending" data-testid="voice-checking"><Spinner />{S.voice.checking}</p>
    case 'verdict':
      return phase.verdict.status === 'rejected' ? (
        <div className="group" data-testid="voice-rejected">
          <p className="alert">{S.voice.rejected}</p>
          <Reasons lines={phase.verdict.reasons} testId="voice-reasons" />
          <button className="btn btn--primary btn--gym" data-testid="voice-again" onClick={again}>{S.voice.again}</button>
        </div>
      ) : (
        <div className="group" data-testid="voice-limited">
          <p className="note">{S.voice.limited}</p>
          <Reasons lines={phase.verdict.warnings} testId="voice-warnings" />
          <div className="pair">
            <button className="btn btn--glass btn--gym" data-testid="voice-again" onClick={again}>{S.voice.again}</button>
            <button className="btn btn--primary btn--gym" data-testid="voice-keep" onClick={p.onKeep}>{S.voice.keep}</button>
          </div>
        </div>
      )
    case 'held':
      return (
        <div className="group" data-testid="voice-held">
          <p className="note">{S.voice.held}</p>
          <button className="btn btn--primary btn--gym" data-testid="voice-go-on" onClick={p.onGoOn}>{S.voice.goOn}</button>
        </div>
      )
    case 'refused':
      return (
        <div className="group" data-testid="voice-refused">
          <p className="alert">{S.voice.refused}</p>
          <button className="btn btn--primary btn--gym" data-testid="voice-again" onClick={again}>{S.voice.again}</button>
        </div>
      )
    case 'fault':
      return (
        <div className="group" data-testid="voice-fault">
          <p className="alert">{S.voice.faults[phase.fault]}</p>
          <button className="btn btn--primary btn--gym" data-testid="voice-record" onClick={p.onRecord}>{S.voice.record}</button>
        </div>
      )
    default:
      return <button className="btn btn--primary btn--gym" data-testid="voice-record" onClick={p.onRecord}>{S.voice.record}</button>
  }
}

/** The page's content for one state: drawn without a microphone in the tests. */
export function VoiceCheckBody(p: VoiceBodyProps) {
  const { check, local, phase } = p
  if (!check) return p.loading ? null : <p className="caption" data-testid="voice-needs-engine">{S.voice.needsEngine}</p>
  // A recording the phase is about is still the current one: also a stored one whose
  // verdict is on screen, and one whose answer is waited for.
  const named = phaseKind(phase)
  const take = (named && check.takes.find((t) => t.kind === named)) || nextTake(check, local)
  if (!take) {
    const waiting = waitingCount(check, local)
    const done = p.done ?? CHECK_SOURCE.done
    return (
      <div className="group" data-testid="voice-done">
        <section className="card group">
          <h3 className="voice__title">{waiting > 0 ? done.waitingTitle : done.title}</h3>
          <p className="caption" data-testid="voice-done-line">{waiting > 0 ? S.voice.doneWaiting(waiting) : done.line}</p>
          {check.baseline && (
            <p className="note">{S.voice.range(check.baseline.days, check.baseline.needed, check.baseline.language)}</p>
          )}
        </section>
        {p.throat && <Throat shown={p.throat} onAnswer={p.onThroat} />}
        <TakeList check={check} local={local} />
        <div className="pair">
          {p.onAnother && (
            <button className="btn btn--glass btn--gym" data-testid="voice-another" onClick={p.onAnother}>{S.voice.another}</button>
          )}
          <button className="btn btn--primary btn--gym" data-testid="voice-finish" onClick={p.onDone}>{S.voice.done}</button>
        </div>
      </div>
    )
  }
  const at = check.takes.findIndex((t) => t.kind === take.kind) + 1
  return (
    <div className="group" data-testid="voice-check">
      <p className="caption">{S.voice.intro}</p>
      <section className="card group" aria-label={S.voice.distance}>
        <h3 className="eyebrow">{S.voice.distance}</h3>
        <p className="voice__words">{check.distance}</p>
      </section>
      <TakeList check={check} local={local} />
      <section className="card group" data-testid="voice-take" data-kind={take.kind}>
        <h3 className="eyebrow">{S.voice.recordingOf(at, check.takes.length)}</h3>
        <p className="voice__title">{take.title}</p>
        <p className="voice__words">{take.position}</p>
        <p className="voice__words">{take.task}</p>
        {take.text && (
          <div className="group">
            <span className="eyebrow">{S.voice.readThis}</span>
            <p className="voice__text" lang={take.language ?? undefined} data-testid="voice-text">{take.text}</p>
          </div>
        )}
        <Controls take={take} phase={phase} p={p} />
      </section>
    </div>
  )
}

type WaitingTakes = Partial<Record<TakeKind, Waiting>>

function without<K extends string, V>(from: Partial<Record<K, V>>, key: K): Partial<Record<K, V>> {
  const next = { ...from }
  delete next[key]
  return next
}

/** The voice check's page, or one of the French grade ladder's recordings (`source`). */
export function VoiceCheckScreen({ source = CHECK_SOURCE }: { source?: RecordingSource }) {
  const { store, ctx, go } = useApp()
  const today = localDay()
  const view = useCached<RecordingPlan>(store, source.read, null, ctx, { today: true })
  const engine = view.data && view.data.date === today ? view.data : undefined
  const [another, setAnother] = useState(false)
  const [minted, setMinted] = useState(() => ulid())
  const [local, setLocal] = useState<Local>({})
  const [waiting, setWaiting] = useState<WaitingTakes>({})
  const [phase, setPhase] = useState<Phase>({ at: 'ready' })
  const [throatSent, setThroatSent] = useState<ThroatSent | null>(null)
  const recording = useRef<Recording | null>(null)
  const started = useRef(0)
  const current = useRef<VoiceTakePlan | null>(null)
  // "Do another check": the same page with every recording to do again, under a new id.
  const check = engine && another
    ? { ...engine, session_id: null, done: false, takes: engine.takes.map((t) => ({ ...t, status: 'to_record' as const, warnings: [], take_id: null })) }
    : engine
  const sessionId = sessionIdFor(check, minted)
  const question = source.answers ? throatQuestion(engine, sessionId, another) : null
  // Where the answer given in this visit stands, by its outbox item.
  const throatState = useLiveQuery(
    async () => (throatSent ? writeState(store, throatSent.outboxId) : undefined),
    [store, throatSent],
  )
  // Where every waiting recording stands, by its outbox item: an answer is read only
  // against the item it was sent as.
  const news = useLiveQuery(async () => {
    const out: Record<string, TakeSent> = {}
    for (const item of Object.values(waiting)) {
      if (item) out[item.outboxId] = await takeSent(store, item)
    }
    return out
  }, [store, waiting], {} as Record<string, TakeSent>)

  const stop = async () => {
    const active = recording.current
    const take = current.current
    recording.current = null
    if (!active || !take) return
    const kind = take.kind
    setPhase({ at: 'checking', kind })
    try {
      const done = await active.stop()
      const sent = await sendTake(store, sessionId, kind, done, new Date(), source.takes)
      if (source.afterSend) await source.afterSend(store, sent.outboxId)
      setLocal((was) => ({ ...was, [kind]: 'sent' }))
      setWaiting((was) => ({ ...was, [kind]: sent }))
    } catch (err) {
      setPhase({ at: 'fault', fault: err instanceof RecorderError ? err.fault : 'no_sound' })
    }
  }
  const stopRef = useRef(stop)
  stopRef.current = stop

  const record = async () => {
    const take = check ? nextTake(check, local) : null
    if (!take || recording.current) return
    current.current = take
    try {
      recording.current = await startRecording({
        onLevel: (level) => setPhase((was) => (was.at === 'recording' ? { ...was, level } : was)),
      })
      started.current = performance.now()
      setPhase({ at: 'recording', seconds: 0, level: null })
    } catch (err) {
      setPhase({ at: 'fault', fault: err instanceof RecorderError ? err.fault : 'not_supported' })
    }
  }

  // The clock of a running recording; it ends by itself at its longest.
  useEffect(() => {
    if (phase.at !== 'recording') return
    const timer = setInterval(() => {
      const seconds = (performance.now() - started.current) / 1000
      const take = current.current
      if (take && seconds >= take.max_seconds) void stopRef.current()
      else setPhase((was) => (was.at === 'recording' ? { ...was, seconds } : was))
    }, 200)
    return () => clearInterval(timer)
  }, [phase.at])

  // The news of the waiting recordings, one at a time (lib: stepFor).
  const readAgain = view.again
  useEffect(() => {
    for (const kind of Object.keys(waiting) as TakeKind[]) {
      const item = waiting[kind]
      const step = item ? stepFor(news[item.outboxId], phase, kind) : { do: 'nothing' as const }
      if (step.do === 'nothing') continue
      if (step.do === 'hold') {
        setPhase({ at: 'held', kind })
        return
      }
      // Answered or refused: the recording is no longer waited for.
      setWaiting((was) => without(was, kind))
      if (step.do === 'refused') {
        setLocal((was) => without(was, kind))
        setPhase({ at: 'refused', kind })
        return
      }
      if (step.do === 'ask_engine') setLocal((was) => without(was, kind))
      else setLocal((was) => ({ ...was, [kind]: step.verdict }))
      if (step.next) setPhase(step.next)
      readAgain()
      return
    }
  }, [news, waiting, phase, readAgain])

  // The engine took the answer: read the check again, so the answer shows as kept. Once per
  // answer, whatever the read itself changes.
  const reread = useRef<string | null>(null)
  useEffect(() => {
    if (!throatSent || throatState !== 'answered' || reread.current === throatSent.outboxId) return
    reread.current = throatSent.outboxId
    readAgain()
  }, [throatSent, throatState, readAgain])

  const answerThroat = async (throat: ThroatAnswer) => {
    if (!question || !source.answers) return
    const outboxId = await sendAnswer(store, question.sessionId, throat, new Date(), source.answers)
    if (source.afterSend) await source.afterSend(store, outboxId)
    setThroatSent({ sessionId: question.sessionId, throat, outboxId })
  }

  // No answer and no failed try: the recording stays in the outbox, and the page goes on.
  const checking = phase.at === 'checking' ? phase.kind : null
  useEffect(() => {
    if (!checking) return
    const timer = setTimeout(
      () => setPhase((was) => (was.at === 'checking' && was.kind === checking ? { at: 'held', kind: checking } : was)),
      HELD_AFTER_MS,
    )
    return () => clearTimeout(timer)
  }, [checking])

  // Every take of today's check recorded on the phone, sent or still waiting: the voice
  // training's list counts the check at once (lib/voiceTraining.ts). The voice check only.
  const allRecorded = !!check && !nextTake(check, local)
  useEffect(() => {
    if (allRecorded && source.isCheck) void markCheckRecorded(store, today)
  }, [allRecorded, store, today, source.isCheck])

  // Leaving the page ends a running recording and lets the microphone go.
  useEffect(() => () => recording.current?.cancel(), [])

  return (
    <div className="screen train" data-testid="voice">
      <div className="sky" aria-hidden="true" />
      <Head title={source.title} back={source.back} onBack={() => go('/training/voice')} />
      <Freshness view={view} />
      <VoiceCheckBody
        check={check} local={local} phase={phase} loading={view.state === 'loading'}
        throat={question ? throatView(question, throatSent, throatState) : null}
        onThroat={(answer) => void answerThroat(answer)}
        onRecord={() => void record()} onStop={() => void stop()}
        onKeep={() => setPhase({ at: 'ready' })}
        // A stored (limited) recording counts as recorded; recording it again makes it to do.
        onAgain={(kind) => {
          setLocal((was) => ({ ...was, [kind]: toRecordAgain(kind) }))
          setPhase({ at: 'ready' })
        }}
        onGoOn={() => setPhase({ at: 'ready' })}
        onDone={() => go('/training/voice')}
        done={source.done}
        onAnother={source.isCheck ? () => {
          setMinted(ulid())
          setLocal({})
          setWaiting({})
          setThroatSent(null)
          setAnother(true)
          setPhase({ at: 'ready' })
        } : undefined}
      />
    </div>
  )
}
