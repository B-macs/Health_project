// The voice check's page in each state, drawn to HTML without a browser or a microphone
// (react-dom/server), from the engine's own plan (dev/voice_fixture.json). The recording
// itself is lib/recorder.test.ts; the page in a browser is e2e/voice.spec.ts.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import { AppStateProvider, type AppState } from '../lib/appState'
import type { Local, TakeSent, VoiceCheck, VoiceVerdict } from '../lib/voice'
import { S } from '../strings'
import { VoiceCheckBody, VoiceTile, meterFill, phaseKind, stepFor, tileLine, type Phase, type VoiceBodyProps } from './Voice'

const LOCAL = '2026-12-01'

function state(): AppState {
  return {
    store: new HealthDB(`voice-screen-${Math.random()}`), ctx: { key: 'k', engineDown: false },
    reduced: true, pick: null, showDay: () => undefined, go: () => undefined,
  }
}
const draw = (node: ReactNode) => renderToStaticMarkup(<AppStateProvider value={state()}>{node}</AppStateProvider>)
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ')
const nothing = () => undefined

function body(over: Partial<VoiceBodyProps> = {}): string {
  const props: VoiceBodyProps = {
    check: fx.voiceCheck(LOCAL, fx.newRun()), local: {}, phase: { at: 'ready' }, loading: false,
    throat: null, onThroat: nothing,
    onRecord: nothing, onStop: nothing, onKeep: nothing, onAgain: nothing, onGoOn: nothing, onDone: nothing, onAnother: nothing,
    ...over,
  }
  return draw(<VoiceCheckBody {...props} />)
}
const verdict = (kind: VoiceVerdict['kind'], status: VoiceVerdict['status'], lines: string[] = []): VoiceVerdict => ({
  take_id: `t-${kind}`, kind, status, reasons: status === 'rejected' ? lines : [], warnings: status === 'limited' ? lines : [],
  stored: status !== 'rejected', already_stored: false,
})
const usable = (kinds: VoiceVerdict['kind'][]): Local => Object.fromEntries(kinds.map((k) => [k, verdict(k, 'usable')]))
/** The recordings of a check, in the engine's order (dev/voice_fixture.json is the engine's own plan). */
const KINDS = fx.voiceCheck(LOCAL, fx.newRun()).takes.map((t) => t.kind)

describe('the voice check before a recording', () => {
  it('opens on the room, with the distance and the engine’s words', () => {
    const html = body()
    const check = fx.voiceCheck(LOCAL, fx.newRun())
    expect(html).toMatch(/data-testid="voice-take" data-kind="room"/)
    expect(text(html)).toContain(S.voice.recordingOf(1, check.takes.length))
    expect(text(html)).toContain(check.distance)
    expect(text(html)).toContain(check.takes[0].position)
    expect(text(html)).toContain(check.takes[0].task)
    expect(html).toMatch(/data-testid="voice-record"/)
    expect(html).not.toMatch(/data-testid="voice-text"/)
  })

  it('lists the recordings the engine asks for and where each stands', () => {
    const html = body({ local: usable(['room']) })
    // A check reads one language; the mock's plan is the engine's for a first check: English.
    expect(KINDS).toEqual(['room', 'vowel', 'reading_en', 'reading_carried_en'])
    expect((html.match(/<li /g) ?? []).length).toBe(KINDS.length)
    expect((html.match(/data-status="usable"/g) ?? []).length).toBe(1)
    expect((html.match(/data-status="to_record"/g) ?? []).length).toBe(KINDS.length - 1)
  })

  it('shows every reading text in its own language', () => {
    const check = fx.voiceCheck(LOCAL, fx.newRun())
    expect(check.takes.slice(2).map((t) => t.language)).toEqual(['en', 'en'])
    for (const at of [2, 3]) {
      const html = body({ local: usable(KINDS.slice(0, at)) })
      expect(html).toMatch(/data-testid="voice-text"/)
      expect(html).toContain(`lang="${check.takes[at].language}"`)
      expect(text(html)).toContain(check.takes[at].text!)
      expect(text(html)).toContain(check.takes[at].title)
    }
  })

  it('says it needs the engine when there is no plan, and nothing while it loads', () => {
    expect(text(body({ check: undefined }))).toContain(S.voice.needsEngine)
    expect(body({ check: undefined, loading: true })).toBe('')
  })
})

describe('the voice check while a recording runs', () => {
  const recording = (seconds: number, level: number | null = -20): Phase => ({ at: 'recording', seconds, level })

  it('the room recording says it stops by itself and has no Stop', () => {
    const html = body({ phase: recording(1.2) })
    expect(text(html)).toContain(S.voice.stopsItself)
    expect(html).not.toMatch(/data-testid="voice-stop"/)
    expect(text(html)).toContain(`${S.voice.recordingNow} · ${S.voice.seconds(1)}`)
  })

  it('a reading cannot be stopped before its shortest length', () => {
    const local = usable(['room', 'vowel'])
    const early = body({ local, phase: recording(4.3) })
    expect(early).toMatch(/data-testid="voice-stop" disabled=""/)
    expect(text(early)).toContain(S.voice.stopAfter(8))
    const late = body({ local, phase: recording(12.4) })
    expect(late).toMatch(/data-testid="voice-stop"/)
    expect(late).not.toMatch(/data-testid="voice-stop" disabled/)
    expect(text(late)).toContain(S.voice.stop)
  })

  it('draws the sound level as a bar, and judges nothing', () => {
    expect(meterFill(null)).toBe(0)
    expect(meterFill(-60)).toBe(0)
    expect(meterFill(-30)).toBeCloseTo(0.5)
    expect(meterFill(0)).toBe(1)
    expect(meterFill(6)).toBe(1)
    expect(body({ phase: recording(1, -30) })).toMatch(/style="width:50%"/)
  })
})

describe('the voice check after a recording', () => {
  it('shows a turning ring while the engine checks it, and stays on that recording', () => {
    // The recording is sent ("not checked yet"), and the page does not move on under it.
    const html = body({ local: { room: 'sent' }, phase: { at: 'checking', kind: 'room' } })
    expect(html).toMatch(/data-testid="voice-take" data-kind="room"/)
    expect(html).toMatch(/data-testid="voice-checking"/)
    expect(html).toMatch(/data-testid="spinner"/)
    expect(html).not.toMatch(/data-testid="voice-record"/)
    expect(text(html)).toContain(S.voice.status.sent)
  })

  it('a rejected recording stays on screen with the engine’s reasons and one way on: record again', () => {
    const local: Local = { ...usable(['room']), vowel: verdict('vowel', 'rejected', [fx.VOICE_REASON]) }
    const html = body({ local, phase: { at: 'verdict', verdict: local.vowel as VoiceVerdict } })
    expect(html).toMatch(/data-testid="voice-take" data-kind="vowel"/)
    expect(text(html)).toContain(S.voice.rejected)
    expect(text(html)).toContain('It holds 0.8 s of voice; it needs 1.5 s.')
    expect(html).toMatch(/data-testid="voice-again"/)
    expect(html).not.toMatch(/data-testid="voice-keep"/)
  })

  it('a limited recording is kept or recorded again, and stays the current one until then', () => {
    const local: Local = { ...usable(['room']), vowel: verdict('vowel', 'limited', [fx.VOICE_WARNING]) }
    const html = body({ local, phase: { at: 'verdict', verdict: local.vowel as VoiceVerdict } })
    expect(html).toMatch(/data-testid="voice-take" data-kind="vowel"/)
    expect(text(html)).toContain(S.voice.limited)
    expect(text(html)).toContain('The phone did not confirm that its voice processing was off')
    expect(html).toMatch(/data-testid="voice-keep"/)
    expect(html).toMatch(/data-testid="voice-again"/)
    expect(body({ local })).toMatch(/data-testid="voice-take" data-kind="reading_en"/)
  })

  it('says a recording is kept on the phone when it could not be sent, and never calls it recorded', () => {
    const local: Local = { room: 'sent' }
    const html = body({ local, phase: { at: 'held', kind: 'room' } })
    expect(html).toMatch(/data-testid="voice-take" data-kind="room"/)
    expect(text(html)).toContain(S.voice.held)
    expect(html).toMatch(/data-testid="voice-go-on"/)
    // After "Go on" the page asks for the next recording; the first is listed as not checked.
    const on = body({ local })
    expect(on).toMatch(/data-testid="voice-take" data-kind="vowel"/)
    expect((on.match(/data-status="sent"/g) ?? []).length).toBe(1)
    expect((on.match(/data-status="usable"/g) ?? []).length).toBe(0)
    expect(text(on)).toContain(S.voice.status.sent)
  })

  it('words each fault of the microphone, and a recording the engine did not take', () => {
    for (const fault of ['not_supported', 'mic_refused', 'bluetooth', 'no_sound'] as const) {
      expect(text(body({ phase: { at: 'fault', fault } }))).toContain(S.voice.faults[fault])
    }
    const refused = body({ local: usable(['room']), phase: { at: 'refused', kind: 'vowel' } })
    expect(text(refused)).toContain(S.voice.refused)
    expect(refused).toMatch(/data-testid="voice-take" data-kind="vowel"/)
    expect(refused).toMatch(/data-testid="voice-again"/)
  })
})

describe('the news of a recording that was sent', () => {
  const answered = (v: VoiceVerdict | null): TakeSent => ({ state: 'answered', verdict: v })
  const checking: Phase = { at: 'checking', kind: 'vowel' }
  const held: Phase = { at: 'held', kind: 'vowel' }
  const ready: Phase = { at: 'ready' }

  it('changes nothing while it is on its way, or when there is no news', () => {
    expect(stepFor({ state: 'on_its_way' }, checking, 'vowel')).toEqual({ do: 'nothing' })
    expect(stepFor(undefined, checking, 'vowel')).toEqual({ do: 'nothing' })
  })

  it('says "kept on the phone" as soon as a try to send has failed', () => {
    expect(stepFor({ state: 'kept' }, checking, 'vowel')).toEqual({ do: 'hold' })
    // Said once: the note is already on screen, or the page has gone on.
    expect(stepFor({ state: 'kept' }, held, 'vowel')).toEqual({ do: 'nothing' })
    expect(stepFor({ state: 'kept' }, ready, 'vowel')).toEqual({ do: 'nothing' })
  })

  it('moves on from a usable recording, and shows a limited or a rejected one', () => {
    const ok = verdict('vowel', 'usable')
    const note = verdict('vowel', 'limited', [fx.VOICE_WARNING])
    const no = verdict('vowel', 'rejected', [fx.VOICE_REASON])
    expect(stepFor(answered(ok), checking, 'vowel')).toEqual({ do: 'verdict', verdict: ok, next: { at: 'ready' } })
    expect(stepFor(answered(note), checking, 'vowel')).toEqual({ do: 'verdict', verdict: note, next: { at: 'verdict', verdict: note } })
    expect(stepFor(answered(no), checking, 'vowel')).toEqual({ do: 'verdict', verdict: no, next: { at: 'verdict', verdict: no } })
  })

  it('takes up an answer that comes while the "kept on the phone" note is on screen', () => {
    const ok = verdict('vowel', 'usable')
    expect(stepFor(answered(ok), held, 'vowel')).toEqual({ do: 'verdict', verdict: ok, next: { at: 'ready' } })
  })

  it('takes up a late answer after the page went on: a rejected one is asked for again', () => {
    const ok = verdict('vowel', 'usable')
    const note = verdict('vowel', 'limited', [fx.VOICE_WARNING])
    const no = verdict('vowel', 'rejected', [fx.VOICE_REASON])
    // Usable or limited: listed, and the page stays where it is.
    expect(stepFor(answered(ok), ready, 'vowel')).toEqual({ do: 'verdict', verdict: ok, next: null })
    expect(stepFor(answered(note), ready, 'vowel')).toEqual({ do: 'verdict', verdict: note, next: null })
    // Rejected: back on that recording, with the engine's reasons.
    expect(stepFor(answered(no), ready, 'vowel')).toEqual({ do: 'verdict', verdict: no, next: { at: 'verdict', verdict: no } })
    const html = body({
      local: { ...usable(['room', 'reading_en']), vowel: no }, phase: { at: 'verdict', verdict: no },
    })
    expect(html).toMatch(/data-testid="voice-take" data-kind="vowel"/)
    expect(html).toMatch(/data-testid="voice-rejected"/)
  })

  it('never takes up a late answer under a running recording or another recording’s verdict', () => {
    const no = verdict('vowel', 'rejected', [fx.VOICE_REASON])
    const busy: Phase[] = [
      { at: 'recording', seconds: 2, level: -20 }, { at: 'checking', kind: 'reading_fr' }, { at: 'held', kind: 'reading_fr' },
      { at: 'verdict', verdict: verdict('reading_fr', 'limited') }, { at: 'refused', kind: 'reading_fr' }, { at: 'fault', fault: 'no_sound' },
    ]
    for (const phase of busy) expect(stepFor(answered(no), phase, 'vowel')).toEqual({ do: 'nothing' })
  })

  it('asks for the recording again when the engine refused the request', () => {
    expect(stepFor({ state: 'refused' }, checking, 'vowel')).toEqual({ do: 'refused' })
    expect(stepFor({ state: 'refused' }, ready, 'vowel')).toEqual({ do: 'refused' })
  })

  it('asks the engine where the recording stands when its answer is no longer at hand', () => {
    expect(stepFor(answered(null), checking, 'vowel')).toEqual({ do: 'ask_engine', next: { at: 'ready' } })
    expect(stepFor(answered(null), ready, 'vowel')).toEqual({ do: 'ask_engine', next: null })
  })

  it('names the recording a phase is about', () => {
    expect(phaseKind({ at: 'ready' })).toBeNull()
    expect(phaseKind({ at: 'recording', seconds: 1, level: null })).toBeNull()
    expect(phaseKind({ at: 'fault', fault: 'bluetooth' })).toBeNull()
    expect(phaseKind(checking)).toBe('vowel')
    expect(phaseKind(held)).toBe('vowel')
    expect(phaseKind({ at: 'refused', kind: 'reading_en' })).toBe('reading_en')
    expect(phaseKind({ at: 'verdict', verdict: verdict('room', 'limited') })).toBe('room')
  })
})

describe('the voice check when every recording is recorded', () => {
  const all = usable(KINDS)

  it('says it is saved, with the days counted for the owner’s own range', () => {
    const html = body({ local: all })
    expect(html).toMatch(/data-testid="voice-done"/)
    expect(text(html)).toContain(S.voice.doneTitle)
    expect(text(html)).toContain(S.voice.range(0, 5, 'English'))
    expect(text(html)).toContain('English: day 0 of 5 for your own normal range')
    expect(html).toMatch(/data-testid="voice-finish"/)
    expect(html).toMatch(/data-testid="voice-another"/)
    expect(html).not.toMatch(/data-testid="voice-record"/)
  })

  it('does not call a recording stored while it still waits on the phone', () => {
    const one = body({ local: { ...usable(KINDS.slice(0, -1)), [KINDS[KINDS.length - 1]]: 'sent' } })
    expect(one).toMatch(/data-testid="voice-done"/)
    expect(text(one)).toContain(S.voice.doneWaitingTitle)
    expect(text(one)).toContain(S.voice.doneWaiting(1))
    expect(text(one)).not.toContain(S.voice.doneLine)
    expect((one.match(/data-status="sent"/g) ?? []).length).toBe(1)
    const every = body({ local: Object.fromEntries(KINDS.map((k) => [k, 'sent' as const])) })
    expect(text(every)).toContain(S.voice.doneWaiting(KINDS.length))
    expect(S.voice.doneWaiting(1)).toMatch(/^One recording waits/)
    expect(S.voice.doneWaiting(2)).toMatch(/^2 recordings wait/)
  })

  it('counts the days as a range that is set once there are enough', () => {
    expect(S.voice.range(2, 5)).toBe('Day 2 of 5 for your own normal range')
    expect(S.voice.range(5, 5)).toBe('Your own normal range is set (5 days)')
    // Each language has its own count, and the line names the language.
    expect(S.voice.range(2, 5, 'French')).toBe('French: day 2 of 5 for your own normal range')
    expect(S.voice.range(5, 5, 'English')).toBe('English: your own normal range is set (5 days)')
    expect(S.voice.range(1, 5, null)).toBe('Day 1 of 5 for your own normal range')
  })
})

describe('the question at the end of a check', () => {
  const all = () => usable(KINDS)
  const pressed = (html: string) =>
    [...html.matchAll(/aria-pressed="true"[^>]*data-testid="voice-throat-([a-z_]+)"/g)].map((m) => m[1])

  it('asks how the throat felt, with the voice app’s three answers and none chosen', () => {
    const html = body({ local: all(), throat: { chosen: null, line: null } })
    expect(html).toMatch(/data-testid="voice-throat"/)
    expect(text(html)).toContain(S.voice.throatQuestion)
    for (const answer of ['easy', 'slightly_tight', 'tight']) {
      expect(html).toContain(`data-testid="voice-throat-${answer}"`)
      expect(text(html)).toContain(S.voice.throatAnswers[answer])
    }
    expect(pressed(html)).toEqual([])
    expect(html).not.toMatch(/data-testid="voice-throat-line"/)
  })

  it('shows the answer chosen, and says when it is kept', () => {
    const html = body({ local: all(), throat: { chosen: 'slightly_tight', line: 'kept' } })
    expect(pressed(html)).toEqual(['slightly_tight'])
    expect(text(html)).toContain(S.voice.throatKept)
  })

  it('never calls an answer kept while it is on its way or waits on the phone', () => {
    const sending = body({ local: all(), throat: { chosen: 'easy', line: 'sending' } })
    expect(text(sending)).toContain(S.voice.throatSending)
    expect(text(sending)).not.toContain(S.voice.throatKept)
    const held = body({ local: all(), throat: { chosen: 'easy', line: 'held' } })
    expect(text(held)).toContain(S.voice.throatHeld)
    expect(text(held)).not.toContain(S.voice.throatKept)
  })

  it('asks again when the engine did not take the answer', () => {
    const html = body({ local: all(), throat: { chosen: null, line: 'refused' } })
    expect(text(html)).toContain(S.voice.throatRefused)
    expect(pressed(html)).toEqual([])
  })

  it('is not on the page while recordings are still to do, nor when the engine does not ask it', () => {
    expect(body({ throat: { chosen: null, line: null } })).not.toMatch(/data-testid="voice-throat"/)
    expect(body({ local: all(), throat: null })).not.toMatch(/data-testid="voice-throat"/)
  })
})

describe('the voice tile', () => {
  it('says what the check is, how far today’s is, or that it is done', () => {
    const run = fx.newRun()
    expect(tileLine(undefined)).toBe(S.voice.tileOpen)
    expect(tileLine(fx.voiceCheck(LOCAL, run))).toBe(S.voice.tileOpenWith(4, 3))
    expect(S.voice.tileOpenWith(6, 5)).toBe('6 short recordings, about 5 minutes')
    // An answer kept from before the engine sent the length: the line without numbers.
    expect(tileLine({ ...fx.voiceCheck(LOCAL, run), about_minutes: undefined as unknown as number })).toBe(S.voice.tileOpen)
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set())
    expect(tileLine(fx.voiceCheck(LOCAL, run))).toBe(S.voice.tileStarted(1, KINDS.length))
    for (const kind of KINDS.slice(1)) {
      fx.voiceTake({ session_id: 'check-00000001', take_id: `take-0000-${kind}`, kind, audio_wav_base64: 'AAAA' }, run, new Set())
    }
    expect(tileLine(fx.voiceCheck(LOCAL, run) as VoiceCheck)).toBe(S.voice.tileDone)
  })

  it('is a wide tile with its own name', () => {
    const html = draw(<VoiceTile />)
    expect(html).toMatch(/class="card tile tile--button tile--wide" data-testid="tile-voice"/)
    expect(text(html)).toContain(S.voice.title)
  })
})
