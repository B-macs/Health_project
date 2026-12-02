// The voice check in the browser (2026-11-30), on the mock engine's own plan
// (dev/voice_fixture.json, made by scripts/make_voice_fixture.py). Chromium only: it has a
// made-up microphone (a tone, no real sound), which Playwright's WebKit has not.
// - the tile on Training opens the voice training, whose check opens the page (2026-12-02);
//   the page asks for the room first;
// - a recording is really recorded: the microphone is asked for raw sound, the samples are
//   read, the phone builds a WAV and sends it once, with its own report of the capture;
// - the room recording stops by itself, and a usable recording moves on to the next one;
// - a rejected recording shows the engine's reason and is recorded again; a limited one is
//   kept or recorded again;
// - a recording made with the engine down waits in the outbox and is sent later, once: the
//   page says it is kept on the phone, lists it as not checked yet, and goes on;
// - the answer that comes later is taken up: a usable one is listed, a rejected one brings
//   the page back to that recording with the engine's reason;
// - a finished check asks "Did your throat stay easy?" (2026-12-01): the answer is sent once,
//   about the check its recordings were sent under, and is shown as kept from the engine's
//   own answer, also after the page is loaded again.
//
// This spec does NOT take `test` from helpers.ts: that one removes the audio context so the
// session's bells never sound, and the recorder needs one. Nothing here plays a sound (the
// recorder's output is silent), and the browser is muted all the same.
import { test as base, expect, type BrowserContext, type Page } from '@playwright/test'
import { S } from '../src/strings'
import { VOICE_REASON } from '../dev/fixtures'
import { ORIGIN, controlled, onboard, openTraining, setEngineDown } from './helpers'

const test = base.extend({})
test.use({
  launchOptions: { args: ['--mute-audio', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] },
  permissions: ['microphone'],
})
test.skip(({ browserName }) => browserName !== 'chromium', 'the made-up microphone is Chromium’s')

type Take = {
  session_id: string; take_id: string; kind: string; captured_at: string; audio_wav_base64: string
  capture: { voice_processing_off: boolean | null; bluetooth: boolean | null; clock_seconds: number; context_sample_rate_hz: number; track_settings: Record<string, unknown> }
}
type Received = { method: string; path: string; body: Take; day: string }

const ULID = /^[0-9A-HJKMNP-TV-Z]{26}$/

async function takes(page: Page, session?: string): Promise<Take[]> {
  const all = (await (await page.request.get(`${ORIGIN}/api/dev/received`)).json()) as Received[]
  return all.filter((r) => r.path === '/api/voice/takes' && (!session || r.body.session_id === session)).map((r) => r.body)
}

async function scenario(context: BrowserContext, tag: string, week = ''): Promise<void> {
  await context.addCookies([{ name: 'e2e_run', value: tag, url: ORIGIN }])
  if (week) await context.addCookies([{ name: 'e2e_week', value: week, url: ORIGIN }])
}

async function openVoice(page: Page): Promise<void> {
  await openTraining(page)
  await page.getByTestId('tile-voice').click()
  // The voice training first (2026-12-02): before his own range is set, its check.
  await expect(page.getByTestId('voice-training')).toBeVisible()
  await page.getByTestId('voice-training-check').click()
  await expect(page.getByTestId('voice')).toBeVisible()
  await expect(page.getByTestId('voice-take')).toBeVisible()
}

const kind = (page: Page) => page.getByTestId('voice-take').getAttribute('data-kind')

async function answers(page: Page): Promise<{ session_id: string; throat: string }[]> {
  const all = (await (await page.request.get(`${ORIGIN}/api/dev/received`)).json()) as
    { path: string; body: { session_id: string; throat: string } }[]
  return all.filter((r) => r.path === '/api/voice/answers').map((r) => r.body)
}

/** Record the current recording: the room stops by itself, the others on Stop. */
async function record(page: Page): Promise<void> {
  const room = (await kind(page)) === 'room'
  await page.getByTestId('voice-record').click()
  await expect(page.getByTestId('voice-recording')).toBeVisible()
  if (!room) {
    const stop = page.getByTestId('voice-stop')
    await expect(stop).toBeEnabled({ timeout: 20_000 })
    await stop.click()
  }
  await expect(page.getByTestId('voice-recording')).toBeHidden({ timeout: 20_000 })
}

test('the voice tile opens the training, its check, and a recording is recorded raw and sent once', async ({ page, context }) => {
  await scenario(context, `voice-${Date.now()}`)
  await onboard(page)
  await openTraining(page)
  await expect(page.getByTestId('tile-voice')).toContainText(S.voiceTraining.title)
  await openVoice(page)
  expect(await kind(page)).toBe('room')
  await expect(page.getByTestId('voice-take')).toContainText(S.voice.recordingOf(1, 4))

  await record(page)
  // The room is usable: the page moves on to the held "aah" without a question.
  await expect.poll(() => kind(page), { timeout: 20_000 }).toBe('vowel')
  await expect(page.getByTestId('voice-takes').locator('li[data-status="usable"]')).toHaveCount(1)

  const sent = await takes(page)
  expect(sent).toHaveLength(1)
  const room = sent[0]
  expect(room.kind).toBe('room')
  expect(room.session_id).toMatch(ULID)
  expect(room.take_id).toMatch(ULID)
  expect(room.captured_at).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/)
  // An uncompressed mono 16-bit WAV, built on the phone: about 3 seconds of it.
  const header = Buffer.from(room.audio_wav_base64, 'base64')
  expect(header.subarray(0, 4).toString('latin1')).toBe('RIFF')
  expect(header.readUInt16LE(20)).toBe(1)
  expect(header.readUInt16LE(22)).toBe(1)
  expect(header.readUInt16LE(34)).toBe(16)
  const rate = header.readUInt32LE(24)
  const seconds = header.readUInt32LE(40) / 2 / rate
  expect(seconds).toBeGreaterThan(2.5)
  expect(seconds).toBeLessThan(4)
  // The phone's own report: the processing was asked off and the browser said it was.
  expect(room.capture.track_settings.echoCancellation).toBe(false)
  expect(room.capture.voice_processing_off).toBe(true)
  expect(room.capture.bluetooth).toBe(false)
  expect(room.capture.context_sample_rate_hz).toBe(rate)
  expect(Math.abs(room.capture.clock_seconds - seconds)).toBeLessThan(0.3)

  // Back goes to the voice training, which the check is the first item of.
  await page.getByRole('button', { name: S.extras.back }).click()
  await expect(page.getByTestId('voice-training')).toBeVisible()
})

test('a rejected recording shows the engine’s reason and is recorded again', async ({ page, context }) => {
  await scenario(context, `voice-reject-${Date.now()}`, 'voice_reject')
  await onboard(page)
  await openVoice(page)
  // The mock keeps every test's recordings in one list: this test's are the ones after here.
  const before = (await takes(page)).length
  await record(page)
  await expect.poll(() => kind(page), { timeout: 20_000 }).toBe('vowel')
  await record(page)
  await expect(page.getByTestId('voice-rejected')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByTestId('voice-reasons')).toContainText(VOICE_REASON.slice(3))
  expect(await kind(page)).toBe('vowel')
  await page.getByTestId('voice-again').click()
  await record(page)
  await expect.poll(() => kind(page), { timeout: 20_000 }).toBe('reading_en')
  await expect(page.getByTestId('voice-text')).toBeVisible()

  const sent = (await takes(page)).slice(before)
  expect(sent.map((t) => t.kind)).toEqual(['room', 'vowel', 'vowel'])
  // The second vowel is a new recording with its own id, in the same check.
  expect(sent[1].take_id).not.toBe(sent[2].take_id)
  expect(new Set(sent.map((t) => t.session_id)).size).toBe(1)
})

test('a limited recording is kept or recorded again', async ({ page, context }) => {
  await scenario(context, `voice-limited-${Date.now()}`, 'voice_limited')
  await onboard(page)
  await openVoice(page)
  await record(page)
  await expect(page.getByTestId('voice-limited')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByTestId('voice-warnings')).toContainText('voice processing')
  expect(await kind(page)).toBe('room')
  await page.getByTestId('voice-again').click()
  expect(await kind(page)).toBe('room')
  await record(page)
  await expect(page.getByTestId('voice-limited')).toBeVisible({ timeout: 20_000 })
  await page.getByTestId('voice-keep').click()
  await expect.poll(() => kind(page)).toBe('vowel')
  await expect(page.getByTestId('voice-takes').locator('li[data-status="limited"]')).toHaveCount(1)
})

test('a recording made with the engine down waits on the phone and is sent later, once @outbox', async ({ page, context }) => {
  const tag = `voice-offline-${Date.now()}`
  await scenario(context, tag)
  await onboard(page)
  await controlled(page)
  await openVoice(page)
  const before = (await takes(page)).length
  await setEngineDown(context, true)
  await record(page)
  // The try to send fails: the page says at once that the recording is kept on the phone.
  await expect(page.getByTestId('voice-held')).toBeVisible({ timeout: 15_000 })
  expect(await kind(page)).toBe('room')
  expect(await page.evaluate(() => window.__health!.outbox().then((o) => o.length))).toBe(1)
  // It goes on to the next recording, and lists the room as not checked yet, never as recorded.
  await page.getByTestId('voice-go-on').click()
  await expect.poll(() => kind(page)).toBe('vowel')
  const list = page.getByTestId('voice-takes')
  await expect(list.locator('li[data-status="sent"]')).toHaveCount(1)
  await expect(list.locator('li[data-status="usable"]')).toHaveCount(0)
  await setEngineDown(context, false)
  // The outbox tries again by itself; the late answer is taken up, and the page stays where it is.
  await expect(list.locator('li[data-status="usable"]')).toHaveCount(1, { timeout: 45_000 })
  await expect(list.locator('li[data-status="sent"]')).toHaveCount(0)
  expect(await kind(page)).toBe('vowel')
  expect(await page.evaluate(() => window.__health!.outbox().then((o) => o.length))).toBe(0)
  const sent = (await takes(page)).slice(before)
  expect(sent.filter((t) => t.kind === 'room')).toHaveLength(1)
})

test('a late answer that rejects a recording brings the page back to it, with the reason @outbox', async ({ page, context }) => {
  await scenario(context, `voice-late-${Date.now()}`, 'voice_reject')
  await onboard(page)
  await controlled(page)
  await openVoice(page)
  const before = (await takes(page)).length
  await record(page)
  await expect.poll(() => kind(page), { timeout: 20_000 }).toBe('vowel')
  // The held "aah" cannot be sent: the page says so and goes on to the reading.
  await setEngineDown(context, true)
  await record(page)
  await expect(page.getByTestId('voice-held')).toBeVisible({ timeout: 15_000 })
  expect(await kind(page)).toBe('vowel')
  await page.getByTestId('voice-go-on').click()
  await expect.poll(() => kind(page)).toBe('reading_en')
  await setEngineDown(context, false)
  // The engine's answer comes later and rejects the "aah": the page is back on it.
  await expect(page.getByTestId('voice-rejected')).toBeVisible({ timeout: 45_000 })
  expect(await kind(page)).toBe('vowel')
  await expect(page.getByTestId('voice-reasons')).toContainText(VOICE_REASON.slice(3))
  await page.getByTestId('voice-again').click()
  await record(page)
  await expect.poll(() => kind(page), { timeout: 20_000 }).toBe('reading_en')
  await expect(page.getByTestId('voice-takes').locator('li[data-status="usable"]')).toHaveCount(2)
  const sent = (await takes(page)).slice(before)
  expect(sent.map((t) => t.kind)).toEqual(['room', 'vowel', 'vowel'])
  expect(new Set(sent.map((t) => t.session_id)).size).toBe(1)
})

test('a finished check asks how the throat felt, and keeps the answer with the check', async ({ page, context }) => {
  // A whole check is about half a minute of recording.
  test.setTimeout(150_000)
  await scenario(context, `voice-throat-${Date.now()}`)
  await onboard(page)
  await openVoice(page)
  const before = (await takes(page)).length
  for (let n = 1; n <= 4; n += 1) {
    const at = await kind(page)
    await record(page)
    if (n < 4) await expect.poll(() => kind(page), { timeout: 20_000 }).not.toBe(at)
  }
  await expect(page.getByTestId('voice-done')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByTestId('voice-throat')).toContainText(S.voice.throatQuestion)
  await expect(page.getByTestId('voice-throat').locator('[aria-pressed="true"]')).toHaveCount(0)

  await page.getByTestId('voice-throat-slightly_tight').click()
  await expect(page.getByTestId('voice-throat-line')).toContainText(S.voice.throatKept, { timeout: 20_000 })
  await expect(page.getByTestId('voice-throat-slightly_tight')).toHaveAttribute('aria-pressed', 'true')
  const session = (await takes(page)).slice(before)[0].session_id
  const sent = (await answers(page)).filter((a) => a.session_id === session)
  expect(sent).toEqual([expect.objectContaining({ session_id: session, throat: 'slightly_tight' })])

  // Loaded again, the page reads the answer from the engine.
  await page.reload()
  await expect(page.getByTestId('voice-throat-slightly_tight')).toHaveAttribute('aria-pressed', 'true', { timeout: 20_000 })
  await expect(page.getByTestId('voice-throat-line')).toContainText(S.voice.throatKept)
})
