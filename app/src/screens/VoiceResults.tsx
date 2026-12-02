// The voice results (2026-12-01): the voice card on Today and the Voice page behind it
// (/voice). The owner, of the voice app's metrics: "where is all the other metrics from the
// orginal Git repo ?". Only the recording had moved into Health; every take was stored with
// its measures and no screen showed them. Asked whether Today should get a card that leads
// with how the voice carries, opening a page with every measure per language, with the
// numbers shown plainly until his own range is set: "Yes, build it".
//
// - Every number, its unit, the owner's own range and the word for a figure's place in it
//   are the engine's (GET /api/voice/results, services/voice_results.py). The phone draws
//   what it is sent and names the figures.
// - The card shows the newest check day with the voice carrying, in its language: how much
//   louder, how much more upper tone and how much higher the carried reading is than the
//   everyday one, and the language's day count for the owner's own range.
// - The page shows one language at a time (the card's first), each figure over the check
//   days with the range shaded once it is set; how the voice carries is open, the other
//   groups fold.
import { useState } from 'react'
import type { components } from '../generated/api'
import { useApp } from '../lib/appState'
import { useCached } from '../lib/cache'
import { dayPath } from '../lib/day'
import { S } from '../strings'
import { DatedLine } from '../ui/InsightsCharts'
import { Freshness } from '../ui/Freshness'
import { IconBack } from '../ui/icons'
import { shortDate } from '../ui/parts'

type Schemas = components['schemas']
export type VoiceResults = Schemas['VoiceResultsOut']
type Series = Schemas['VoiceSeries']
type Language = Schemas['VoiceLanguageResults']
type Figure = Schemas['VoiceFigure']

export const VOICE_RESULTS = '/api/voice/results'
/** The page's groups, in its order: how the voice carries first. */
export const GROUPS: readonly Series['group'][] = [
  'carry', 'everyday', 'carried', 'vowel', 'hoarseness', 'pronunciation', 'melody',
]

/** The voice results for the day Today shows. */
export function useVoiceResults() {
  const { store, ctx, pick } = useApp()
  return useCached<VoiceResults>(store, dayPath(VOICE_RESULTS, pick), null, ctx, { today: !pick })
}

const nameOf = (key: string) => S.voiceResults.figures[key] ?? key

/** The language the page opens on: the one asked for, else the card's, else the first. */
export function shownLanguage(data: VoiceResults, chosen: string | null): Language | null {
  return data.languages.find((l) => l.code === chosen)
    ?? data.languages.find((l) => l.language === data.card?.language)
    ?? data.languages[0]
    ?? null
}

/** A figure's number and its unit: the unit in the small size, so that "+2.4 semitones"
 *  stays on one line in a third of the card. */
export function numberAndUnit(display: string): [string, string] {
  const space = display.indexOf(' ')
  return space < 0 ? [display, ''] : [display.slice(0, space), display.slice(space + 1)]
}

function FigureCell({ figure }: { figure: Figure }) {
  const [number, unit] = numberAndUnit(figure.display)
  return (
    <span className="figure" data-testid={`voice-card-${figure.key}`}>
      <span className="caption">{nameOf(figure.key)}</span>
      <span className="num figure__value">
        {number}
        {unit && <span className="figure__unit">{` ${unit}`}</span>}
      </span>
      {figure.against_range && <span className="caption">{S.voiceResults.against[figure.against_range]}</span>}
    </span>
  )
}

/** Today's voice card: the newest check day with the voice carrying, or none yet. */
export function VoiceCard({ data }: { data: VoiceResults }) {
  const { go } = useApp()
  const card = data.card
  return (
    <button className="card group voicecard" data-testid="voice-card" onClick={() => go('/voice')}
      aria-label={S.voiceResults.open}>
      <span className="eyebrow">{S.voiceResults.title}</span>
      {card ? (
        <>
          <span className="caption">{S.voiceResults.checkOf(card.language, shortDate(card.date))}</span>
          <span className="caption">{S.voiceResults.carryIntro}</span>
          <span className="figures figures--three">
            {card.figures.map((f) => <FigureCell key={f.key} figure={f} />)}
          </span>
          <span className="caption">{S.voice.range(card.baseline.days, card.baseline.needed, card.baseline.language)}</span>
        </>
      ) : (
        <>
          <span className="word">{S.voiceResults.none}</span>
          <span className="caption">{S.voiceResults.noneLine}</span>
        </>
      )}
    </button>
  )
}

function SeriesRow({ series }: { series: Series }) {
  const name = nameOf(series.key)
  return (
    <div className="group" data-testid={`voice-series-${series.key}`}>
      <div className="contrib__top">
        <span>{name}</span>
        <span className="contrib__value">{series.latest.display}</span>
      </div>
      {series.latest.against_range && <span className="caption">{S.voiceResults.against[series.latest.against_range]}</span>}
      <DatedLine runs={[series.points]} points={series.points} start={series.start} end={series.end}
        axis={series.axis} dp={series.dp} label={name} emptyWord={S.voiceResults.noChart} band={series.band} />
      {series.since_baseline && <p className="caption">{S.voiceResults.since[series.since_baseline]}</p>}
    </div>
  )
}

function LanguageResults({ language }: { language: Language }) {
  return (
    <>
      <p className="caption" data-testid="voice-results-range">{S.voice.range(language.baseline.days, language.baseline.needed)}</p>
      {GROUPS.map((group) => {
        const series = language.series.filter((s) => s.group === group)
        if (!series.length) return null
        return (
          <details key={group} className="card group" open={group === 'carry'} data-testid={`voice-group-${group}`}>
            <summary className="tapline">{S.voiceResults.groups[group]}</summary>
            {series.map((s) => <SeriesRow key={s.key} series={s} />)}
          </details>
        )
      })}
      {language.throat.length > 0 && (
        <section className="card group" aria-label={S.voiceResults.throat} data-testid="voice-results-throat">
          <h2 className="eyebrow">{S.voiceResults.throat}</h2>
          <ul className="list">
            {language.throat.map((t) => (
              <li key={t.date} className="contrib__top">
                <span>{shortDate(t.date)}</span>
                <span>{S.voice.throatAnswers[t.answer]}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

/** The page's content: drawn without the engine in the tests. */
export function VoiceResultsBody({ data, onRecord }: { data: VoiceResults; onRecord: () => void }) {
  const [chosen, setChosen] = useState<string | null>(null)
  const shown = shownLanguage(data, chosen)
  if (!shown) {
    return (
      <section className="card group" data-testid="voice-results-none">
        <p className="word">{S.voiceResults.none}</p>
        <p className="caption">{S.voiceResults.noneLine}</p>
        <button className="btn btn--primary btn--wide" onClick={onRecord}>{S.voiceResults.record}</button>
      </section>
    )
  }
  return (
    <>
      {data.languages.length > 1 && (
        <div className="segmented" role="group" aria-label={S.voiceResults.languages}>
          {data.languages.map((l) => (
            <button key={l.code} className={`segmented__item${l.code === shown.code ? ' segmented__item--on' : ''}`}
              aria-pressed={l.code === shown.code} data-testid={`voice-language-${l.code}`} onClick={() => setChosen(l.code)}>
              {l.language}
            </button>
          ))}
        </div>
      )}
      <LanguageResults key={shown.code} language={shown} />
    </>
  )
}

/** The Voice page behind Today's voice card. */
export function VoiceResultsScreen() {
  const { go } = useApp()
  const view = useVoiceResults()
  return (
    <div className="screen detail" data-testid="voice-results">
      <div className="sky sky--quiet" aria-hidden="true" />
      <header className="topbar">
        <button className="backlink" aria-label={S.detail.back} onClick={() => go('/')}>
          <IconBack />
          <span>{S.voiceResults.back}</span>
        </button>
        <h1 className="topbar__title">{S.voiceResults.title}</h1>
        <span />
      </header>
      <Freshness view={view} />
      {view.data && <VoiceResultsBody data={view.data} onRecord={() => go('/training/voice/check')} />}
    </div>
  )
}
