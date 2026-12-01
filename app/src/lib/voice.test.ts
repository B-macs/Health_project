// The voice check on the phone: which recording is next, and a recording on its way to the
// engine through the outbox, with ids the phone minted.
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import { drain, enqueue } from './outbox'
import { ULID } from './ulid'
import {
  THROAT_ANSWERS, VOICE_ANSWERS, VOICE_ANSWER_WRITE, VOICE_TAKES, VOICE_TAKE_WRITE, answerFor, isoWithOffset, listStatus,
  nextTake, recorded, sendAnswer, sendTake, sessionIdFor, takeBody, takeSent, throatQuestion, throatView, toRecordAgain,
  waitingCount, writeState,
  type Local, type ThroatSent, type VoiceCheck, type VoiceVerdict,
} from './voice'
import type { Take } from './recorder'

const LOCAL = '2026-12-01'
const check = () => fx.voiceCheck(LOCAL, fx.newRun())
const verdict = (kind: VoiceVerdict['kind'], status: VoiceVerdict['status']): VoiceVerdict => ({
  take_id: `t-${kind}`, kind, status, reasons: status === 'rejected' ? ['it is too quiet to measure'] : [],
  warnings: status === 'limited' ? ['the room is a little loud'] : [], stored: status !== 'rejected', already_stored: false,
})
const take: Take = {
  wav: new Uint8Array([82, 73, 70, 70, 1, 2, 3]), seconds: 4.2, sampleRate: 48000,
  capture: {
    device: 'iPhone Microphone', voice_processing_off: true, bluetooth: false,
    track_settings: { echoCancellation: false }, context_sample_rate_hz: 48000, clock_seconds: 4.21, app_version: '1.0 (abc)',
  },
}

describe('which recording is next', () => {
  it('is the first one in the engine’s order that is not recorded', () => {
    expect(nextTake(check(), {})?.kind).toBe('room')
    expect(nextTake(check(), { room: verdict('room', 'usable') })?.kind).toBe('vowel')
    expect(nextTake(check(), { room: verdict('room', 'usable'), vowel: verdict('vowel', 'limited') })?.kind).toBe('reading_en')
  })

  it('stays on a recording the engine rejected', () => {
    const local: Local = { room: verdict('room', 'usable'), vowel: verdict('vowel', 'rejected') }
    expect(nextTake(check(), local)?.kind).toBe('vowel')
    expect(recorded(check().takes[1], local)).toBe(false)
  })

  it('goes on past a recording that waits on the phone for its answer', () => {
    expect(nextTake(check(), { room: 'sent' })?.kind).toBe('vowel')
  })

  it('counts what the engine already stored today', () => {
    const run = fx.newRun()
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set())
    expect(nextTake(fx.voiceCheck(LOCAL, run), {})?.kind).toBe('vowel')
  })

  it('is none when every recording is recorded', () => {
    const local: Local = Object.fromEntries(check().takes.map((t) => [t.kind, verdict(t.kind, 'usable')]))
    expect(nextTake(check(), local)).toBeNull()
  })

  it('lets a stored recording be done again', () => {
    const run = fx.newRun()
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set(['voice_limited']))
    const again: Local = { room: { ...verdict('room', 'rejected'), reasons: [] } }
    expect(nextTake(fx.voiceCheck(LOCAL, run), again)?.kind).toBe('room')
  })
})

describe('a recording on its way to the engine', () => {
  it('carries the WAV as base64, the phone’s report and the phone’s own clock', () => {
    const at = new Date(2026, 11, 1, 18, 30, 5)
    const body = takeBody('check-1', 'take-1', 'vowel', take, at)
    expect(body.session_id).toBe('check-1')
    expect(body.take_id).toBe('take-1')
    expect(body.kind).toBe('vowel')
    expect(atob(body.audio_wav_base64)).toBe('RIFF\u0001\u0002\u0003')
    expect(body.capture).toEqual(take.capture)
    expect(body.captured_at).toMatch(/^2026-12-01T18:30:05[+-]\d\d:\d\d$/)
  })

  it('writes the offset of the phone’s own zone', () => {
    const at = new Date(2026, 5, 15, 9, 5, 7)
    const offset = -at.getTimezoneOffset()
    const sign = offset >= 0 ? '+' : '-'
    const hh = String(Math.trunc(Math.abs(offset) / 60)).padStart(2, '0')
    const mm = String(Math.abs(offset) % 60).padStart(2, '0')
    expect(isoWithOffset(at)).toBe(`2026-06-15T09:05:07${sign}${hh}:${mm}`)
  })

  it('goes into the outbox once, with an id of its own', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const now = new Date('2026-12-01T17:30:00Z')
    const { outboxId, takeId } = await sendTake(store, 'check-1', 'reading_en', take, now)
    const rows = await store.outbox.toArray()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toMatchObject({ id: outboxId, kind: VOICE_TAKE_WRITE, method: 'POST', path: VOICE_TAKES, state: 'waiting' })
    expect(takeId).toMatch(ULID)
    expect(takeId).not.toBe(outboxId)
    expect((rows[0].body as { take_id: string; session_id: string }).take_id).toBe(takeId)
    expect((rows[0].body as { session_id: string }).session_id).toBe('check-1')
  })

  it('mints a new id for each recording, so a second take of the same kind is a second take', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const a = await sendTake(store, 'check-1', 'vowel', take)
    const b = await sendTake(store, 'check-1', 'vowel', take)
    expect(a.takeId).not.toBe(b.takeId)
    expect(await store.outbox.count()).toBe(2)
  })
})

describe('the engine’s answer', () => {
  it('counts only when it is the answer to the recording just sent', () => {
    const room = verdict('room', 'usable')
    expect(answerFor(room, room.take_id)).toEqual(room)
    // The bug of 2026-11-30: the room's answer was still at hand when the held vowel was
    // sent, and the page read it as the vowel's verdict.
    expect(answerFor(room, 't-vowel')).toBeNull()
    expect(answerFor(room, null)).toBeNull()
    expect(answerFor(undefined, 't-vowel')).toBeNull()
  })
})

describe('where a sent recording stands', () => {
  const T0 = new Date('2026-12-01T17:30:00Z')
  /** An engine that answers every write with `status` and `body`. */
  const engine = (status: number, body: unknown) => async () =>
    new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
  const ctx = (fetchImpl: typeof fetch) => ({ key: 'k', engineDown: false, fetchImpl, now: () => T0 })

  it('is on its way until a try to send it has ended', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const sent = await sendTake(store, 'check-1', 'room', take, T0)
    expect(await takeSent(store, sent, T0)).toEqual({ state: 'on_its_way' })
    // Read from the keys alone: the answer does not depend on the recording's size.
    expect(await takeSent(store, sent, new Date(T0.getTime() + 60_000))).toEqual({ state: 'on_its_way' })
  })

  it('is kept on the phone once a try has failed, and is sent later', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const sent = await sendTake(store, 'check-1', 'room', take, T0)
    expect(await drain(store, ctx(engine(503, { error: 'engine_unavailable' }) as typeof fetch))).toBe('offline')
    expect(await takeSent(store, sent, T0)).toEqual({ state: 'kept' })
    expect(await store.outbox.count()).toBe(1)
  })

  it('is kept on the phone when a write before it in the queue could not be sent', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    await enqueue(store, { kind: 'other', method: 'POST', path: '/api/x', body: {} }, T0)
    expect(await drain(store, ctx(engine(503, { error: 'engine_unavailable' }) as typeof fetch))).toBe('offline')
    // The outbox sends in order: the take waits behind the write that did not get through.
    const later = new Date(T0.getTime() + 1000)
    const sent = await sendTake(store, 'check-1', 'room', take, later)
    expect(await takeSent(store, sent, later)).toEqual({ state: 'kept' })
  })

  it('is refused when the engine refuses the request itself', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const sent = await sendTake(store, 'check-1', 'room', take, T0)
    await drain(store, ctx(engine(422, { error: 'invalid_take: no_audio' }) as typeof fetch))
    expect(await takeSent(store, sent, T0)).toEqual({ state: 'refused' })
  })

  it('is answered with the engine’s verdict of this recording', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const sent = await sendTake(store, 'check-1', 'room', take, T0)
    const answer = { ...verdict('room', 'limited'), take_id: sent.takeId }
    expect(await drain(store, ctx(engine(200, answer) as typeof fetch))).toBe('done')
    expect(await takeSent(store, sent, T0)).toEqual({ state: 'answered', verdict: answer })
  })

  it('never reads another recording’s answer as this one’s', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    const room = await sendTake(store, 'check-1', 'room', take, T0)
    await drain(store, ctx(engine(200, { ...verdict('room', 'usable'), take_id: room.takeId }) as typeof fetch))
    // The answer at hand under that item is the room's: asked for as another recording's, it is none.
    expect(await takeSent(store, { outboxId: room.outboxId, takeId: 't-vowel' })).toEqual({ state: 'answered', verdict: null })
    // An item this run of the app never sent has no answer at hand.
    expect(await takeSent(store, { outboxId: 'never-sent', takeId: room.takeId })).toEqual({ state: 'answered', verdict: null })
  })
})

describe('a recording’s place in the list', () => {
  it('is the engine’s status until this visit knows more', () => {
    const run = fx.newRun()
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set(['voice_limited']))
    const stored = fx.voiceCheck(LOCAL, run)
    expect(listStatus(stored.takes[0], {})).toBe('limited')
    expect(listStatus(stored.takes[1], {})).toBe('to_record')
  })

  it('is "not checked yet" while the engine has not answered, never "recorded"', () => {
    const local: Local = { room: 'sent' }
    expect(listStatus(check().takes[0], local)).toBe('sent')
    expect(waitingCount(check(), local)).toBe(1)
    expect(waitingCount(check(), { room: verdict('room', 'usable') })).toBe(0)
  })

  it('is this visit’s verdict once the engine answered', () => {
    expect(listStatus(check().takes[0], { room: verdict('room', 'usable') })).toBe('usable')
    expect(listStatus(check().takes[0], { room: verdict('room', 'limited') })).toBe('limited')
    expect(listStatus(check().takes[0], { room: verdict('room', 'rejected') })).toBe('to_record')
  })

  it('is to record again when the owner asks for it, also for a stored recording', () => {
    const run = fx.newRun()
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set(['voice_limited']))
    const stored = fx.voiceCheck(LOCAL, run)
    const again: Local = { room: toRecordAgain('room') }
    expect(listStatus(stored.takes[0], again)).toBe('to_record')
    expect(nextTake(stored, again)?.kind).toBe('room')
  })
})

describe('the check’s id', () => {
  it('is the one the engine says is in progress today, else the one this visit minted', () => {
    const run = fx.newRun()
    expect(sessionIdFor(fx.voiceCheck(LOCAL, run), 'minted-1')).toBe('minted-1')
    fx.voiceTake({ session_id: 'check-00000001', take_id: 'take-00000001', kind: 'room', audio_wav_base64: 'AAAA' }, run, new Set())
    expect(sessionIdFor(fx.voiceCheck(LOCAL, run), 'minted-1')).toBe('check-00000001')
    expect(sessionIdFor(undefined, 'minted-1')).toBe('minted-1')
  })
})

describe('the question at the end of a check', () => {
  const T0 = new Date('2026-12-01T17:40:00Z')
  const done = (throat: VoiceCheck['throat']): VoiceCheck => ({ ...check(), done: true, session_id: null, throat })

  it('has the voice app’s three answers, in its order', () => {
    expect(THROAT_ANSWERS).toEqual(['easy', 'slightly_tight', 'tight'])
  })

  it('is not asked by an engine from before it, nor from an answer kept from then', () => {
    expect(throatQuestion(undefined, 'visit-1', false)).toBeNull()
    const old: Partial<VoiceCheck> = { ...check() }
    delete old.throat
    expect(throatQuestion(old as VoiceCheck, 'visit-1', false)).toBeNull()
  })

  it('is about the engine’s finished check, with the answer the engine has', () => {
    expect(throatQuestion(done({ session_id: 'check-1', answer: null }), 'visit-1', false))
      .toEqual({ sessionId: 'check-1', stored: null })
    expect(throatQuestion(done({ session_id: 'check-1', answer: 'tight' }), 'visit-1', false))
      .toEqual({ sessionId: 'check-1', stored: 'tight' })
  })

  it('is about this visit’s check while the engine has not finished it: its takes may be on their way', () => {
    expect(throatQuestion(check(), 'visit-1', false)).toEqual({ sessionId: 'visit-1', stored: null })
  })

  it('after "Do another check" is about the new check, never the one before it', () => {
    expect(throatQuestion(done({ session_id: 'check-1', answer: 'easy' }), 'visit-2', true))
      .toEqual({ sessionId: 'visit-2', stored: null })
    expect(throatQuestion(done({ session_id: 'visit-2', answer: 'tight' }), 'visit-2', true))
      .toEqual({ sessionId: 'visit-2', stored: 'tight' })
  })

  it('goes into the outbox behind the takes, with the check’s id and the phone’s own clock', async () => {
    const store = new HealthDB(`voice-${Math.random()}`)
    await sendTake(store, 'check-1', 'room', take, T0)
    const outboxId = await sendAnswer(store, 'check-1', 'slightly_tight', T0)
    const rows = await store.outbox.orderBy('seq').toArray()
    expect(rows.map((r) => r.kind)).toEqual([VOICE_TAKE_WRITE, VOICE_ANSWER_WRITE])
    expect(rows[1]).toMatchObject({ id: outboxId, method: 'POST', path: VOICE_ANSWERS, state: 'waiting' })
    expect(rows[1].body).toEqual({ session_id: 'check-1', throat: 'slightly_tight', answered_at: isoWithOffset(T0) })
    expect(await writeState(store, outboxId, T0)).toBe('on_its_way')
  })

  it('shows an answer as kept only once the engine has it', () => {
    const sent: ThroatSent = { sessionId: 'check-1', throat: 'easy', outboxId: 'o-1' }
    const asked = { sessionId: 'check-1', stored: null }
    expect(throatView(asked, null, undefined)).toEqual({ chosen: null, line: null })
    expect(throatView(asked, sent, 'on_its_way')).toEqual({ chosen: 'easy', line: 'sending' })
    expect(throatView(asked, sent, 'answered')).toEqual({ chosen: 'easy', line: 'sending' })
    expect(throatView({ ...asked, stored: 'easy' }, sent, 'answered')).toEqual({ chosen: 'easy', line: 'kept' })
    expect(throatView({ ...asked, stored: 'tight' }, null, undefined)).toEqual({ chosen: 'tight', line: 'kept' })
  })

  it('says an answer waits on the phone after a failed try, and drops a refused one', () => {
    const sent: ThroatSent = { sessionId: 'check-1', throat: 'tight', outboxId: 'o-1' }
    expect(throatView({ sessionId: 'check-1', stored: null }, sent, 'kept')).toEqual({ chosen: 'tight', line: 'held' })
    expect(throatView({ sessionId: 'check-1', stored: 'easy' }, sent, 'refused')).toEqual({ chosen: 'easy', line: 'refused' })
  })

  it('never shows an answer given about another check', () => {
    const sent: ThroatSent = { sessionId: 'check-1', throat: 'tight', outboxId: 'o-1' }
    expect(throatView({ sessionId: 'check-2', stored: null }, sent, 'on_its_way')).toEqual({ chosen: null, line: null })
  })
})
