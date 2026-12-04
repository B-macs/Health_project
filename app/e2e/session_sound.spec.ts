// The session's sound stays on for the whole session (his logs, 2026-12-03): every stop of
// his music came when a countdown started the app's sound by itself (about 0.76 s on his
// iPhone); a start from a tap (0.02 s) never stopped it. Here a made-up audio player counts
// every start and stop while the daily tendon session runs its 5-second slow starts, holds
// and rests on a fake clock, in Chromium and in WebKit: the sound starts once, at the first
// tap, and is let go only when the session screen closes or the app goes to the background.
// The next tap starts it again. If this test fails, test on his iPhone with AirPods and
// Spotify before the change ships (CLAUDE.md, Key Rule 27).
import type { Page } from '@playwright/test'
import { S } from '../src/strings'
import { expect, leaveSession, onboard, openTab, test } from './helpers'

type Sound = { starts: number; stops: number; closes: number; sounds: number }

const sound = (page: Page) => page.evaluate(() => (window as unknown as { __sound: Sound }).__sound)
const step = async (page: Page) => Number(await page.locator('.screen.train[data-step]').getAttribute('data-step'))

/** Run the fake clock in steps of the session's own clock (200 ms), so the screen draws
 *  every step, as on the phone. */
async function run(page: Page, ms: number): Promise<void> {
  for (let gone = 0; gone < ms; gone += 200) await page.clock.runFor(200)
}

async function setVisible(page: Page, visible: boolean): Promise<void> {
  await page.evaluate((v) => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (v ? 'visible' : 'hidden') })
    document.dispatchEvent(new Event('visibilitychange'))
  }, visible)
}

test.beforeEach(async ({ page, context }) => {
  // After the helpers' own script, which takes the audio player away.
  await context.addInitScript(() => {
    const record = { starts: 0, stops: 0, closes: 0, sounds: 0 }
    const node = () => ({
      connect() {},
      start() { record.sounds += 1 },
      stop() {},
      type: '',
      frequency: { value: 0, setValueAtTime() {} },
      gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {}, linearRampToValueAtTime() {} },
    })
    class MadeUpAudio {
      state = 'suspended'
      currentTime = 0
      destination = {}
      onstatechange: (() => void) | null = null
      constructor() {
        ;(window as unknown as Record<string, unknown>).__audio = this
      }
      resume() {
        record.starts += 1
        this.state = 'running'
        return Promise.resolve()
      }
      suspend() {
        record.stops += 1
        this.state = 'suspended'
        return Promise.resolve()
      }
      close() {
        record.closes += 1
        this.state = 'closed'
        return Promise.resolve()
      }
      createOscillator() {
        return node()
      }
      createGain() {
        return node()
      }
    }
    const w = window as unknown as Record<string, unknown>
    w.__sound = record
    w.AudioContext = MadeUpAudio
  })
  await page.clock.install()
  await onboard(page)
  await openTab(page, S.nav.training)
  await page.getByTestId('tile-daily').click()
  await page.getByTestId('daily-start').click()
  await expect(page.locator('.exercise__name')).toBeVisible()
})

/** Three holds, each started by its own tap, as he runs them: each a 5-second slow start, a
 *  30-second hold with its 3-2-1, and the bell. */
async function threeHolds(page: Page): Promise<void> {
  for (let hold = 0; hold < 3; hold += 1) {
    await page.getByRole('button', { name: S.session.startHold }).click()
    await run(page, 40_000)
  }
  expect(await step(page)).toBeGreaterThanOrEqual(3)
  expect((await sound(page)).sounds).toBeGreaterThan(10)   // the ticks and the bells played
}

test('a whole session starts the sound once, at the first tap: no slow start, countdown or bell starts it again', async ({ page }) => {
  expect((await sound(page)).starts).toBe(0)
  await threeHolds(page)
  const during = await sound(page)
  expect(during).toMatchObject({ starts: 1, stops: 0 })
  test.info().annotations.push({ type: 'countdown_starts', description: String(during.starts - 1) })

  await leaveSession(page)
  await run(page, 5000)
  expect(await sound(page)).toMatchObject({ starts: 1, closes: 1 })
})

// His report of 2026-12-04: "the music stops now when I just use or open the health app".
// Outside a session screen the app holds no sound the phone could start again by itself.
test('after a session the app holds no sound: opening and using the app starts none', async ({ page }) => {
  await page.getByRole('button', { name: S.session.startHold }).click()
  await run(page, 1000)
  await leaveSession(page)
  // The phone takes the sound away just as the session screen closes.
  await page.evaluate(() => { (window as unknown as { __audio: { state: string } }).__audio.state = 'interrupted' })
  await run(page, 5000)
  const left = await sound(page)
  expect(left.closes).toBe(1)                     // closed, so the phone cannot start it again
  for (let open = 0; open < 3; open += 1) {
    await setVisible(page, false)
    await run(page, 1000)
    await setVisible(page, true)
    await openTab(page, S.nav.insights)
    await openTab(page, S.nav.training)
    await run(page, 5000)
  }
  expect(await sound(page)).toEqual(left)         // no start, no sound, outside a session
})

test('the check can see the fault: a sound the phone stopped, with no tap after, is started by the countdown', async ({ page }) => {
  await page.getByRole('button', { name: S.session.startHold }).click()
  await run(page, 1000)
  // The phone takes the sound away in the middle of the slow start, and no tap follows.
  await page.evaluate(() => { (window as unknown as { __audio: { state: string } }).__audio.state = 'interrupted' })
  await run(page, 40_000)
  const after = await sound(page)
  expect(after.starts).toBe(2)                   // the kind of start that stopped his music
  test.info().annotations.push({ type: 'countdown_starts_seen', description: String(after.starts - 1) })
})

test('the app in the background lets the sound go; back in front, the next tap starts it, not a countdown', async ({ page }) => {
  await page.getByRole('button', { name: S.session.startHold }).click()
  await run(page, 1000)
  await setVisible(page, false)
  expect(await sound(page)).toMatchObject({ starts: 1, stops: 1 })
  await setVisible(page, true)
  await page.locator('.topbar__title').click()   // any tap on the session screen
  await run(page, 60_000)
  expect(await sound(page)).toMatchObject({ starts: 2, stops: 1 })
})
