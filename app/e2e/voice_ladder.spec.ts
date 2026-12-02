// The French grade ladder in the browser (2026-12-02), on the mock engine's own answers at each
// of its steps (dev/voice_training_fixture.json, made by scripts/make_voice_fixture.py).
// - during the plan the ladder waits, every grade listed;
// - a grade of his own answer: the test reads its text, waits for both answers, sends his
//   answer once through the outbox, and the page then shows the result in words;
// - a grade judged on the check: the page sends him to the check on a French day, and says the
//   next French check is the test on an English one;
// - the contrast is recorded on the check's own page, its four recordings listed by the engine.
import { type BrowserContext, type Page } from '@playwright/test'
import * as fx from '../dev/fixtures'
import { S } from '../src/strings'
import { ORIGIN, expect, onboard, openTraining, test } from './helpers'

type Received = { method: string; path: string; body: Record<string, unknown>; day: string }

const ULID = /^[0-9A-HJKMNP-TV-Z]{26}$/

async function scenario(context: BrowserContext, week: string): Promise<void> {
  await context.addCookies([{ name: 'e2e_run', value: `voice-ladder-${Date.now()}-${Math.random()}`, url: ORIGIN }])
  await context.addCookies([{ name: 'e2e_week', value: week, url: ORIGIN }])
}

async function sent(page: Page, path: string): Promise<Received[]> {
  const all = (await (await page.request.get(`${ORIGIN}/api/dev/received`)).json()) as Received[]
  return all.filter((r) => r.path === path)
}

async function openLadder(page: Page): Promise<void> {
  await openTraining(page)
  await page.getByTestId('tile-voice').click()
  await expect(page.getByTestId('voice-ladder')).toBeVisible()
}

const ladderAt = (stage: string) => fx.voiceTrainingFor('2026-12-14', fx.newRun(), new Set([`voice_training_${stage}`])).ladder!

test('during the plan the ladder waits, with every grade listed', async ({ page, context }) => {
  await scenario(context, 'voice_training_day')
  await onboard(page)
  await openLadder(page)
  await expect(page.getByTestId('voice-ladder')).toHaveAttribute('data-stage', 'locked')
  await expect(page.getByTestId('voice-ladder')).toContainText(S.voiceLadder.lockedLine)
  await page.getByTestId('voice-ladder-grades').locator('summary').click()
  await expect(page.getByTestId('voice-ladder-grades').locator('li')).toHaveCount(8)
})

test('a grade of his own answer: read, answer both questions, sent once, then the result in words', async ({ page, context }) => {
  await scenario(context, 'voice_training_ladder_grade1')
  await onboard(page)
  const before = (await sent(page, '/api/voice/ladder/attempts')).length
  await openLadder(page)
  await expect(page.getByTestId('voice-ladder-grade')).toHaveAttribute('data-grade', '1')
  await expect(page.getByTestId('voice-ladder-passing')).toHaveText(S.voiceLadder.passingDays(0, 3))
  await page.getByTestId('voice-ladder-take-test').click()

  await expect(page.getByTestId('voice-ladder-test')).toBeVisible()
  const current = ladderAt('ladder_grade1').current!
  await expect(page.getByTestId('voice-ladder-text')).toHaveText(current.text!)
  await expect(page.getByTestId('voice-ladder-technique')).toContainText(current.self_check!)
  await expect(page.getByTestId('voice-ladder-save')).toBeDisabled()
  await page.getByTestId('voice-ladder-technique-yes').click()
  await expect(page.getByTestId('voice-ladder-save'), 'both answers first').toBeDisabled()
  await page.getByTestId('voice-ladder-ease-easy').click()
  await page.getByTestId('voice-ladder-save').click()

  await expect(page.getByTestId('voice-training')).toBeVisible()
  await expect(page.getByTestId('voice-ladder-today')).toContainText(S.voiceLadder.todayCounts(1))
  await expect(page.getByTestId('voice-ladder-lines')).toContainText(S.voiceLadder.lines.technique_yes[0])
  await expect(page.getByTestId('voice-ladder-take-test')).toHaveCount(0)
  await expect.poll(async () => (await sent(page, '/api/voice/ladder/attempts')).length).toBe(before + 1)
  const [body] = (await sent(page, '/api/voice/ladder/attempts')).slice(before).map((r) => r.body)
  expect(body).toMatchObject({ grade: 1, technique: 'yes', ease: 'easy' })
  expect(body.id).toMatch(ULID)
})

test('a grade judged on the check: the French check is today\'s test, or the next French one is', async ({ page, context }) => {
  await scenario(context, 'voice_training_ladder_grade2_french')
  await onboard(page)
  await openLadder(page)
  await expect(page.getByTestId('voice-ladder-check')).toContainText(S.voiceLadder.checkToday)
  await page.getByTestId('voice-ladder-open-check').click()
  await expect(page.getByTestId('voice')).toBeVisible()

  await scenario(context, 'voice_training_ladder_grade2_english')
  await page.reload()
  await openLadder(page)
  await expect(page.getByTestId('voice-ladder-check')).toContainText(S.voiceLadder.checkOtherDay('English'))
  await expect(page.getByTestId('voice-ladder-open-check')).toHaveCount(0)
})

test('the ladder and its test fit the screen\'s width', async ({ page, context }) => {
  await scenario(context, 'voice_training_ladder_grade1_tested')
  await onboard(page)
  const sideways = () => page.evaluate(() => {
    const scroller = document.querySelector('.scroller') as HTMLElement | null
    return scroller ? scroller.scrollWidth - scroller.clientWidth : 0
  })
  await openLadder(page)
  await page.getByTestId('voice-ladder-grades').locator('summary').click()
  expect(await sideways()).toBeLessThanOrEqual(1)
  await scenario(context, 'voice_training_ladder_grade3_own')
  await page.goto('/#/training/voice/ladder/test')
  await expect(page.getByTestId('voice-ladder-text')).toBeVisible()
  expect(await sideways()).toBeLessThanOrEqual(1)
})

test('the contrast is recorded on the check\'s own page, its recordings listed by the engine', async ({ page, context }) => {
  await scenario(context, 'voice_training_ladder_contrast')
  await onboard(page)
  await openLadder(page)
  await expect(page.getByTestId('voice-ladder-contrast')).toContainText(S.voiceLadder.contrastLine)
  await page.getByTestId('voice-ladder-contrast-record').click()
  await expect(page.getByTestId('voice')).toBeVisible()
  await expect(page.getByRole('heading', { name: S.voiceLadder.contrastPage })).toBeVisible()
  const titles = fx.voiceLadderRecording('contrast', '2026-12-14', fx.newRun())!.takes.map((t) => t.title)
  await expect(page.getByTestId('voice-takes').locator('li')).toHaveCount(titles.length)
  for (const [n, title] of titles.entries()) await expect(page.getByTestId('voice-takes').locator('li').nth(n)).toContainText(title)
  await expect(page.getByTestId('voice-take')).toHaveAttribute('data-kind', 'contrast_glide_en')
  await expect(page.getByTestId('voice-text')).toContainText('see → sue')
})
