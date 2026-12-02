// The French grade ladder's section on the voice training page at each of its steps, drawn to
// HTML without a browser (react-dom/server), from the engine's own answers
// (dev/voice_training_fixture.json). Taking a test and its recordings are in a browser in
// e2e/voice_ladder.spec.ts.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import * as fx from '../../dev/fixtures'
import { HealthDB } from '../db/schema'
import { AppStateProvider, type AppState } from '../lib/appState'
import type { VoiceTraining } from '../lib/voiceTraining'
import { S } from '../strings'
import { LadderSection, ladderSource, lineWords } from './VoiceLadder'

const LOCAL = '2026-12-14'
const at = (stage: string): VoiceTraining => fx.voiceTrainingFor(LOCAL, fx.newRun(), new Set([`voice_training_${stage}`]))

function state(): AppState {
  return {
    store: new HealthDB(`voice-ladder-screen-${Math.random()}`), ctx: { key: 'k', engineDown: false },
    reduced: true, pick: null, showDay: () => undefined, go: () => undefined,
  }
}
const draw = (node: ReactNode) => renderToStaticMarkup(<AppStateProvider value={state()}>{node}</AppStateProvider>)
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&quot;/g, '"')
  .replace(/&amp;/g, '&').replace(/\s+/g, ' ')
const section = (stage: string) => draw(<LadderSection t={at(stage)} />)

describe('the French grades on the voice training page', () => {
  it('wait for the plan, with all eight grades listed', () => {
    const html = section('day')
    expect(html).toMatch(/data-stage="locked"/)
    expect(text(html)).toContain(S.voiceLadder.lockedLine)
    for (const grade of at('day').ladder!.grades) expect(text(html)).toContain(`${grade.number}. ${grade.title}`)
    expect(html).not.toMatch(/data-testid="voice-ladder-take-test"/)
  })

  it('then ask for the contrast first', () => {
    const html = section('ladder_contrast')
    expect(text(html)).toContain(S.voiceLadder.contrastLine)
    expect(html).toMatch(/data-testid="voice-ladder-contrast-record"/)
  })

  it('show grade 1 of his own answer with today\'s test, its practice card and the rule', () => {
    const t = at('ladder_grade1')
    const html = section('ladder_grade1')
    expect(html).toMatch(/data-grade="1"/)
    expect(text(html)).toContain(S.voiceLadder.gradeOf(1, 8))
    expect(text(html)).toContain(S.voiceLadder.passingDays(0, 3))
    expect(html).toMatch(/data-testid="voice-ladder-take-test"/)
    expect(html).toMatch(/data-testid="voice-ladder-practise-french_home_base"/)
    expect(text(html)).toContain(S.voiceLadder.rule(3))
    expect(t.ladder!.current!.self_check).toBeTruthy()
  })

  it('after today\'s test, show its result in words and the next test tomorrow', () => {
    const html = section('ladder_grade1_tested')
    expect(text(html)).toContain(S.voiceLadder.todayCounts(1))
    expect(text(html)).toContain(S.voiceLadder.lines.technique_yes[0])
    expect(text(html)).toContain(S.voiceLadder.lines.throat_easy[0])
    expect(text(html)).toContain(S.voiceLadder.nextTomorrow)
    expect(html).not.toMatch(/data-testid="voice-ladder-take-test"/)
  })

  it('make the French check today\'s test on a grade judged on it, or say the next French one is', () => {
    const french = section('ladder_grade2_french')
    expect(text(french)).toContain(S.voiceLadder.checkToday)
    expect(french).toMatch(/data-testid="voice-ladder-open-check"/)
    const english = section('ladder_grade2_english')
    expect(text(english)).toContain(S.voiceLadder.checkOtherDay('English'))
    expect(english).not.toMatch(/data-testid="voice-ladder-open-check"/)
    const tested = section('ladder_grade2_tested')
    expect(text(tested)).toContain(S.voiceLadder.lines.tongue_forward[0])
    expect(text(tested)).toContain(S.voiceLadder.lines.lips_rounded[0])
  })

  it('say when the app could not tell his English from his French, and make the grade his own answer', () => {
    const html = section('ladder_grade3_own')
    expect(text(html)).toContain(S.voiceLadder.notHeard)
    expect(html).toMatch(/data-testid="voice-ladder-take-test"/)
    expect(section('ladder_grade2_french')).not.toMatch(/data-testid="voice-ladder-not-heard"/)
  })

  it('record grade 8\'s test of its own, and end with all eight passed', () => {
    expect(section('ladder_grade8')).toMatch(/data-testid="voice-ladder-record-test"/)
    expect(text(section('ladder_complete'))).toContain(S.voiceLadder.completeTitle)
  })

  it('show nothing from an answer kept on the phone from before the ladder', () => {
    expect(draw(<LadderSection t={{ ...at('day'), ladder: undefined }} />)).toBe('')
  })
})

describe('a test\'s result', () => {
  it('has words for every thing the engine can say a test looked at, never a figure', () => {
    const keys = ['tongue_forward', 'lips_rounded', 'vowels_held', 'question_rises', 'answer_settles',
      'starts_from_anchor', 'quality_holds', 'pitch_holds', 'technique_yes', 'technique_partly', 'technique_not_yet',
      'throat_easy', 'throat_slightly_tight', 'throat_tight', 'throat_unanswered']
    for (const key of keys) {
      for (const passed of [true, false]) {
        const words = lineWords({ key, passed })
        expect(words, `${key} ${passed}`).not.toBe(key)
        expect(words).toMatch(/^[A-Z][^0-9]*[.:]?$/)
      }
    }
    expect(lineWords({ key: 'tongue_forward', passed: false })).toBe(S.voiceLadder.lines.tongue_forward[1])
  })
})

describe('its recordings, on the check\'s own page', () => {
  it('read and send at the ladder\'s own addresses, and only grade 8 asks how the throat felt', () => {
    const contrast = ladderSource('contrast')
    expect(contrast.read).toBe('/api/voice/ladder/recording?test=contrast')
    expect(contrast.takes).toBe('/api/voice/ladder/takes')
    expect(contrast.answers).toBeNull()
    expect(contrast.isCheck).toBe(false)
    expect(ladderSource('carryover').answers).toBe('/api/voice/ladder/answers')
  })
})
