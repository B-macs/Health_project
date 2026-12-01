// The voice results on the phone (2026-12-01): the voice card on Today and the Voice page,
// drawn to HTML without a browser from the engine's own results over made-up checks
// (dev/voice_results_fixture.json, made by scripts/make_voice_fixture.py). The page in a
// browser is e2e/today.spec.ts.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import { AppStateProvider, type AppState } from '../lib/appState'
import type { View } from '../lib/cache'
import { S } from '../strings'
import { shortDate } from '../ui/parts'
import { TodayView } from './Today'
import { GROUPS, VoiceCard, VoiceResultsBody, numberAndUnit, shownLanguage, type VoiceResults } from './VoiceResults'

const LOCAL = '2026-10-20'

function state(): AppState {
  return {
    store: new HealthDB(`voice-results-${Math.random()}`), ctx: { key: 'k', engineDown: false },
    reduced: true, pick: null, showDay: () => undefined, go: () => undefined,
  }
}
const draw = (node: ReactNode) => renderToStaticMarkup(<AppStateProvider value={state()}>{node}</AppStateProvider>)
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ')
const results = (): VoiceResults => fx.voiceResultsFor(LOCAL, new Set())
const none = (): VoiceResults => fx.voiceResultsFor(LOCAL, new Set(['voice_none']))

describe('the voice card on Today', () => {
  it('leads with how the voice carried on the newest check day, in its language', () => {
    const data = results()
    const card = data.card!
    const html = draw(<VoiceCard data={data} />)
    expect(html).toMatch(/data-testid="voice-card"/)
    expect(text(html)).toContain(S.voiceResults.checkOf(card.language, shortDate(card.date)))
    expect(text(html)).toContain(S.voiceResults.carryIntro)
    expect(card.figures.map((f) => f.key)).toEqual(['carry_loudness', 'carry_upper_tones', 'carry_pitch'])
    for (const figure of card.figures) {
      expect(html).toContain(`data-testid="voice-card-${figure.key}"`)
      expect(text(html)).toContain(figure.display)
      expect(text(html)).toContain(S.voiceResults.figures[figure.key])
    }
    expect(text(html)).toContain(S.voice.range(card.baseline.days, card.baseline.needed, card.baseline.language))
  })

  it('says where a figure stands against the owner’s own range, once the range is set', () => {
    const data = results()
    const judged = data.card!.figures.filter((f) => f.against_range)
    expect(judged.length).toBeGreaterThan(0)
    const html = text(draw(<VoiceCard data={data} />))
    for (const figure of judged) expect(html).toContain(S.voiceResults.against[figure.against_range!])
    const before = { ...data, card: { ...data.card!, figures: data.card!.figures.map((f) => ({ ...f, against_range: null })) } }
    const plain = text(draw(<VoiceCard data={before} />))
    for (const word of Object.values(S.voiceResults.against)) expect(plain).not.toContain(word)
  })

  it('prints a figure’s unit beside its number, in the small size', () => {
    expect(numberAndUnit('+2.4 semitones')).toEqual(['+2.4', 'semitones'])
    expect(numberAndUnit('−40.2 dB')).toEqual(['−40.2', 'dB'])
    expect(numberAndUnit('80%')).toEqual(['80%', ''])
    expect(draw(<VoiceCard data={results()} />)).toMatch(/class="figure__unit"/)
  })

  it('says there is no check yet, never a number, before the first check', () => {
    const html = text(draw(<VoiceCard data={none()} />))
    expect(html).toContain(S.voiceResults.none)
    expect(html).not.toContain('dB')
  })

  it('sits on Today under sleep and strain when the results are for the day shown', () => {
    const view: View<never> = { data: undefined, fetchedAt: null, state: 'loading' }
    const withCard = draw(<TodayView view={view} week={undefined} plan={undefined} shownDay={LOCAL} voice={results()} />)
    expect(withCard).toMatch(/data-testid="voice-card"/)
    const without = draw(<TodayView view={view} week={undefined} plan={undefined} shownDay={LOCAL} />)
    expect(without).not.toMatch(/data-testid="voice-card"/)
  })
})

describe('the Voice page', () => {
  it('opens on the card’s language, with a switch between the languages', () => {
    const data = results()
    const html = draw(<VoiceResultsBody data={data} onRecord={() => undefined} />)
    expect(shownLanguage(data, null)?.language).toBe(data.card!.language)
    expect(shownLanguage(data, 'fr')?.code).toBe('fr')
    for (const lang of data.languages) expect(html).toContain(`data-testid="voice-language-${lang.code}"`)
    expect(html).toMatch(/aria-pressed="true"[^>]*data-testid="voice-language-en"/)
  })

  it('shows every figure of the language in its group, how the voice carries open first', () => {
    const data = results()
    const english = data.languages.find((l) => l.code === 'en')!
    const html = draw(<VoiceResultsBody data={data} onRecord={() => undefined} />)
    for (const series of english.series) {
      expect(html).toContain(`data-testid="voice-series-${series.key}"`)
      expect(text(html)).toContain(series.latest.display)
    }
    expect(html).toMatch(/<details[^>]*open=""[^>]*data-testid="voice-group-carry"/)
    expect(html).not.toMatch(/<details[^>]*open=""[^>]*data-testid="voice-group-vowel"/)
    const groups = [...html.matchAll(/data-testid="voice-group-([a-z]+)"/g)].map((m) => m[1])
    expect(groups).toEqual(GROUPS.filter((g) => english.series.some((s) => s.group === g)))
    // One chart per figure, and the range shaded where the engine set one.
    expect((html.match(/class="ichart"/g) ?? []).length).toBe(english.series.length)
    expect((html.match(/class="ichart__band"/g) ?? []).length).toBe(english.series.filter((s) => s.band).length)
  })

  it('says what the days after the range show, and lists the throat answers', () => {
    const data = results()
    const english = data.languages.find((l) => l.code === 'en')!
    const html = text(draw(<VoiceResultsBody data={data} onRecord={() => undefined} />))
    for (const series of english.series.filter((s) => s.since_baseline)) {
      expect(html).toContain(S.voiceResults.since[series.since_baseline!])
    }
    expect(html).toContain(S.voiceResults.throat)
    for (const t of english.throat) expect(html).toContain(S.voice.throatAnswers[t.answer])
  })

  it('shows a French day’s pronunciation and melody, with no range before five days', () => {
    const data = results()
    const french = { ...data, card: { ...data.card!, language: 'French' } }
    const html = draw(<VoiceResultsBody data={french} onRecord={() => undefined} />)
    expect(html).toMatch(/data-testid="voice-group-pronunciation"/)
    expect(html).toMatch(/data-testid="voice-group-melody"/)
    expect(html).not.toMatch(/class="ichart__band"/)
  })

  it('says there is no check yet and offers to record one', () => {
    const html = draw(<VoiceResultsBody data={none()} onRecord={() => undefined} />)
    expect(html).toMatch(/data-testid="voice-results-none"/)
    expect(text(html)).toContain(S.voiceResults.record)
  })
})
