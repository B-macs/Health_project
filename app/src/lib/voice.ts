// The voice check on the phone (2026-11-30): which take is next, and a take on its way to
// the engine. The engine decides everything about a take (services/voice_session.py): the
// phone records it, sends it through the outbox with ids it minted, and shows the answer.
// Since 2026-12-01 a check ends with a question, "Did your throat stay easy?" (the owner:
// "Yes, add it"); the answer goes through the outbox as well, after the check's takes.
import type { components } from '../generated/api'
import type { HealthDB } from '../db/schema'
import { answerOf, enqueue } from './outbox'
import { toBase64, type Take } from './recorder'
import { ulid } from './ulid'

type Schemas = components['schemas']
export type VoiceCheck = Schemas['VoiceCheckOut']
/** What a recording page records: the voice check, or one of the French grade ladder's own
 *  recordings (2026-12-02), which the engine sends in the check's own shape without a range. */
export type RecordingPlan = Omit<VoiceCheck, 'baseline'> & { baseline?: VoiceCheck['baseline'] }
export type VoiceTakePlan = Schemas['VoiceTakePlan']
export type VoiceTakeIn = Schemas['VoiceTakeIn']
export type VoiceVerdict = Schemas['VoiceTakeOut']
export type TakeKind = VoiceTakePlan['kind']
export type VoiceAnswerIn = Schemas['VoiceAnswerIn']
/** An answer to "Did your throat stay easy?", by the engine's own name. */
export type ThroatAnswer = VoiceAnswerIn['throat']

export const VOICE_CHECK = '/api/voice/check'
export const VOICE_TAKES = '/api/voice/takes'
/** The outbox's name for a take on its way. */
export const VOICE_TAKE_WRITE = 'voice_take'
export const VOICE_ANSWERS = '/api/voice/answers'
/** The outbox's name for an answer on its way. */
export const VOICE_ANSWER_WRITE = 'voice_answer'
/** The answers, in the order the page shows them (the voice app's own three). */
export const THROAT_ANSWERS: readonly ThroatAnswer[] = ['easy', 'slightly_tight', 'tight']

/** What this visit knows about each take beyond the engine's last answer: the verdict of a
 *  take sent in this visit, or "sent" while the engine has not answered it yet (on its way,
 *  or waiting on the phone with no connection). */
export type Local = Partial<Record<TakeKind, VoiceVerdict | 'sent'>>

/** A take sent in this visit whose answer the page still waits for: its outbox item and
 *  its own id. */
export interface Waiting {
  outboxId: string
  takeId: string
}

/** Where a take put in the outbox stands. */
export type TakeSent =
  /** The phone is sending it, or has not tried yet. */
  | { state: 'on_its_way' }
  /** A try failed (no connection, the engine down): it waits on the phone and is sent later. */
  | { state: 'kept' }
  /** The engine refused the request itself: sending it again cannot help. */
  | { state: 'refused' }
  /** The engine answered. `verdict` is null when the answer is no longer at hand. */
  | { state: 'answered'; verdict: VoiceVerdict | null }

/** Where a write put in the outbox stands. The outbox sends in order, and a write whose try
 *  failed waits for its next try (its `next_at` is ahead): while this write, or a write before
 *  it in the queue, waits like that, nothing gets through. Read from the outbox's keys only:
 *  a take's body is the whole recording, and it is not loaded to ask where it stands. */
export async function writeState(store: HealthDB, outboxId: string, now: Date = new Date()): Promise<TakeSent['state']> {
  const [seq] = await store.outbox.where('id').equals(outboxId).primaryKeys()
  if (seq === undefined) return 'answered'
  const refused = await store.outbox.where('state').equals('failed').primaryKeys()
  if (refused.includes(seq)) return 'refused'
  const waitingForATry = await store.outbox.where('next_at').above(now.toISOString()).primaryKeys()
  return waitingForATry.some((other) => other <= seq) ? 'kept' : 'on_its_way'
}

/** Where the take stands now (writeState), with the engine's verdict once it answered. */
export async function takeSent(store: HealthDB, waiting: Waiting, now: Date = new Date()): Promise<TakeSent> {
  const state = await writeState(store, waiting.outboxId, now)
  return state === 'answered'
    ? { state, verdict: answerFor(answerOf(waiting.outboxId), waiting.takeId) }
    : { state }
}

/** How many of the check's takes still wait for the engine's answer. */
export function waitingCount(check: RecordingPlan, local: Local): number {
  return check.takes.filter((take) => local[take.kind] === 'sent').length
}

/** A take's place in the list: the engine's status, this visit's verdict, "sent" while the
 *  answer is not here, or "to_record". */
export function listStatus(take: VoiceTakePlan, local: Local): 'to_record' | 'sent' | 'usable' | 'limited' {
  const mine = local[take.kind]
  if (mine === 'sent') return 'sent'
  if (mine) return mine.stored && mine.status !== 'rejected' ? mine.status : 'to_record'
  return take.status
}

/** What the page puts in place of a take's verdict to have it recorded again: a stored
 *  (limited) take counts as recorded, so "Record again" makes it to do for this visit. */
export function toRecordAgain(kind: TakeKind): VoiceVerdict {
  return { take_id: '', kind, status: 'rejected', reasons: [], warnings: [], stored: false, already_stored: false }
}

/** A take counts as recorded when the engine stored it (usable or limited), in its last
 *  answer or in this visit. A rejected take, and one not recorded yet, are still to do. */
export function recorded(take: VoiceTakePlan, local: Local): boolean {
  const mine = local[take.kind]
  if (mine === 'sent') return true
  if (mine) return mine.stored
  return take.status !== 'to_record'
}

/** The first take still to record, in the engine's order; null when the check is complete. */
export function nextTake(check: RecordingPlan, local: Local): VoiceTakePlan | null {
  return check.takes.find((take) => !recorded(take, local)) ?? null
}

export function takeBody(sessionId: string, takeId: string, kind: TakeKind, take: Take, endedAt: Date): VoiceTakeIn {
  return {
    session_id: sessionId,
    take_id: takeId,
    kind,
    captured_at: isoWithOffset(endedAt),
    capture: take.capture,
    audio_wav_base64: toBase64(take.wav),
  }
}

/** The phone's own clock with its own offset, as "2026-12-01T18:30:00+01:00". */
export function isoWithOffset(at: Date): string {
  const pad = (n: number) => String(Math.trunc(Math.abs(n))).padStart(2, '0')
  const offset = -at.getTimezoneOffset()
  const sign = offset >= 0 ? '+' : '-'
  return `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}T${pad(at.getHours())}:${pad(at.getMinutes())}:`
    + `${pad(at.getSeconds())}${sign}${pad(offset / 60)}:${pad(offset % 60)}`
}

/** Put a take in the outbox; the outbox item's id (the screen waits on it for the answer).
 *  The take's own id is minted here, so the same take sent twice is stored once. `path` is
 *  where it goes: the check's takes, or the French grade ladder's. */
export async function sendTake(
  store: HealthDB, sessionId: string, kind: TakeKind, take: Take, now: Date = new Date(), path: string = VOICE_TAKES,
): Promise<{ outboxId: string; takeId: string }> {
  const takeId = ulid(now.getTime())
  const outboxId = await enqueue(store, {
    kind: VOICE_TAKE_WRITE, method: 'POST', path, body: takeBody(sessionId, takeId, kind, take, now),
  }, now)
  return { outboxId, takeId }
}

/** The engine's answer, if it is the answer to the recording just sent. An answer to an
 *  earlier recording is not: the page once read the room's "usable" as the verdict of the
 *  held vowel that followed it, and moved on past a vowel the engine had rejected. */
export function answerFor(answer: unknown, takeId: string | null): VoiceVerdict | null {
  const verdict = answer as VoiceVerdict | null | undefined
  return verdict && takeId !== null && verdict.take_id === takeId ? verdict : null
}

/** The check's id for this visit: the one the engine says is in progress today, else a new
 *  one. Minted once per visit, so every take of the visit belongs to one check. */
export function sessionIdFor(check: RecordingPlan | undefined, minted: string): string {
  return check?.session_id ?? minted
}

// ── The question at the end of a check (2026-12-01) ─────────────────────────────────────

/** The check the question is about, and the answer the engine has about it. */
export interface ThroatQuestion {
  sessionId: string
  stored: ThroatAnswer | null
}

/** The question at the end of this visit's check, or null when it is not asked: an engine
 *  from before the question, and an answer kept on the phone from then, carry no `throat`.
 *  It is about the engine's finished check when that is this visit's check, else about the
 *  check this visit's takes were sent under (`visitSession`): those may still be on their
 *  way, and the answer follows them through the outbox. "Do another check" (`another`)
 *  makes a new check, so the engine's finished one is this visit's only when its id is. */
export function throatQuestion(engine: RecordingPlan | undefined, visitSession: string, another: boolean): ThroatQuestion | null {
  if (!engine || engine.throat === undefined) return null
  const asked = engine.throat
  if (asked && (!another || asked.session_id === visitSession)) return { sessionId: asked.session_id, stored: asked.answer }
  return { sessionId: visitSession, stored: null }
}

/** An answer given in this visit: the check it is about and its outbox item. */
export interface ThroatSent {
  sessionId: string
  throat: ThroatAnswer
  outboxId: string
}

/** What the page says under the question. */
export type ThroatLine = 'sending' | 'kept' | 'held' | 'refused' | null

/** The answer shown as chosen, and the line under it. An answer counts as kept only when the
 *  engine says it has it: until then it is on its way, or waits on the phone after a failed
 *  try. A refused one is no longer shown as chosen. */
export function throatView(question: ThroatQuestion, sent: ThroatSent | null, state: TakeSent['state'] | undefined): {
  chosen: ThroatAnswer | null
  line: ThroatLine
} {
  const mine = sent && sent.sessionId === question.sessionId ? sent : null
  if (!mine) return { chosen: question.stored, line: question.stored ? 'kept' : null }
  if (state === 'refused') return { chosen: question.stored, line: 'refused' }
  if (state === 'kept') return { chosen: mine.throat, line: 'held' }
  return { chosen: mine.throat, line: question.stored === mine.throat ? 'kept' : 'sending' }
}

export function answerBody(sessionId: string, throat: ThroatAnswer, at: Date): VoiceAnswerIn {
  return { session_id: sessionId, throat, answered_at: isoWithOffset(at) }
}

/** Put an answer in the outbox, behind the check's takes; the outbox item's id. A later
 *  answer about the same check replaces the first at the engine. `path`: the check's
 *  answers, or the French grade ladder's (grade 8's test). */
export async function sendAnswer(store: HealthDB, sessionId: string, throat: ThroatAnswer, now: Date = new Date(),
  path: string = VOICE_ANSWERS): Promise<string> {
  return enqueue(store, {
    kind: VOICE_ANSWER_WRITE, method: 'POST', path, body: answerBody(sessionId, throat, now),
  }, now)
}
