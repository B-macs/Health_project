// The voice training on the phone (2026-12-02): what the day's list shows before the engine
// answers, and what is sent. The engine's answers are its own (dev/voice_training_fixture.json).
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import {
  VOICE_CARD_WRITE, VOICE_READINESS_WRITE, VOICE_TRAINING_CARDS, VOICE_TRAINING_READINESS, VOICE_TRAINING_VHI10,
  VOICE_VHI10_WRITE, afterCard, markCheckRecorded, nextItem, readPending, sendCard, sendReadiness, sendVhi10,
  stillPending, vhiTotal, withPending, type PendingCard, type VoiceTraining,
} from './voiceTraining'

const LOCAL = '2026-12-14'
const at = (stage: string): VoiceTraining => fx.voiceTrainingFor(LOCAL, fx.newRun(), new Set([`voice_training_${stage}`]))
const states = (t: VoiceTraining) => t.day!.items.map((i) => i.state)
const pending = (card_id: string, outcome: PendingCard['outcome'] = 'done', date = LOCAL, plan_day = 3): PendingCard =>
  ({ id: `p-${card_id}`, date, plan_day, card_id, outcome })

describe('the day before the engine answers', () => {
  it('counts the check once every take of it is recorded on the phone', () => {
    const t = at('day_check')
    expect(states(t)).toEqual(['next', 'upcoming', 'upcoming', 'upcoming', 'upcoming'])
    expect(states(withPending(t, [], LOCAL))).toEqual(['done', 'next', 'upcoming', 'upcoming', 'upcoming'])
    expect(states(withPending(t, [], '2026-12-13')), 'a check of another day').toEqual(states(t))
  })

  it('shows a card sent as done or skipped, and the next card next', () => {
    const t = at('day')
    const [first, second] = t.day!.items.filter((i) => i.kind === 'card').map((i) => i.card_id!)
    expect(states(withPending(t, [pending(first)], null))).toEqual(['done', 'done', 'next', 'upcoming', 'upcoming'])
    expect(states(withPending(t, [pending(first, 'skipped'), pending(second)], null)))
      .toEqual(['done', 'skipped', 'done', 'next', 'upcoming'])
    expect(states(withPending(t, [pending(first, 'done', '2026-12-13')], null)), 'another day').toEqual(states(t))
    expect(states(withPending(t, [pending(first, 'done', LOCAL, 2)], null)), 'another plan day').toEqual(states(t))
  })

  it('names no next item once every item is done', () => {
    const t = at('day')
    const all = t.day!.items.filter((i) => i.kind === 'card').map((i) => pending(i.card_id!))
    expect(nextItem(withPending(t, all, null))).toBeNull()
    expect(nextItem(t)?.card_id).toBe(t.day!.items[1].card_id)
  })

  it('leaves every other stage as the engine sent it', () => {
    for (const stage of ['range', 'vhi10_before', 'readiness', 'done_today']) {
      const t = at(stage)
      expect(withPending(t, [pending('x')], LOCAL)).toBe(t)
    }
  })

  it('drops a card once the engine has it, and an earlier day’s', () => {
    const t = at('day')
    const [first] = t.day!.items.filter((i) => i.kind === 'card').map((i) => i.card_id!)
    const kept = [pending(first), pending('cooldown_carryover', 'done', '2026-12-13')]
    expect(stillPending(t, kept).map((p) => p.card_id)).toEqual([first])
    expect(stillPending(at('done_today'), kept)).toEqual([])
    const counted = { ...t, day: { ...t.day!, items: t.day!.items.map((i) => (i.card_id === first ? { ...i, state: 'done' as const } : i)) } }
    expect(stillPending(counted, kept)).toEqual([])
  })

  it('opens the next card after one done, or the day’s page after the last', () => {
    const t = withPending(at('day'), [], null)
    const cards = t.day!.items.filter((i) => i.kind === 'card').map((i) => i.card_id!)
    expect(afterCard(t, cards[0])).toBe(`/training/voice/day/3/${cards[1]}`)
    const done = withPending(t, cards.slice(0, -1).map((c) => pending(c)), null)
    expect(afterCard(done, cards[cards.length - 1])).toBe('/training/voice')
    expect(afterCard(at('range'), cards[0])).toBe('/training/voice')
  })
})

describe('what is sent', () => {
  const store = () => new HealthDB(`voice-training-${Math.random()}`)

  it('sends a card through the outbox with its own id, and keeps it as pending', async () => {
    const db = store()
    const now = new Date(2026, 11, 14, 9, 30)
    const entry = await sendCard(db, 3, 'laryngeal_tension_release', 'skipped', now)
    const [row] = await db.outbox.toArray()
    expect(row.kind).toBe(VOICE_CARD_WRITE)
    expect(row.path).toBe(VOICE_TRAINING_CARDS)
    expect(row.day).toBe(LOCAL)
    expect(row.body).toMatchObject({ id: entry.id, plan_day: 3, card_id: 'laryngeal_tension_release', outcome: 'skipped' })
    expect((row.body as { at: string }).at).toMatch(/^2026-12-14T09:30:00[+-]\d\d:\d\d$/)
    expect(await readPending(db)).toEqual([entry])
    const second = await sendCard(db, 3, 'cooldown_carryover', 'done', now)
    expect(second.id).not.toBe(entry.id)
    expect((await readPending(db)).length).toBe(2)
  })

  it('sends the readiness answer and a VHI-10', async () => {
    const db = store()
    await sendReadiness(db, 'not_worse')
    await sendVhi10(db, 'before', [0, 1, 2, 3, 4, 0, 1, 2, 3, 4])
    const [ready, vhi] = await db.outbox.toArray()
    expect([ready.kind, ready.path, (ready.body as { answer: string }).answer])
      .toEqual([VOICE_READINESS_WRITE, VOICE_TRAINING_READINESS, 'not_worse'])
    expect([vhi.kind, vhi.path]).toEqual([VOICE_VHI10_WRITE, VOICE_TRAINING_VHI10])
    expect(vhi.body).toMatchObject({ when: 'before', answers: [0, 1, 2, 3, 4, 0, 1, 2, 3, 4] })
  })

  it('keeps the day the check was recorded', async () => {
    const db = store()
    await markCheckRecorded(db, LOCAL)
    expect((await db.settings.get('voice_check_recorded'))?.value).toBe(LOCAL)
  })

  it('adds a VHI-10 only once all ten are answered', () => {
    expect(vhiTotal([0, 1, 2, 3, 4, 0, 1, 2, 3, 4])).toBe(20)
    expect(vhiTotal([0, 1, null, 3, 4, 0, 1, 2, 3, 4])).toBeNull()
  })
})
