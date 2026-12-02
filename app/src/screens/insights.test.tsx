// Insights and Settings › Data (rebuild Phase 8, I1-I93), drawn without a browser from the
// engine's own answers over made-up data (dev/insights_fixture.json, made by
// scripts/make_insights_fixture.py through the engine itself). Each screen is drawn in its
// states: a saved answer while the engine is asked, the engine's fresh answer, not enough data
// (or the engine's refusal), and the engine down (the saved answer kept, with why).
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import fixture from '../../dev/insights_fixture.json'
import type { components } from '../generated/api'
import { HealthDB } from '../db/schema'
import { AppStateProvider } from '../lib/appState'
import type { View } from '../lib/cache'
import { S } from '../strings'
import { ChecksCard, ParseQueueCard, ShadowCard, SyncsCard, TableRows, type Shadow } from './DataTables'
import { InsightsHub } from './Insights'
import { EngineBody } from './InsightsEngine'
import { FlexibilityBody } from './InsightsFlexibility'
import { ColdGate, EarlyAnswer, Step } from './InsightsFlexibilityCapture'
import { flexibilityPath, goalOf, type Guide } from './FlexibilityShared'
import { MetabolismBody } from './InsightsMetabolism'
import { SleepArchBody } from './InsightsSleep'
import { REFERENCE_MISSING, StrengthBody } from './InsightsStrength'
import { thinLabels } from '../ui/InsightsCharts'
import { TrendsBody } from './InsightsTrends'
import { WarningsBody, warningsPath } from './InsightsWarnings'

type Schemas = components['schemas']
const F = fixture as unknown as {
  strength: Record<string, Schemas['StrengthOut']>
  metabolism: Record<string, Schemas['MetabolismOut']>
  flexibility_empty: Schemas['FlexibilityOut']
  flexibility_empty_a: Schemas['FlexibilityOut']
  flexibility_capturing: Schemas['FlexibilityOut']
  flexibility_populated: Schemas['FlexibilityOut']
  capture: { states: Schemas['FlexCapture'][] }
  engine: Schemas['EngineDataOut']
  queue: Schemas['QueueOut']
  warnings: Schemas['WarningsOut']
  trends: Schemas['TrendsOut']
  trends_closed: Schemas['TrendsOut']
  sleep_architecture: Schemas['SleepArchitectureOut']
  sleep_architecture_empty: Schemas['SleepArchitectureOut']
  tables: Record<string, Schemas['DataTableOut']>
  session_checks: Schemas['SessionChecksOut']
  settings: Schemas['SettingsOut']
}

const draw = (node: ReactNode) => renderToStaticMarkup(
  <AppStateProvider value={{
    store: new HealthDB(`insights-${Math.random()}`), ctx: { key: 'k', engineDown: false }, reduced: true, pick: null,
    showDay: () => undefined, go: () => undefined,
  }}>{node}</AppStateProvider>)
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&quot;/g, '"')
  .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/\s+/g, ' ')
const none = () => undefined

// The four states a card is drawn in.
const savedAt = '2026-10-20T06:00:00Z'
const saved = <T,>(data: T): View<T> => ({ data, fetchedAt: savedAt, state: 'loading' })
const fresh = <T,>(data: T): View<T> => ({ data, fetchedAt: new Date().toISOString(), state: 'fresh' })
const down = <T,>(data: T | undefined): View<T> => ({ data, fetchedAt: data ? savedAt : null, state: 'engine_unavailable' })
const refused = <T,>(code: string): View<T> => ({ data: undefined, fetchedAt: null, state: 'rejected', code })

const STRENGTH = F.strength['Overall Strength Score']!
const WEIGHT = F.metabolism['Weight|all|0']!

describe('the Insights page', () => {
  it('shows each screen\'s headline as the engine sends it, and opens the engine views', () => {
    const html = text(draw(<InsightsHub strength={fresh(STRENGTH)} metab={fresh(WEIGHT)} flex={fresh(F.flexibility_empty)} go={none} />))
    expect(html).toContain(`${S.ins.strength} ${S.ins.pct(STRENGTH.overall!)} ${S.ins.ofBest}`)
    expect(html).toContain(`${S.ins.metabolism} ${WEIGHT.latest!.weight_kg.toFixed(1)} kg`)
    expect(html).toContain(`${S.ins.flexibility} ${S.ins.none} ${S.ins.notMeasured}`)
    expect(html).toContain(S.ins.cardioSoon)
    for (const label of [S.ins.engine, S.ins.warnings, S.ins.trends, S.ins.sleepArch]) expect(html).toContain(label)
  })

  it('names the pattern an assessment found, or that it found none', () => {
    const populated = F.flexibility_populated
    const found = text(draw(<InsightsHub strength={fresh(STRENGTH)} metab={fresh(WEIGHT)} flex={fresh(populated)} go={none} />))
    expect(found).toContain(`${S.ins.flexibility} ${populated.report!.pattern} ${populated.report!.pattern_label}`)
    const nothing = { ...populated, report: { ...populated.report!, pattern: null, pattern_label: '' } }
    expect(text(draw(<InsightsHub strength={fresh(STRENGTH)} metab={fresh(WEIGHT)} flex={fresh(nothing)} go={none} />)))
      .toContain(`${S.ins.flexibility} ${S.ins.none} ${S.flex.noPattern}`)
  })

  it('says the strength reference is missing, and keeps the saved answers when the engine is down', () => {
    const missing = text(draw(<InsightsHub strength={refused(REFERENCE_MISSING)} metab={fresh(WEIGHT)} flex={fresh(F.flexibility_empty)} go={none} />))
    expect(missing).toContain(`${S.ins.strength} ${S.ins.none} ${S.ins.notMeasured}`)
    const off = text(draw(<InsightsHub strength={down(STRENGTH)} metab={down(WEIGHT)} flex={down(F.flexibility_empty)} go={none} />))
    expect(off).toContain(S.fresh.saved)
    expect(off).toContain(S.fresh.why.engine_unavailable)
    expect(off).toContain(S.ins.pct(STRENGTH.overall!))
  })
})

describe('Strength (redone 2026-10-20)', () => {
  it('draws the whole page from one answer: headline, trend, areas, volume and imbalances', () => {
    const raw = draw(<StrengthBody view={fresh(STRENGTH)} reduced />)
    const html = text(raw)
    expect(html).toContain(`${S.ins.overall} ${S.ins.pct(STRENGTH.overall!)}`)
    expect(raw).toContain(`aria-label="${S.ins.trendChart}"`)
    expect(raw).toContain(`aria-label="${S.ins.volumeChart}"`)
    for (const a of STRENGTH.areas!) expect(html).toContain(S.ins.region[a.region]!)
    expect(html).toContain(`${S.ins.imbalances} ${STRENGTH.imbalance_count}`)
  })

  it('draws the muscle balance (WP-44): one bar a pair, the stronger side lit, the sentence', () => {
    const b = STRENGTH.balance!
    expect(b.pairs.map((p) => p.key)).toEqual(['chest_back', 'front_rear_shoulder', 'quads_hamstrings', 'arms', 'legs'])
    const raw = draw(<StrengthBody view={fresh(STRENGTH)} reduced />)
    const html = text(raw)
    expect(html).toContain(S.ins.balance)
    for (const p of b.pairs) expect(html).toContain(p.words)
    expect(html).toContain(b.method)
    const drawn = b.pairs.filter((p) => p.left_share != null)
    expect(drawn.length).toBeGreaterThan(0)
    for (const p of drawn) expect(raw).toContain(`aria-label="${S.ins.balanceBar(p.left, p.right, p.left_share!)}"`)
    const lit = b.pairs.filter((p) => p.stronger != null).length
    expect(raw.split('balance__side--strong').length - 1).toBe(lit)
    const none = text(draw(<StrengthBody view={fresh({ ...STRENGTH, balance: { ...b, pairs: [] } })} reduced />))
    expect(none).toContain(S.ins.balanceNone)
  })

  it('lists each lift against its own 2025 best (WP-38), or says none matches yet', () => {
    const lifts = STRENGTH.lifts!
    expect(lifts.length).toBeGreaterThan(0)
    const html = text(draw(<StrengthBody view={fresh(STRENGTH)} reduced />))
    for (const l of lifts) {
      expect(html).toContain(`${l.name} ${S.ins.pct(l.pct_of_2025)}`)
      expect(html).toContain(S.ins.liftMatch[l.match]!)
    }
    expect(html).toContain(S.ins.liftsHow)
    expect(text(draw(<StrengthBody view={fresh({ ...STRENGTH, lifts: [] })} reduced />))).toContain(S.ins.liftsNone)
  })

  it('has no button that asks the engine for another series', () => {
    const raw = draw(<StrengthBody view={fresh(STRENGTH)} reduced />)
    expect(raw).not.toContain('role="radio"')
    for (const m of STRENGTH.metrics) expect(text(raw)).not.toContain(m.label)
  })

  it('words each body area by its state, never a placeholder number', () => {
    const areas: Schemas['AreaRow'][] = [
      { region: 'upper_body', state: 'measured', pct_of_2025: 84.8, progress: null, lifts: 22, hold_date: null },
      { region: 'core', state: 'hold_time', pct_of_2025: 81.7, progress: null, lifts: 0, hold_date: '2026-10-19' },
      { region: 'lower_body', state: 'too_few', pct_of_2025: null, progress: 0.79, lifts: 33, hold_date: null },
    ]
    const html = text(draw(<StrengthBody view={fresh({ ...STRENGTH, areas })} reduced />))
    expect(html).toContain(`${S.ins.region.upper_body} ${S.ins.pct(84.8)} ${S.ins.areaMeasured(22)}`)
    expect(html).toContain(`${S.ins.region.lower_body} ${S.ins.notYet} ${S.ins.areaTooFew}`)
    expect(html).toContain(`${S.ins.region.core} ${S.ins.pct(81.7)}`)
    expect(html).not.toContain('50.0')
  })

  it('sets the last full week against the one before, and this week apart', () => {
    const volume: Schemas['VolumeOut'] = {
      weeks: [
        { label: '5 Oct', upper_body: 3135, core: 0, lower_body: 3447.5, total: 6582.5, current: false },
        { label: '12 Oct', upper_body: 3172.5, core: 0, lower_body: 3150, total: 6322.5, current: false },
        { label: '19 Oct', upper_body: 2870, core: 0, lower_body: 3545, total: 6415, current: true },
      ],
      hi: 8000,
      last_full: { label: '12 Oct', kg: 6322.5, previous_label: '5 Oct', previous_kg: 6582.5, delta: -260, pct: -3.95, tone: 'down' },
      this_week: { label: '19 Oct', kg: 6415, days: 2 },
      unloaded: [{ week: 'this_week', area: 'core', text: '1 min 24 s held, 72 reps' }],
    }
    const html = text(draw(<StrengthBody view={fresh({ ...STRENGTH, volume })} reduced />))
    expect(html).toContain(`${S.ins.lastFullWeek('12 Oct')} ${S.ins.kg(6322.5)} ${S.ins.vsWeekBefore(-3.95, -260)}`)
    expect(html).toContain(`${S.ins.thisWeekSoFar('19 Oct')} ${S.ins.kg(6415)} ${S.ins.trainingDays(2)}`)
    expect(html).toContain(`${S.ins.notInKg} ${S.ins.weekWord.this_week} ${S.ins.region.core} 1 min 24 s held, 72 reps`)
  })

  it('labels at most four weeks under a chart, the newest always among them', () => {
    const six = ['14 Sep', '21 Sep', '28 Sep', '5 Oct', '12 Oct', '19 Oct']
    expect(thinLabels(six)).toEqual(['', '21 Sep', '', '5 Oct', '', '19 Oct'])
    expect(thinLabels(six.slice(0, 4))).toEqual(six.slice(0, 4))
    expect(thinLabels(six).filter(Boolean).length).toBeLessThanOrEqual(4)
  })

  it('says why there are no figures before the reference is stored, and nothing saved when the engine is down', () => {
    expect(text(draw(<StrengthBody view={refused(REFERENCE_MISSING)} reduced />))).toContain(S.ins.referenceMissing)
    const off = text(draw(<StrengthBody view={down<Schemas['StrengthOut']>(undefined)} reduced />))
    expect(off).toContain(S.fresh.nothingSaved)
    expect(off).not.toContain(S.ins.overall)
    expect(text(draw(<StrengthBody view={saved(STRENGTH)} reduced />))).toContain(S.ins.pct(STRENGTH.overall!))
  })
})

describe('the SECA scan (WP-37)', () => {
  const seca: Schemas['SecaOut'] = {
    date: '2026-03-03', device: 'SECA', count: 2, days_old: 4, height_cm: 183, torso_kg: 14,
    figures: [
      { key: 'weight_kg', label: 'Weight', unit: 'kg', dp: 1, value: 80, change: 1 },
      { key: 'visceral_fat', label: 'Visceral fat', unit: '', dp: 1, value: null, change: null },
    ],
    sides: [{ label: 'Arms', left_kg: 2, right_kg: 1.8, right_vs_left_pct: -10 }],
  }

  it('shows its own section: each figure, a blank one as not measured, and each side', () => {
    const html = text(draw(<MetabolismBody view={fresh({ ...WEIGHT, seca })} kept={{ ...WEIGHT, seca }}
      onMetric={none} onKind={none} onStep={none} onStored={none} />))
    expect(html).toContain(S.ins.seca)
    expect(html).toContain('Weight 80.0 kg')
    expect(html).toContain(S.ins.secaChange(1, 1, 'kg'))
    expect(html).toContain(`Visceral fat ${S.ins.notMeasured}`)
    expect(html).toContain(S.ins.secaSides(2, 1.8, -10))
    expect(html).toContain(S.ins.secaLane)
    expect(html).toContain(S.ins.secaAdd)
  })

  it('says when there is no scan yet', () => {
    const html = text(draw(<MetabolismBody view={fresh(WEIGHT)} kept={{ ...WEIGHT, seca: null }}
      onMetric={none} onKind={none} onStep={none} />))
    expect(html).toContain(S.ins.secaNone)
  })

  it('the Insights tile shows the newest weight and names the SECA', () => {
    const headline = { date: '2026-10-22', weight_kg: 84.0, source: 'seca' }
    const html = text(draw(<InsightsHub strength={fresh(STRENGTH)} metab={fresh({ ...WEIGHT, headline })}
      flex={fresh(F.flexibility_empty)} go={none} />))
    expect(html).toContain('84.0')
    expect(html).toContain(S.ins.fromSeca)
  })
})

describe('Metabolism', () => {
  it('draws the composition, the split, the series, the gym scan and the analysis cards', () => {
    const html = text(draw(<MetabolismBody view={fresh(WEIGHT)} kept={WEIGHT} onMetric={none} onKind={none} onStep={none} />))
    expect(html).toContain(`${WEIGHT.latest!.fat_mass_kg!.toFixed(1)} ${S.ins.fat}`)
    expect(html).toContain(S.ins.splitFat(WEIGHT.split!.fat, WEIGHT.split!.fat_pct))
    expect(html).toContain(WEIGHT.series.window.label)
    expect(html).toContain(S.ins.cellularNote(WEIGHT.cellular!.device))
    expect(html).toContain(S.ins.daysOld(WEIGHT.cellular!.days_old))
    expect(html).toContain(S.ins.source.derived!)
    expect(html).toContain(S.ins.source.absent!)
    for (const g of WEIGHT.analysis as { group: string }[]) expect(html).toContain(g.group)
  })

  it('steps only where the engine allows, and says so when a period has no reading', () => {
    const week = F.metabolism['Weight|week|-1']!
    const html = draw(<MetabolismBody view={fresh(week)} kept={week} onMetric={none} onKind={none} onStep={none} />)
    expect(html).toMatch(new RegExp(`aria-label="${S.ins.nextPeriod}"(?![^>]*disabled)`))
    const emptySeries = { ...week, series: { ...week.series, points: [], runs: [], first: null, last: null, change: null, axis: null } }
    const empty = text(draw(<MetabolismBody view={fresh(emptySeries)} kept={emptySeries} onMetric={none} onKind={none} onStep={none} />))
    expect(empty).toContain(S.ins.noReadingIn(week.series.window.label))
  })

  it('keeps the saved answer when the engine is down, and names a failed read', () => {
    const off = text(draw(<MetabolismBody view={down(WEIGHT)} kept={WEIGHT} onMetric={none} onKind={none} onStep={none} />))
    expect(off).toContain(S.fresh.why.engine_unavailable)
    expect(off).toContain(S.ins.composition)
    const failed = { ...WEIGHT, load_error: 'made-up failure' }
    expect(text(draw(<MetabolismBody view={fresh(failed)} kept={failed} onMetric={none} onKind={none} onStep={none} />)))
      .toContain(S.ins.readFailed('made-up failure'))
  })
})

describe('Flexibility', () => {
  const flex = (data: Schemas['FlexibilityOut'], view = fresh(data)) =>
    text(draw(<FlexibilityBody view={view} reduced onAnswer={none} onResume={none} onAssess={none} />))

  it('opens empty with one button, what it produces, the slots and the tests held back', () => {
    const html = flex(F.flexibility_empty)
    const guide = F.flexibility_empty.guide as unknown as Guide
    expect(html).toContain(S.flex.notMeasured)
    expect(html).toContain(S.flex.start)
    expect(html).toContain(S.flex.producesTitle)
    expect(html).toContain(guide.cluster_label)
    // The front split holds no test back, so no list; Cluster A holds one and lists it.
    expect(guide.held_back).toHaveLength(0)
    expect(html).not.toContain(S.flex.heldTitle(0))
    const other = F.flexibility_empty_a.guide as unknown as Guide
    expect(other.held_back.length).toBeGreaterThan(0)
    expect(flex(F.flexibility_empty_a)).toContain(S.flex.heldTitle(other.held_back.length))
  })

  it('offers the assessment in progress back', () => {
    const c = F.flexibility_capturing
    expect(flex({ ...c, capture: F.capture.states[1]! })).toContain(S.flex.resume)
  })

  it('leads with the pattern, then the ladder, the stack, the trail, the readings and the retest', () => {
    const r = F.flexibility_populated.report!
    const html = flex(F.flexibility_populated)
    expect(html).toContain(r.pattern_label)
    expect(html).toContain(S.flex.patternIs(r.pattern!))
    expect(html).toContain(S.flex.slotsRun(r.slots.length, r.slots_total))
    expect(html).toContain(S.flex.stopping)
    expect(html).toContain(S.flex.ladderTitle)
    expect(html).toContain(S.flex.rung.unmeasured)
    expect(html).toContain(S.flex.trailTitle(r.slots.length))
    expect(html).toContain(S.flex.readingsTitle)
    expect(html).toContain(S.flex.reassess)
    if (!r.trusted) expect(html).toContain('hypothesis, not a verdict')
    const stack = r.stack as { pattern: string; limiter: string; items: { exercise: string }[] }
    expect(html).toContain(S.flex.stackTitle(stack.pattern, stack.limiter))
    for (const item of stack.items) expect(html).toContain(item.exercise)
  })

  it('with no pattern says a missing reading is not a pass and asks for the readings it waits on', () => {
    const base = F.flexibility_populated
    const noPattern = {
      ...base,
      report: { ...base.report!, pattern: null, pattern_label: '', stack: null,
        missing: [{ test_key: 'made_up', side: 'left', setup: false, label: 'Made-up reading', hint: 'in cm' }] },
    }
    const html = flex(noPattern)
    expect(html).toContain(S.flex.noPattern)
    expect(html).toContain(S.flex.notAPass)
    expect(html).toContain(S.flex.missingWhy(1))
    expect(html).toContain(S.flex.addRerun)
  })

  it('names a record it could not read, and keeps the saved one when the engine is down', () => {
    const unreadable = { ...F.flexibility_empty, state: 'unreadable', load_error: 'made-up failure' }
    expect(flex(unreadable)).toContain(S.flex.unreadable('made-up failure'))
    expect(flex(F.flexibility_populated, down(F.flexibility_populated))).toContain(S.fresh.saved)
  })

  // 2026-12-02: the owner chooses the goal to see and test, from the engine's own list.
  const choose = (data: Schemas['FlexibilityOut'], view = fresh(data)) =>
    draw(<FlexibilityBody view={view} reduced onAnswer={none} onResume={none} onAssess={none} onPick={none} />)

  it('lists the goals the engine sends and marks the one shown', () => {
    const goals = F.flexibility_empty.goals
    expect(goals.length).toBeGreaterThan(1)
    const first = choose(F.flexibility_empty)
    for (const g of goals) expect(text(first)).toContain(g.label)
    expect(first).toContain(`aria-checked="true" class="segmented__item segmented__item--on">${goals[0]!.label.replaceAll("&", "&amp;")}<`)
    const second = choose(F.flexibility_empty_a)
    expect(F.flexibility_empty_a.goal).toBe(goals[1]!.key)
    expect(second).toContain(`aria-checked="true" class="segmented__item segmented__item--on">${goals[1]!.label.replaceAll("&", "&amp;")}<`)
    expect(text(second)).toContain((F.flexibility_empty_a.guide as unknown as Guide).cluster_label)
  })

  it('draws no choice where the page offers none, or the engine lists one goal', () => {
    expect(flex(F.flexibility_empty)).not.toContain(S.flex.goalChoice)
    const one = { ...F.flexibility_empty, goals: F.flexibility_empty.goals.slice(0, 1) }
    expect(choose(one)).not.toContain(S.flex.goalChoice)
  })

  it('names the goal of a test in progress', () => {
    const c = { ...F.flexibility_capturing, capture: F.capture.states[1]! }
    const label = c.goals.find((g) => g.key === c.capture.cluster)!.label
    expect(text(choose(c))).toContain(`${label} assessment in progress`)
  })

  it('says the goal the evening trains, and offers the button on any other goal', () => {
    const goals = F.flexibility_empty.goals
    expect(F.flexibility_empty.training_goal).toBe(goals[0]!.key)
    const trained = text(choose(F.flexibility_empty))
    expect(trained).toContain(S.flex.trainsThis)
    expect(trained).not.toContain(S.flex.trainThis)
    const other = text(choose(F.flexibility_empty_a))
    expect(other).toContain(S.flex.trainsOther(goals[0]!.label))
    expect(other).toContain(S.flex.trainThis)
    const picked = text(choose({ ...F.flexibility_empty_a, training_goal: F.flexibility_empty_a.goal }))
    expect(picked).toContain(S.flex.trainsThis)
    expect(picked).not.toContain(S.flex.trainThis)
    expect(flex(F.flexibility_empty_a)).not.toContain(S.flex.trainThis)
  })

  it('keeps the first goal at the plain address and asks for any other by name', () => {
    expect(goalOf(F.flexibility_empty)).toBeNull()
    expect(flexibilityPath(goalOf(F.flexibility_empty))).toBe('/api/insights/flexibility')
    expect(flexibilityPath(goalOf(F.flexibility_empty_a))).toBe(`/api/insights/flexibility?cluster=${F.flexibility_empty_a.goal}`)
  })
})

describe('the capture', () => {
  const guide = F.flexibility_empty.guide as unknown as Guide

  it('asks cold or warm, warns after a leg day, and explains the protocol before the first test', () => {
    const html = text(draw(<ColdGate guide={guide} legs busy={false} onBegin={none} />))
    expect(html).toContain(S.flex.coldChoice)
    expect(html).toContain(S.flex.warmChoice)
    expect(html).toContain(S.flex.legDay)
    expect(html).toContain(S.flex.threeNumbers)
    expect(html).toContain(S.flex.begin)
    expect(text(draw(<ColdGate guide={guide} legs={false} busy={false} onBegin={none} />))).not.toContain(S.flex.legDay)
  })

  it('shows the engine\'s test at the owner\'s place: its LOCK first, its place, its form', () => {
    const c = F.capture.states[0]!
    for (const at of [0, 1]) {
      const test = c.order[at]!
      const html = text(draw(<Step c={c} at={at} busy={false} onSave={none} onMove={none} />))
      expect(html).toContain(test.label)
      expect(html).toContain(S.flex.stepOf(at + 1, c.order.length, test.slot, test.slot_label))
      expect(html).toContain(S.flex.lock)
      expect(html).toContain(at === c.order.length - 1 ? S.flex.saveFinish : S.flex.saveNext)
    }
    expect(draw(<Step c={c} at={0} busy={false} onSave={none} onMove={none} />))
      .toMatch(new RegExp(`disabled=""[^>]*>${S.flex.back}<`))
  })

  it('offers a reading already taken back in its field', () => {
    const c = F.capture.states[1]!
    const reading = c.readings[0]!
    const at = c.order.findIndex((t) => t.key === reading.test_key)
    expect(draw(<Step c={c} at={at} busy={false} onSave={none} onMove={none} />)).toContain(`value="${reading.value}"`)
  })

  it('stops at the engine\'s early answer, with its reason, and offers to keep going', () => {
    const c = F.capture.states[F.capture.states.length - 1]!
    expect(c.early_pattern).toBeTruthy()
    const html = text(draw(<EarlyAnswer c={c} busy={false} onSave={none} onKeepGoing={none} />))
    expect(html).toContain(S.flex.yourAnswer)
    expect(html).toContain(S.flex.patternLine(c.early_pattern!, c.early_pattern_label))
    expect(html).toContain(c.early_reason!)
    expect(html).toContain(S.flex.keepGoing)
  })
})

describe('Engine data', () => {
  it('draws the directive in Home\'s words, the stage, the light and the workload', () => {
    const e = F.engine
    const html = text(draw(<EngineBody view={fresh(e)} reduced onRefresh={none} />))
    const d = e.directive as { words: string; engine_label: string }
    expect(html).toContain(d.words)
    expect(html).toContain(S.eng.engineLabel(d.engine_label).replace(/\s+/g, ' '))
    expect(html).toContain((e.stage as { stage_label: string }).stage_label)
    expect(html).toContain('Overall: GREEN')
    for (const c of (e.traffic_light as { cards: { label: string }[] }).cards) expect(html).toContain(c.label)
    expect(html).toContain(S.eng.auChart)
    expect(html).toContain(S.eng.volume)
  })

  it('Read again turns and waits while the engine is asked (the owner, 2026-10-21)', () => {
    // The screen's own check is quiet: the button stays as it is.
    const quiet = draw(<EngineBody view={saved(F.engine)} reduced onRefresh={none} />)
    expect(quiet).not.toContain('data-testid="spinner"')
    expect(text(quiet)).toContain(S.eng.refresh)
    const raw = draw(<EngineBody view={{ ...saved(F.engine), pressed: true }} reduced onRefresh={none} />)
    expect(raw).toMatch(/<button[^>]*disabled=""[^>]*aria-busy="true"[^>]*data-testid="engine-refresh"/)
    expect(text(raw)).toContain(S.fresh.reading)
    expect(raw).toContain('data-testid="spinner"')
    const idle = draw(<EngineBody view={fresh(F.engine)} reduced onRefresh={none} />)
    expect(text(idle)).toContain(S.eng.refresh)
    expect(idle).not.toContain('data-testid="spinner"')
  })

  it('names a failed read, and keeps the saved answer when the engine is down', () => {
    const failed = { today: '2026-10-20', load_error: 'made-up failure' } as Schemas['EngineDataOut']
    const html = text(draw(<EngineBody view={fresh(failed)} reduced onRefresh={none} />))
    expect(html).toContain(S.eng.unreadable('made-up failure'))
    expect(html).not.toContain(S.eng.directive)
    expect(text(draw(<EngineBody view={down(F.engine)} reduced onRefresh={none} />))).toContain(S.fresh.saved)
  })
})

describe('Warnings: one address for each month', () => {
  // The owner, 2026-10-21: "when I went from October calendar to September and then back to
  // October it wasn't automatic even though I just loaded that information".
  it('reads today\'s month at the address with no month in it, however it was reached', () => {
    expect(warningsPath(null, '2026-10-21')).toBe('/api/insights/warnings')
    expect(warningsPath({ year: 2026, month: 10 }, '2026-10-21')).toBe('/api/insights/warnings')
    expect(warningsPath({ year: 2026, month: 9 }, '2026-10-21')).toBe('/api/insights/warnings?year=2026&month=9')
    expect(warningsPath({ year: 2025, month: 10 }, '2026-10-21')).toBe('/api/insights/warnings?year=2025&month=10')
  })
})

describe('Warnings (the days the app lowered the load, since 2026-10-21)', () => {
  const W = F.warnings
  const days = W.weeks.flat()
  const today = days.find((d) => d.is_today)!.date
  const at = (level: string) => days.find((d) => d.level === level && d.in_month)!

  it('marks each day by what the app said, with a key that counts the month', () => {
    const raw = draw(<WarningsBody view={fresh(W)} data={W} today={today} picked={null} onPick={none} onMonth={none} />)
    for (const level of ['rest', 'reduced', 'held']) {
      expect(raw).toContain(`data-level="${level}"`)
      expect(text(raw)).toContain(S.warn.count(S.warn.load[level]!, W.counts[level]!))
    }
    expect(text(raw)).toContain(S.warn.intro)
  })

  it('a picked rest or reduced day names the reading; a held day says why it was held', () => {
    const rest = at('rest')
    const html = text(draw(<WarningsBody view={fresh(W)} data={W} today={today} picked={rest.date} onPick={none} onMonth={none} />))
    expect(html).toContain(S.warn.load.rest)
    expect(html).toContain(rest.cause || S.warn.why.rest!)
    const held = at('held')
    const heldHtml = text(draw(<WarningsBody view={fresh(W)} data={W} today={today} picked={held.date} onPick={none} onMonth={none} />))
    expect(heldHtml).toContain(S.warn.load.held)
    expect(heldHtml).toContain(held.cause || S.warn.why.held!)
  })

  it('a picked day the app did not lower the load says so, and a day after today cannot be picked', () => {
    // The made-up month is held on every other day, so one day is made clear here.
    const day = at('held').date
    const C = { ...W, weeks: W.weeks.map((w) => w.map((d) => (d.date === day ? { ...d, level: null, cause: '' } : d))) }
    expect(text(draw(<WarningsBody view={fresh(C)} data={C} today={today} picked={day} onPick={none} onMonth={none} />)))
      .toContain(S.warn.noneOnDay)
    const raw = draw(<WarningsBody view={fresh(W)} data={W} today={today} picked={null} onPick={none} onMonth={none} />)
    const pickable = days.filter((d) => d.date <= today && (d.in_month || d.level)).length
    expect((raw.match(/class="cal__day[^"]*"[^>]*aria-pressed/g) ?? []).length).toBe(pickable)
  })
})

describe('Trends', () => {
  it('draws the regions, the timeline, the levels and the analysis once the gate opens', () => {
    const html = text(draw(<TrendsBody view={fresh(F.trends)} reduced />))
    expect(html).toContain(S.trend.regions)
    expect(html).toContain(S.trend.timeline)
    expect(html).toContain(S.trend.levels)
    expect(html).toContain(S.trend.reading)
    expect(html).not.toContain(S.trend.needMore(14, 0).slice(0, 30))
  })

  it('says how much more data the analysis needs, when there is no check-in, and when no note was parsed', () => {
    const closed = F.trends_closed
    const gate = closed.gate as { needed: number; bio_days: number }
    expect(text(draw(<TrendsBody view={fresh(closed)} reduced />))).toContain(S.trend.needMore(gate.needed, gate.bio_days))
    const empty = { ...closed, regions: [], timeline: [], timeline_axis: null, levels: {} }
    const none = text(draw(<TrendsBody view={fresh(empty)} reduced />))
    expect(none).toContain(S.trend.noCheckins)
    expect(none).toContain(S.trend.noParsed)
    // Every check-in is on the timeline, also when no note was parsed (the owner, 2026-10-20).
    const unread = { ...F.trends, levels: { none: [], monitor: [], flag: [] } }
    const html = text(draw(<TrendsBody view={fresh(unread)} reduced />))
    expect(html).toContain(S.trend.timeline)
    expect(html).toContain(S.trend.noParsed)
    expect(html).not.toContain(S.trend.levels)
  })
})

describe('Sleep architecture', () => {
  it('draws the counts and a night\'s three strips, and says when nothing is fused', () => {
    const a = F.sleep_architecture
    const html = text(draw(<SleepArchBody view={fresh(a)} data={a} onNight={none} />))
    for (const s of (a.night as { strips: { label: string }[] }).strips) expect(html).toContain(s.label)
    expect(html).toContain(S.arch.fused)
    const empty = F.sleep_architecture_empty
    expect(text(draw(<SleepArchBody view={fresh(empty)} data={empty} onNight={none} />))).toContain(S.arch.empty)
    const failed = { load_error: 'made-up failure' } as Schemas['SleepArchitectureOut']
    expect(text(draw(<SleepArchBody view={fresh(failed)} data={failed} onNight={none} />))).toContain(S.arch.unreadable('made-up failure'))
  })
})

describe('Settings > Data', () => {
  it('shows what waits for the parse, and the button only when something waits', () => {
    const q = F.queue
    expect(text(draw(<ParseQueueCard data={q} busy={false} result={null} error={null} onProcess={none} />))).toContain(S.data.queueNone)
    const waiting = { ...q, pending_notes: 2 }
    expect(text(draw(<ParseQueueCard data={waiting} busy={false} result={null} error={null} onProcess={none} />))).toContain(S.data.process)
  })

  it('draws the session checks, a table\'s rows, the shadow report and the syncs, off until the switch', () => {
    expect(text(draw(<ChecksCard data={F.session_checks} />))).toContain(S.data.checksNone)
    expect(text(draw(<ChecksCard data={{ warnings: ['Made-up warning'] }} />))).toContain('Made-up warning')
    const table = F.tables.metrics_history!
    expect(text(draw(<TableRows table="metrics_history" data={table} />))).toContain(S.data.rows(table.rows.length))
    const shadow = F.sleep_architecture.shadow as unknown as Shadow
    expect(text(draw(<ShadowCard shadow={shadow} />))).toContain(S.data.shadowNights(shadow.nights_compared))
    const syncs = draw(<SyncsCard settings={F.settings} />)
    expect(text(syncs)).toContain(S.data.syncsWait)
    expect(syncs.match(/disabled=""/g)?.length).toBe(F.settings.manual_syncs.length)
    for (const kind of F.settings.manual_syncs) expect(text(syncs)).toContain(S.data.syncButtons[kind]!)
  })

  it('turns the sync buttons on once the engine runs the syncs, and says how each one went', () => {
    const on = draw(<SyncsCard settings={{ ...F.settings, writer: 'engine' }} results={{ sleep_fusion: S.data.syncDone }} />)
    expect(text(on)).toContain(S.data.autoEngine)
    expect(text(on)).not.toContain(S.data.syncsWait)
    expect(on.match(/disabled=""/g)).toBeNull()
    expect(text(on)).toContain(S.data.syncDone)
    const running = draw(<SyncsCard settings={{ ...F.settings, writer: 'engine' }} results={{ oura_weekly: S.data.syncRunning }} />)
    expect(running.match(/disabled=""/g)?.length).toBe(F.settings.manual_syncs.length)
  })
})
