// The French grade ladder (2026-12-02): its section on the voice training's page, the test of a
// grade of his own answer (/training/voice/ladder/test), and its two recordings
// (/training/voice/ladder/contrast, /training/voice/ladder/carryover), recorded on the check's
// own page. The owner: "Start on the French grade ladder. Do you think the program will be
// smart enough to ear the difference ?", then "Yes, all three".
//
// - Where he stands is the engine's (GET /api/voice/training carries the ladder;
//   services/voice_ladder.py): locked until the plan is done, then the one-off contrast, then
//   the grades in the voice app's order.
// - Grades 2, 3 and 7 are judged on his French check itself; the page says which language
//   today's check reads, and nothing more is recorded for them.
// - A test's result is shown in words, one line for each thing it looked at, never a figure.
// - The ladder is not training load.
import { useLiveQuery } from 'dexie-react-hooks'
import { useState } from 'react'
import { useApp } from '../lib/appState'
import { useVoiceTraining } from '../lib/useVoiceTraining'
import { THROAT_ANSWERS, type ThroatAnswer } from '../lib/voice'
import {
  TECHNIQUES, VOICE_LADDER_ANSWERS, VOICE_LADDER_TAKES, ladderOf, readLadderPending, recordingAddress, sendLadderAttempt,
  sentToday, testOpen, type LadderLine, type LadderRecording, type PendingAttempt, type Technique, type VoiceLadder,
} from '../lib/voiceLadder'
import { cardOf, waitFor, type VoiceTraining } from '../lib/voiceTraining'
import { S } from '../strings'
import { Freshness } from '../ui/Freshness'
import { Head } from './Extras'
import { VoiceCheckScreen, type RecordingSource } from './Voice'

/** The words for one thing a test looked at. */
export function lineWords(line: LadderLine): string {
  const words = S.voiceLadder.lines[line.key]
  return words ? words[line.passed ? 0 : 1] || words[line.passed ? 1 : 0] : line.key
}

function Lines({ lines }: { lines: readonly LadderLine[] }) {
  return (
    <ul className="ladder__lines" data-testid="voice-ladder-lines">
      {lines.map((line) => (
        <li key={line.key} data-passed={line.passed}>{lineWords(line)}</li>
      ))}
    </ul>
  )
}

function AllGrades({ ladder }: { ladder: VoiceLadder }) {
  return (
    <details className="group" data-testid="voice-ladder-grades">
      <summary className="tapline">{S.voiceLadder.allGrades}</summary>
      <ol className="voice__plan">
        {ladder.grades.map((grade) => (
          <li key={grade.number} data-state={grade.status}>
            <span className="voice__plan-name">
              <span>{`${grade.number}. ${grade.title}`}</span>
              <span className="caption">{S.voiceLadder.tests[grade.test]}</span>
            </span>
            <span className="caption">{S.voiceLadder.status[grade.status]}</span>
          </li>
        ))}
      </ol>
    </details>
  )
}

function Today({ ladder, pending }: { ladder: VoiceLadder; pending: PendingAttempt | null }) {
  const { go } = useApp()
  const current = ladder.current!
  if (ladder.today) {
    return (
      <div className="group" data-testid="voice-ladder-today">
        <p className="voice__title">
          {ladder.today.passed ? S.voiceLadder.todayCounts(ladder.today.grade) : S.voiceLadder.todayDoesNot(ladder.today.grade)}
        </p>
        <Lines lines={ladder.today.lines} />
        <p className="caption">{S.voiceLadder.nextTomorrow}</p>
      </div>
    )
  }
  if (sentToday(ladder, pending)) return <p className="caption" data-testid="voice-ladder-sent">{S.voiceLadder.sentToday}</p>
  if (current.test === 'check') {
    const french = current.check_language_today === 'French'
    return (
      <div className="group" data-testid="voice-ladder-check">
        <p className="caption">{french ? S.voiceLadder.checkToday : S.voiceLadder.checkOtherDay(current.check_language_today ?? '')}</p>
        {french && (
          <button className="btn btn--primary btn--gym" data-testid="voice-ladder-open-check"
            onClick={() => go('/training/voice/check')}>{S.voiceLadder.openCheck}</button>
        )}
      </div>
    )
  }
  return current.test === 'own_test'
    ? <button className="btn btn--primary btn--gym" data-testid="voice-ladder-record-test"
      onClick={() => go('/training/voice/ladder/carryover')}>{S.voiceLadder.recordTest}</button>
    : <button className="btn btn--primary btn--gym" data-testid="voice-ladder-take-test"
      onClick={() => go('/training/voice/ladder/test')}>{S.voiceLadder.takeTest}</button>
}

/** The ladder's section on the voice training's page. */
export function LadderSection({ t }: { t: VoiceTraining }) {
  const { store, go } = useApp()
  const pending = useLiveQuery(() => readLadderPending(store), [store]) ?? null
  const ladder = ladderOf(t)
  if (!ladder) return null
  const body = (() => {
    switch (ladder.stage) {
      case 'locked':
        return <p className="caption" data-testid="voice-ladder-locked">{S.voiceLadder.lockedLine}</p>
      case 'contrast':
        return (
          <div className="group" data-testid="voice-ladder-contrast">
            <p className="voice__title">{S.voiceLadder.contrastTitle}</p>
            <p className="caption">{S.voiceLadder.contrastLine}</p>
            {ladder.contrast.recorded > 0 && (
              <p className="note">{S.voiceLadder.contrastProgress(ladder.contrast.recorded, ladder.contrast.needed)}</p>
            )}
            <button className="btn btn--primary btn--gym" data-testid="voice-ladder-contrast-record"
              onClick={() => go('/training/voice/ladder/contrast')}>{S.voiceLadder.contrastRecord}</button>
          </div>
        )
      case 'complete':
        return (
          <div className="group" data-testid="voice-ladder-complete">
            <p className="voice__title">{S.voiceLadder.completeTitle}</p>
            <p className="caption">{S.voiceLadder.completeLine}</p>
          </div>
        )
      case 'grade': {
        const current = ladder.current!
        const heard = ladder.contrast.grades.find((g) => g.number === current.number)
        return (
          <div className="group" data-testid="voice-ladder-grade" data-grade={current.number}>
            <span className="eyebrow">{S.voiceLadder.gradeOf(current.number, ladder.grades.length)}</span>
            <p className="voice__title">{current.title}</p>
            <p className="caption">{current.skill}</p>
            <p className="note" data-testid="voice-ladder-passing">{S.voiceLadder.passingDays(current.passing_days, ladder.pass_days)}</p>
            {heard && !heard.heard && <p className="caption" data-testid="voice-ladder-not-heard">{S.voiceLadder.notHeard}</p>}
            <Today ladder={ladder} pending={pending} />
            <div className="group">
              {current.card_ids.map((id) => (
                <button key={id} className="tapline" data-testid={`voice-ladder-practise-${id}`}
                  onClick={() => go(`/training/voice/practice/${id}`)}>
                  {S.voiceLadder.practise(cardOf(t, id)?.title ?? id)}
                </button>
              ))}
            </div>
            <p className="caption">{S.voiceLadder.rule(ladder.pass_days)}</p>
          </div>
        )
      }
    }
  })()
  return (
    <section className="card group" data-testid="voice-ladder" data-stage={ladder.stage}>
      <h3 className="eyebrow">{S.voiceLadder.title}</h3>
      {body}
      <AllGrades ladder={ladder} />
    </section>
  )
}

/** The test of a grade of his own answer: read the grade's text, then answer its question and
 *  "Did your throat stay easy?". */
export function VoiceLadderTestScreen() {
  const { store, go } = useApp()
  const { view, shown } = useVoiceTraining()
  const pending = useLiveQuery(() => readLadderPending(store), [store]) ?? null
  const [technique, setTechnique] = useState<Technique | null>(null)
  const [ease, setEase] = useState<ThroatAnswer | null>(null)
  const [saving, setSaving] = useState(false)
  const ladder = ladderOf(shown)
  const current = ladder?.current
  const open = !!ladder && !!current && current.test === 'self' && testOpen(ladder, pending)
  const save = async () => {
    if (!current || !technique || !ease) return
    setSaving(true)
    await sendLadderAttempt(store, current.number, technique, ease)
    go('/training/voice')
  }
  return (
    <div className="screen train" data-testid="voice-ladder-test">
      <div className="sky" aria-hidden="true" />
      <Head title={S.voiceLadder.title} back={S.voiceLadder.back} onBack={() => go('/training/voice')} />
      <Freshness view={view} />
      {!open || !ladder || !current
        ? view.state !== 'loading' && <p className="caption" data-testid="voice-ladder-no-test">{S.voiceLadder.noTest}</p>
        : (
          <>
            <section className="card group">
              <span className="eyebrow">{S.voiceLadder.gradeOf(current.number, ladder.grades.length)}</span>
              <p className="voice__title">{current.title}</p>
              <p className="voice__words">{current.prompt}</p>
              <span className="eyebrow">{S.voiceLadder.readThis}</span>
              <p className="voice__text" lang={current.text_language ?? undefined} data-testid="voice-ladder-text">{current.text}</p>
            </section>
            <section className="card group" data-testid="voice-ladder-technique">
              <h3 className="voice__title">{current.self_check}</h3>
              <div className="group">
                {TECHNIQUES.map((answer) => (
                  <button key={answer} className={`btn btn--gym ${technique === answer ? 'btn--primary' : 'btn--glass'}`}
                    aria-pressed={technique === answer} data-testid={`voice-ladder-technique-${answer}`}
                    onClick={() => setTechnique(answer)}>
                    {S.voiceLadder.techniqueAnswers[answer]}
                  </button>
                ))}
              </div>
            </section>
            <section className="card group" data-testid="voice-ladder-ease">
              <h3 className="voice__title">{S.voice.throatQuestion}</h3>
              <div className="group">
                {THROAT_ANSWERS.map((answer) => (
                  <button key={answer} className={`btn btn--gym ${ease === answer ? 'btn--primary' : 'btn--glass'}`}
                    aria-pressed={ease === answer} data-testid={`voice-ladder-ease-${answer}`}
                    onClick={() => setEase(answer)}>
                    {S.voice.throatAnswers[answer]}
                  </button>
                ))}
              </div>
            </section>
            <button className="btn btn--primary btn--gym" data-testid="voice-ladder-save"
              disabled={!technique || !ease || saving} onClick={() => void save()}>
              {saving ? S.voiceLadder.sending : S.voiceLadder.save}
            </button>
          </>
        )}
    </div>
  )
}

/** Where one of the ladder's recordings is read and sent; recorded on the check's own page. */
export function ladderSource(test: LadderRecording): RecordingSource {
  return {
    read: recordingAddress(test),
    takes: VOICE_LADDER_TAKES,
    answers: test === 'carryover' ? VOICE_LADDER_ANSWERS : null,
    title: test === 'contrast' ? S.voiceLadder.contrastPage : S.voiceLadder.carryoverPage,
    back: S.voiceLadder.back,
    done: { title: S.voiceLadder.recordingsSaved, waitingTitle: S.voiceLadder.recordingsWaiting, line: S.voiceLadder.recordingsLine },
    isCheck: false,
    afterSend: waitFor,
  }
}

export function VoiceLadderRecordingScreen({ test }: { test: LadderRecording }) {
  return <VoiceCheckScreen source={ladderSource(test)} />
}
