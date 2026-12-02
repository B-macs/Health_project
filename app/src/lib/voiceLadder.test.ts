// The French grade ladder on the phone (2026-12-02): when today's test can be taken, what is
// sent, and where the ladder's recordings are read and sent. The engine's answers are its own
// (dev/voice_training_fixture.json).
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import {
  TECHNIQUES, VOICE_LADDER_ATTEMPTS, VOICE_LADDER_ATTEMPT_WRITE, ladderOf, readLadderPending, recordingAddress,
  sendLadderAttempt, sentToday, testOpen, type PendingAttempt, type VoiceLadder,
} from './voiceLadder'
import { readWaiting, type VoiceTraining } from './voiceTraining'

const LOCAL = '2026-12-14'
const at = (stage: string): VoiceTraining => fx.voiceTrainingFor(LOCAL, fx.newRun(), new Set([`voice_training_${stage}`]))
const ladder = (stage: string): VoiceLadder => ladderOf(at(stage))!
const sent = (date = LOCAL, grade = 1): PendingAttempt => ({ id: 'p-1', date, grade })

describe('the ladder in the training answer', () => {
  it('is carried by every answer of the engine, and missing from one kept from before it', () => {
    expect(ladder('range').stage).toBe('locked')
    expect(ladder('ladder_grade1').date).toBe(LOCAL)
    expect(ladderOf({ ...at('day'), ladder: undefined })).toBeNull()
    expect(ladderOf(undefined)).toBeNull()
  })
})

describe('today\'s test', () => {
  it('is open on a grade of his own answer and on grade 8, once a day', () => {
    expect(testOpen(ladder('ladder_grade1'), null)).toBe(true)
    expect(testOpen(ladder('ladder_grade8'), null)).toBe(true)
    expect(testOpen(ladder('ladder_grade3_own'), null)).toBe(true)
    expect(testOpen(ladder('ladder_grade1_tested'), null), 'tested today').toBe(false)
    expect(testOpen(ladder('ladder_grade2_french'), null), 'judged on the check').toBe(false)
    expect(testOpen(ladder('ladder_contrast'), null)).toBe(false)
    expect(testOpen(ladder('day'), null)).toBe(false)
  })

  it('is on its way once sent today, until the engine has a test today', () => {
    expect(sentToday(ladder('ladder_grade1'), sent())).toBe(true)
    expect(testOpen(ladder('ladder_grade1'), sent())).toBe(false)
    expect(sentToday(ladder('ladder_grade1'), sent('2026-12-13')), 'sent another day').toBe(false)
    expect(sentToday(ladder('ladder_grade1_tested'), sent()), 'the engine has it').toBe(false)
  })
})

describe('what is sent', () => {
  const store = () => new HealthDB(`voice-ladder-${Math.random()}`)

  it('sends his own answer through the outbox with its own id, and keeps it as on its way', async () => {
    const db = store()
    const now = new Date(2026, 11, 14, 9, 30)
    const entry = await sendLadderAttempt(db, 1, 'partly', 'easy', now)
    const [row] = await db.outbox.toArray()
    expect(row.kind).toBe(VOICE_LADDER_ATTEMPT_WRITE)
    expect(row.path).toBe(VOICE_LADDER_ATTEMPTS)
    expect(row.day).toBe(LOCAL)
    expect(row.body).toMatchObject({ id: entry.id, grade: 1, technique: 'partly', ease: 'easy' })
    expect((row.body as { at: string }).at).toMatch(/^2026-12-14T09:30:00[+-]\d\d:\d\d$/)
    expect(await readLadderPending(db)).toEqual(entry)
    expect(await readWaiting(db), 'the training page reads again once the engine has it').toEqual([row.id])
  })

  it('offers his three answers in order', () => {
    expect(TECHNIQUES).toEqual(['yes', 'partly', 'not_yet'])
  })

  it('reads each of the ladder\'s recordings at its own address', () => {
    expect(recordingAddress('contrast')).toBe('/api/voice/ladder/recording?test=contrast')
    expect(recordingAddress('carryover')).toBe('/api/voice/ladder/recording?test=carryover')
  })
})
