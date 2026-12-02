// The French grade ladder on the phone (2026-12-02). The owner: "Start on the French grade
// ladder. Do you think the program will be smart enough to ear the difference ?", then, to the
// three recommendations of that day: "Yes, all three".
//
// The engine decides everything (services/voice_ladder.py): when the ladder opens, how each
// grade is tested for him, whether a test passed, when the next grade opens. The phone shows
// its answer (GET /api/voice/training carries it) and sends three things through the outbox,
// each with an id it mints: his own answer on a grade of his own answer, a take of the
// ladder's own recordings (the contrast, grade 8's paragraph; the check's page records them),
// and the throat answer after grade 8's test. Grades 2, 3 and 7 are judged on the French check
// itself: nothing more is sent for them.
import type { components } from '../generated/api'
import { KEYS, getSetting, setSetting, type HealthDB } from '../db/schema'
import { localDay } from './api'
import { enqueue } from './outbox'
import { ulid } from './ulid'
import { isoWithOffset, type ThroatAnswer } from './voice'
import { waitFor, type VoiceTraining } from './voiceTraining'

type Schemas = components['schemas']
export type VoiceLadder = Schemas['VoiceLadder']
export type LadderGrade = Schemas['VoiceLadderGrade']
export type LadderCurrent = Schemas['VoiceLadderCurrent']
export type LadderLine = Schemas['VoiceLadderLine']
export type LadderTestResult = Schemas['VoiceLadderTestResult']
export type LadderTest = LadderGrade['test']
export type Technique = Schemas['VoiceLadderAttemptIn']['technique']
/** The ladder's own recordings, recorded on the check's page. */
export type LadderRecording = Schemas['VoiceLadderRecordingOut']['test']

export const VOICE_LADDER_RECORDING = '/api/voice/ladder/recording'
export const VOICE_LADDER_TAKES = '/api/voice/ladder/takes'
export const VOICE_LADDER_ANSWERS = '/api/voice/ladder/answers'
export const VOICE_LADDER_ATTEMPTS = '/api/voice/ladder/attempts'
/** The outbox's name for his own answer on a grade test. */
export const VOICE_LADDER_ATTEMPT_WRITE = 'voice_ladder_attempt'
/** His answers to a grade's own question, in the order the page shows them. */
export const TECHNIQUES: readonly Technique[] = ['yes', 'partly', 'not_yet']

/** The address of one of the ladder's recordings. */
export function recordingAddress(test: LadderRecording): string {
  return `${VOICE_LADDER_RECORDING}?test=${test}`
}

/** The ladder in the engine's answer; null from an answer kept on the phone from before it. */
export function ladderOf(t: VoiceTraining | undefined): VoiceLadder | null {
  return t?.ladder ?? null
}

/** His own answer on today's test, sent and not yet in the engine's answer. */
export interface PendingAttempt {
  id: string
  date: string
  grade: number
}

export async function readLadderPending(store: HealthDB): Promise<PendingAttempt | null> {
  return getSetting<PendingAttempt | null>(store, KEYS.voiceLadderPending, null)
}

/** Today's test is on its way: sent on this phone today, and the engine has no test today yet. */
export function sentToday(ladder: VoiceLadder, pending: PendingAttempt | null): boolean {
  return !ladder.tested_today && !!pending && pending.date === ladder.date
}

/** Whether today's test of the current grade can be taken on this page: a grade of his own
 *  answer, or grade 8's test of its own, with no test today yet. */
export function testOpen(ladder: VoiceLadder, pending: PendingAttempt | null): boolean {
  const current = ladder.current
  return ladder.stage === 'grade' && !!current && current.test !== 'check'
    && !ladder.tested_today && !sentToday(ladder, pending)
}

/** His own answer on today's test: into the outbox (the training page reads again once the
 *  engine has it) and kept as on its way until then. */
export async function sendLadderAttempt(store: HealthDB, grade: number, technique: Technique, ease: ThroatAnswer,
  now: Date = new Date()): Promise<PendingAttempt> {
  const entry: PendingAttempt = { id: ulid(now.getTime()), date: localDay(now), grade }
  await waitFor(store, await enqueue(store, {
    kind: VOICE_LADDER_ATTEMPT_WRITE, method: 'POST', path: VOICE_LADDER_ATTEMPTS,
    body: { id: entry.id, grade, technique, ease, at: isoWithOffset(now) },
  }, now))
  await setSetting(store, KEYS.voiceLadderPending, entry)
  return entry
}
