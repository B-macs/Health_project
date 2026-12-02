// The voice training's page at each stage, drawn to HTML without a browser (react-dom/server),
// from the engine's own answers (dev/voice_training_fixture.json). The card's countdown and the
// walk through a day are in a browser in e2e/voice_training.spec.ts.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import { AppStateProvider, type AppState } from '../lib/appState'
import type { VoiceTraining } from '../lib/voiceTraining'
import { S } from '../strings'
import { StageBody, VhiTotals, VoiceTile, tileLine } from './VoiceTraining'

const LOCAL = '2026-12-14'
const at = (stage: string): VoiceTraining => fx.voiceTrainingFor(LOCAL, fx.newRun(), new Set([`voice_training_${stage}`]))

function state(): AppState {
  return {
    store: new HealthDB(`voice-training-screen-${Math.random()}`), ctx: { key: 'k', engineDown: false },
    reduced: true, pick: null, showDay: () => undefined, go: () => undefined,
  }
}
const draw = (node: ReactNode) => renderToStaticMarkup(<AppStateProvider value={state()}>{node}</AppStateProvider>)
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&quot;/g, '"')
  .replace(/&amp;/g, '&').replace(/\s+/g, ' ')

describe('the voice training tile', () => {
  it('says where the training stands', () => {
    expect(tileLine(undefined)).toBe(S.voice.tileOpen)
    const range = at('range')
    expect(tileLine(range)).toBe(S.voiceTraining.tileRange(5, 10))
    expect(tileLine(at('vhi10_before'))).toBe(S.voiceTraining.tileVhi)
    expect(tileLine(at('readiness'))).toBe(S.voiceTraining.tileReady)
    const day = at('day')
    expect(tileLine(day)).toBe(S.voiceTraining.tileDay(3, 10, day.day!.about_minutes))
    expect(tileLine(at('done_today'))).toBe(S.voiceTraining.tileDoneToday(3))
  })

  it('is the wide third tile with its own name', () => {
    const html = draw(<VoiceTile />)
    expect(html).toMatch(/class="card tile tile--button tile--wide" data-testid="tile-voice"/)
    expect(text(html)).toContain(S.voiceTraining.title)
  })
})

describe('the voice training page', () => {
  it('first sets his own range in both languages, with the check to do', () => {
    const t = at('range')
    const html = text(draw(<StageBody t={t} />))
    for (const r of t.ranges) expect(html).toContain(S.voiceTraining.rangeLine(r.language, r.days, r.needed))
    expect(html).toContain(S.voiceTraining.rangeNote)
    expect(draw(<StageBody t={t} />)).toMatch(/data-testid="voice-training-check"/)
    expect(t.library).toEqual([])
  })

  it('then asks the VHI-10, then whether the voice is worse today', () => {
    expect(draw(<StageBody t={at('vhi10_before')} />)).toMatch(/data-testid="voice-training-vhi-open"/)
    const ready = draw(<StageBody t={at('readiness')} />)
    expect(text(ready)).toContain(S.voiceTraining.readyQuestion)
    expect(ready).toMatch(/data-testid="voice-training-worse"/)
    expect(ready).toMatch(/data-testid="voice-training-go"/)
    const worse = draw(<StageBody t={at('readiness_worse')} />)
    expect(text(worse)).toContain(S.voiceTraining.readyTomorrow)
    expect(worse).not.toMatch(/data-testid="voice-training-go"/)
  })

  it('lists the day: the check first, then the cards, with Start on the next one only', () => {
    const t = at('day')
    const html = draw(<StageBody t={t} />)
    expect(text(html)).toContain(S.voiceTraining.dayTitle(3, 10))
    expect(text(html)).toContain(S.voiceTraining.check)
    const cards = t.day!.items.filter((i) => i.kind === 'card')
    for (const item of cards) expect(text(html)).toContain(t.cards.find((c) => c.card_id === item.card_id)!.title)
    expect((html.match(/data-testid="voice-training-start"/g) ?? []).length).toBe(1)
    expect(html).toMatch(/data-state="done"/)
    expect(text(html)).toContain(S.voiceTraining.states.done)
    expect(draw(<StageBody t={at('day_check')} />)).toMatch(/<li data-state="next"><span class="voice__plan-name"><span>Voice check/)
  })

  it('says a finished day opens the next one tomorrow', () => {
    const html = text(draw(<StageBody t={at('done_today')} />))
    expect(html).toContain(S.voiceTraining.doneTodayTitle(3))
    expect(html).toContain(S.voiceTraining.doneTodayLine)
  })

  it('shows the VHI-10 totals kept', () => {
    const html = text(draw(<VhiTotals totals={[{ when: 'before', date: '2026-12-13', total: 12 }, { when: 'after', date: '2026-12-30', total: 7 }]} />))
    expect(html).toContain(S.voiceTraining.vhiTotal('before', 12))
    expect(html).toContain(S.voiceTraining.vhiTotal('after', 7))
    expect(draw(<VhiTotals totals={[]} />)).toBe('')
  })

  it('sends every card’s words, and the library once day 1 has opened', () => {
    const t = at('day')
    expect(t.cards.length).toBe(43)
    expect(t.library.flatMap((g) => g.card_ids).length).toBe(43)
    for (const card of t.cards) expect(card.steps.length).toBe(4)
  })
})
