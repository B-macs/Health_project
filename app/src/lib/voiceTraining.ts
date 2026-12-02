// The voice training on the phone (2026-12-02): the voice app's 10-day plan, in Health. The
// owner, of the voice app's Training tab: "it is actual training, currently we only have the
// recording part added".
//
// The engine decides everything about a day (services/voice_training.py): where the owner
// stands, which card is next, when a day counts. The phone shows its answer and sends three
// things through the outbox, each with an id it mints: a card done or skipped, the answer to
// "Is your voice worse today?", and a VHI-10. A card sent and not yet confirmed shows as done
// at once (kept in the phone's settings until the engine's answer has it), and so does the
// day's check once every take of it is recorded on the phone.
import type { components } from '../generated/api'
import { KEYS, getSetting, setSetting, type HealthDB } from '../db/schema'
import { localDay } from './api'
import { enqueue } from './outbox'
import { ulid } from './ulid'
import { isoWithOffset, writeState } from './voice'

type Schemas = components['schemas']
export type VoiceTraining = Schemas['VoiceTrainingOut']
export type TrainingCard = Schemas['VoiceTrainingCard']
export type TrainingItem = Schemas['VoiceTrainingItem']
export type ItemState = TrainingItem['state']
export type Outcome = Schemas['VoiceCardIn']['outcome']
export type Readiness = Schemas['VoiceReadinessIn']['answer']
export type VhiWhen = Schemas['VoiceVhi10In']['when']

export const VOICE_TRAINING = '/api/voice/training'
export const VOICE_TRAINING_CARDS = '/api/voice/training/cards'
export const VOICE_TRAINING_READINESS = '/api/voice/training/readiness'
export const VOICE_TRAINING_VHI10 = '/api/voice/training/vhi10'
/** The outbox's names for the three writes. */
export const VOICE_CARD_WRITE = 'voice_card'
export const VOICE_READINESS_WRITE = 'voice_readiness'
export const VOICE_VHI10_WRITE = 'voice_vhi10'

/** A card done or skipped on this phone, until the engine's answer has it. */
export interface PendingCard {
  id: string
  date: string
  plan_day: number
  card_id: string
  outcome: Outcome
}

export function cardOf(t: VoiceTraining, cardId: string): TrainingCard | undefined {
  return t.cards.find((c) => c.card_id === cardId)
}

const OPEN: ReadonlySet<ItemState> = new Set(['next', 'upcoming'])

/** The engine's answer with what this phone did today and the engine has not answered yet:
 *  the check recorded on the phone (`checkRecordedOn`) and the cards sent. The first item
 *  still open is the next one, as the engine orders them. */
export function withPending(t: VoiceTraining, pending: readonly PendingCard[], checkRecordedOn: string | null): VoiceTraining {
  const day = t.day
  if (!day) return t
  let waiting = false
  const items = day.items.map((item): TrainingItem => {
    let state = item.state
    if (OPEN.has(state)) {
      if (item.kind === 'check' && checkRecordedOn === t.date) state = 'done'
      const mine = item.kind === 'card'
        && pending.find((p) => p.date === t.date && p.plan_day === day.number && p.card_id === item.card_id)
      if (mine) state = mine.outcome
    }
    if (OPEN.has(state)) {
      state = waiting ? 'upcoming' : 'next'
      waiting = true
    }
    return { ...item, state }
  })
  return { ...t, day: { ...day, items } }
}

/** The item to do now, or null when every item of the day is done. */
export function nextItem(t: VoiceTraining): TrainingItem | null {
  return t.day?.items.find((item) => item.state === 'next') ?? null
}

/** The pending cards still worth keeping: today's, and not yet in the engine's answer. */
export function stillPending(t: VoiceTraining, pending: readonly PendingCard[]): PendingCard[] {
  return pending.filter((p) => {
    // Another day, or another plan day than the engine's: the engine has counted it already.
    if (p.date !== t.date || !t.day || t.day.number !== p.plan_day) return false
    const item = t.day.items.find((i) => i.kind === 'card' && i.card_id === p.card_id)
    return !item || OPEN.has(item.state)
  })
}

export async function readPending(store: HealthDB): Promise<PendingCard[]> {
  return getSetting<PendingCard[]>(store, KEYS.voiceTrainingPending, [])
}

export async function keepPending(store: HealthDB, pending: readonly PendingCard[]): Promise<void> {
  await setSetting(store, KEYS.voiceTrainingPending, [...pending])
}

/** The day this phone recorded every take of a voice check (the check page says so). */
export async function markCheckRecorded(store: HealthDB, day: string = localDay()): Promise<void> {
  await setSetting(store, KEYS.voiceCheckRecorded, day)
}

export async function readWaiting(store: HealthDB): Promise<string[]> {
  return getSetting<string[]>(store, KEYS.voiceTrainingWaiting, [])
}

/** Have the training page read the engine again once this outbox write has its answer
 *  (also the French grade ladder's writes, lib/voiceLadder.ts). */
export async function waitFor(store: HealthDB, outboxId: string): Promise<string> {
  await setSetting(store, KEYS.voiceTrainingWaiting, [...(await readWaiting(store)), outboxId])
  return outboxId
}

/** The writes the engine has answered (or refused) since: the page reads again for them. */
export async function settledWrites(store: HealthDB, waiting: readonly string[], now: Date = new Date()): Promise<string[]> {
  const out: string[] = []
  for (const id of waiting) {
    const state = await writeState(store, id, now)
    if (state === 'answered' || state === 'refused') out.push(id)
  }
  return out
}

export async function forgetWrites(store: HealthDB, settled: readonly string[]): Promise<void> {
  const left = (await readWaiting(store)).filter((id) => !settled.includes(id))
  await setSetting(store, KEYS.voiceTrainingWaiting, left)
}

/** A card done or skipped: into the outbox, and kept as pending until the engine has it. */
export async function sendCard(store: HealthDB, planDay: number, cardId: string, outcome: Outcome,
  now: Date = new Date()): Promise<PendingCard> {
  const entry: PendingCard = { id: ulid(now.getTime()), date: localDay(now), plan_day: planDay, card_id: cardId, outcome }
  await waitFor(store, await enqueue(store, {
    kind: VOICE_CARD_WRITE, method: 'POST', path: VOICE_TRAINING_CARDS,
    body: { id: entry.id, plan_day: planDay, card_id: cardId, outcome, at: isoWithOffset(now) },
  }, now))
  await keepPending(store, [...(await readPending(store)), entry])
  return entry
}

/** The answer to "Is your voice worse today?"; the outbox item's id. */
export async function sendReadiness(store: HealthDB, answer: Readiness, now: Date = new Date()): Promise<string> {
  return waitFor(store, await enqueue(store, {
    kind: VOICE_READINESS_WRITE, method: 'POST', path: VOICE_TRAINING_READINESS,
    body: { id: ulid(now.getTime()), answer, at: isoWithOffset(now) },
  }, now))
}

/** A VHI-10, ten answers from 0 (never) to 4 (always); the outbox item's id. */
export async function sendVhi10(store: HealthDB, when: VhiWhen, answers: readonly number[],
  now: Date = new Date()): Promise<string> {
  return waitFor(store, await enqueue(store, {
    kind: VOICE_VHI10_WRITE, method: 'POST', path: VOICE_TRAINING_VHI10,
    body: { id: ulid(now.getTime()), when, answers: [...answers], at: isoWithOffset(now) },
  }, now))
}

/** The total of a VHI-10 as the engine adds it: the ten answers, 0 to 40. */
export function vhiTotal(answers: readonly (number | null)[]): number | null {
  return answers.every((a) => a !== null) ? answers.reduce<number>((sum, a) => sum + (a ?? 0), 0) : null
}

/** The address of the next card after `cardId` in today's list, or the day's page. */
export function afterCard(t: VoiceTraining, cardId: string): string {
  const day = t.day
  if (!day) return '/training/voice'
  const cards = day.items.filter((i) => i.kind === 'card')
  const at = cards.findIndex((i) => i.card_id === cardId)
  const next = cards.slice(at + 1).find((i) => OPEN.has(i.state))
  return next ? `/training/voice/day/${day.number}/${next.card_id}` : '/training/voice'
}
