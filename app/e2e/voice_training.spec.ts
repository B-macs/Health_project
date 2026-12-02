// The voice training in the browser (2026-12-02), on the mock engine's own answers at each
// stage of the plan (dev/voice_training_fixture.json, made by scripts/make_voice_fixture.py).
// - the tile on Training says where the training stands and opens its page;
// - a day: the check first, then each card in order; a card shows its four steps, its text and
//   its countdown; Done and Skip each send the card once, through the outbox, and open the next
//   card; after the last one the day's list shows every card done before the engine counts it;
// - before day 1: the VHI-10 (all ten answers before Save), then "Is your voice worse today?":
//   "worse" waits for tomorrow, "No" opens day 1 with the check first;
// - the library opens a card to practise, and records nothing.
import { type BrowserContext, type Page } from '@playwright/test'
import * as fx from '../dev/fixtures'
import { S } from '../src/strings'
import { ORIGIN, expect, onboard, openTraining, test } from './helpers'

type Received = { method: string; path: string; body: Record<string, unknown>; day: string }

const ULID = /^[0-9A-HJKMNP-TV-Z]{26}$/

async function scenario(context: BrowserContext, week: string): Promise<void> {
  await context.addCookies([{ name: 'e2e_run', value: `voice-training-${Date.now()}-${Math.random()}`, url: ORIGIN }])
  await context.addCookies([{ name: 'e2e_week', value: week, url: ORIGIN }])
}

async function sent(page: Page, path: string): Promise<Received[]> {
  const all = (await (await page.request.get(`${ORIGIN}/api/dev/received`)).json()) as Received[]
  return all.filter((r) => r.path === path)
}

async function openVoiceTraining(page: Page): Promise<void> {
  await openTraining(page)
  await page.getByTestId('tile-voice').click()
  await expect(page.getByTestId('voice-training')).toBeVisible()
}

const fixtureDay = () => fx.voiceTrainingFor('2026-12-14', fx.newRun(), new Set(['voice_training_day']))
const titleOf = (cardId: string) => fixtureDay().cards.find((c) => c.card_id === cardId)!.title

test('a day: the check first, then each card in order, Done and Skip sent once each', async ({ page, context }) => {
  await scenario(context, 'voice_training_day')
  await onboard(page)
  const before = (await sent(page, '/api/voice/training/cards')).length
  const day = fixtureDay().day!
  const cards = day.items.filter((i) => i.kind === 'card').map((i) => i.card_id!)
  await openTraining(page)
  await expect(page.getByTestId('tile-voice')).toContainText(S.voiceTraining.tileDay(3, 10, day.about_minutes))
  await page.getByTestId('tile-voice').click()

  const items = page.getByTestId('voice-training-items').locator('li')
  await expect(items).toHaveCount(cards.length + 1)
  await expect(items.nth(0)).toHaveAttribute('data-state', 'done')
  await expect(items.nth(1)).toHaveAttribute('data-state', 'next')
  await page.getByTestId('voice-training-start').click()

  // The first card: its four steps and its countdown, paused and resumed.
  await expect(page.getByTestId('voice-card-title')).toHaveText(titleOf(cards[0]))
  await expect(page.getByTestId('voice-card-steps').locator('li')).toHaveCount(4)
  await expect(page.getByTestId('voice-card-clock')).toHaveText('3:00')
  await page.getByTestId('voice-card-start').click()
  await expect(page.getByTestId('voice-card-clock')).not.toHaveText('3:00', { timeout: 5000 })
  await page.getByTestId('voice-card-pause').click()
  await expect(page.getByTestId('voice-card-resume')).toBeVisible()
  await page.getByTestId('voice-card-resume').click()
  await expect(page.getByTestId('voice-card-done')).toHaveText(S.voiceTraining.doneNext)
  await page.getByTestId('voice-card-done').click()

  // Skip the second; the third reads the English easy-onset text.
  await expect(page.getByTestId('voice-card-title')).toHaveText(titleOf(cards[1]))
  await page.getByTestId('voice-card-skip').click()
  await expect(page.getByTestId('voice-card-title')).toHaveText(titleOf(cards[2]))
  await expect(page.getByTestId('voice-card-text')).toContainText('In the evening I open all the windows')
  await page.getByTestId('voice-card-done').click()

  // The cool-down is the last card: Done goes back to the day.
  await expect(page.getByTestId('voice-card-title')).toHaveText(titleOf(cards[3]))
  await expect(page.getByTestId('voice-card-done')).toHaveText(S.voiceTraining.done)
  await page.getByTestId('voice-card-done').click()
  await expect(page.getByTestId('voice-training')).toBeVisible()
  await expect(items.nth(1)).toHaveAttribute('data-state', 'done')
  await expect(items.nth(2)).toHaveAttribute('data-state', 'skipped')
  await expect(items.nth(4)).toHaveAttribute('data-state', 'done')
  await expect(page.getByTestId('voice-training-all-sent')).toBeVisible()

  await expect.poll(async () => (await sent(page, '/api/voice/training/cards')).length - before).toBe(4)
  const mine = (await sent(page, '/api/voice/training/cards')).slice(before)
  expect(mine.map((r) => [r.body.card_id, r.body.outcome, r.body.plan_day]))
    .toEqual([[cards[0], 'done', 3], [cards[1], 'skipped', 3], [cards[2], 'done', 3], [cards[3], 'done', 3]])
  for (const r of mine) expect(r.body.id).toMatch(ULID)
  expect(new Set(mine.map((r) => r.body.id)).size).toBe(4)
})

test('before day 1: the VHI-10, then "Is your voice worse today?" and "worse" waits', async ({ page, context }) => {
  await scenario(context, 'voice_training_vhi10_before')
  await onboard(page)
  // The mock keeps every test's requests in one list, and tests run side by side: this
  // test's are the ones after here that carry its own answers.
  const vhiBefore = (await sent(page, '/api/voice/training/vhi10')).length
  const readyBefore = (await sent(page, '/api/voice/training/readiness')).length
  await openVoiceTraining(page)
  await page.getByTestId('voice-training-vhi-open').click()
  await expect(page.getByTestId('voice-vhi10')).toBeVisible()
  const save = page.getByTestId('vhi-save')
  for (let i = 0; i < 10; i++) {
    await expect(save).toBeDisabled()
    await page.getByTestId(`vhi-${i}-${i % 5}`).click()
  }
  await expect(save).toBeEnabled()
  await save.click()

  // The engine has the VHI-10: the page reads again and asks the question.
  await expect(page.getByTestId('voice-training-ready')).toBeVisible({ timeout: 15_000 })
  const vhi = (await sent(page, '/api/voice/training/vhi10')).slice(vhiBefore)
  expect(vhi.map((r) => [r.body.when, r.body.answers])).toEqual([['before', [0, 1, 2, 3, 4, 0, 1, 2, 3, 4]]])
  await page.getByTestId('voice-training-worse').click()
  await expect(page.getByTestId('voice-training-ready-line')).toHaveText(S.voiceTraining.readyTomorrow)
  await expect.poll(async () => (await sent(page, '/api/voice/training/readiness')).slice(readyBefore)
    .some((r) => r.body.answer === 'worse')).toBe(true)
  // The engine's answer keeps it for today: after it is read again, still no "No" button.
  await page.reload()
  await expect(page.getByTestId('voice-training-ready-line')).toHaveText(S.voiceTraining.readyTomorrow)
  await expect(page.getByTestId('voice-training-go')).toHaveCount(0)
})

test('"No" opens day 1, and its first item is the check', async ({ page, context }) => {
  await scenario(context, 'voice_training_readiness')
  await onboard(page)
  await openVoiceTraining(page)
  await page.getByTestId('voice-training-go').click()
  await expect(page.getByTestId('voice-training-day')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByTestId('voice-training-day')).toContainText(S.voiceTraining.dayTitle(1, 10))
  await expect(page.getByTestId('voice-training-items').locator('li').first()).toHaveAttribute('data-state', 'next')
  await page.getByTestId('voice-training-start').click()
  await expect(page.getByTestId('voice')).toBeVisible()
})

test('the library opens any card to practise, and records nothing', async ({ page, context }) => {
  await scenario(context, 'voice_training_day')
  await onboard(page)
  const before = (await sent(page, '/api/voice/training/cards')).length
  await openVoiceTraining(page)
  await page.getByTestId('voice-training-library').locator('summary').click()
  await page.getByTestId('voice-library-pulmo_water_resistance').click()
  await expect(page.getByTestId('voice-card-title')).toHaveText(titleOf('pulmo_water_resistance'))
  await expect(page.getByTestId('voice-card-device')).toHaveText(S.voiceTraining.needs('Pulmo-Train'))
  await expect(page.getByTestId('voice-card-skip')).toHaveCount(0)
  await page.getByTestId('voice-card-done').click()
  await expect(page.getByTestId('voice-training')).toBeVisible()
  expect((await sent(page, '/api/voice/training/cards')).length).toBe(before)
})
