// The VHI-10 (2026-12-02): /training/voice/vhi10/<before|after>. Ten questions, each answered
// from "Never" to "Always", once before day 1 and once after day 10 of the voice training,
// so the two totals compare. The questions and the answers are the engine's
// (services/voice/training_content.py, Rosen et al. 2004); the total is the engine's too.
// No answer is chosen for him: Save waits for all ten.
import { useState } from 'react'
import { useApp } from '../lib/appState'
import { sendVhi10, vhiTotal, type VhiWhen } from '../lib/voiceTraining'
import { S } from '../strings'
import { useVoiceTraining } from './VoiceTraining'
import { Head } from './Extras'

export function VoiceVhi10Screen({ when }: { when: VhiWhen }) {
  const { store, go } = useApp()
  const { view, data } = useVoiceTraining()
  const questions = data?.vhi10_questions ?? []
  const choices = data?.vhi10_choices ?? []
  const [answers, setAnswers] = useState<(number | null)[]>([])
  const [saving, setSaving] = useState(false)
  const shown = questions.map((_, i) => answers[i] ?? null)
  const total = questions.length ? vhiTotal(shown) : null

  const save = async () => {
    if (total === null || saving) return
    setSaving(true)
    try {
      await sendVhi10(store, when, shown as number[])
      go('/training/voice')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="screen train" data-testid="voice-vhi10">
      <div className="sky" aria-hidden="true" />
      <Head title={S.voiceTraining.vhiTitle} back={S.voiceTraining.title} onBack={() => go('/training/voice')}
        caption={when === 'before' ? S.voiceTraining.vhiBeforeTitle : S.voiceTraining.vhiAfterTitle} />
      {!data
        ? view.state !== 'loading' && <p className="caption">{S.voiceTraining.needsEngine}</p>
        : (
          <>
            <p className="caption">{S.voiceTraining.vhiIntro}</p>
            <ol className="group voice__questions">
              {questions.map((question, i) => (
                <li key={question} className="card group" data-testid={`vhi-${i}`}>
                  <span>{question}</span>
                  <div className="voice__choices" role="radiogroup" aria-label={question}>
                    {choices.map((choice, value) => (
                      <button key={choice} role="radio" aria-checked={shown[i] === value}
                        className={`btn ${shown[i] === value ? 'btn--primary' : 'btn--glass'}`}
                        data-testid={`vhi-${i}-${value}`}
                        onClick={() => setAnswers(questions.map((_, j) => (j === i ? value : shown[j])))}>
                        {choice}
                      </button>
                    ))}
                  </div>
                </li>
              ))}
            </ol>
            <button className="btn btn--primary btn--gym" data-testid="vhi-save" disabled={total === null || saving}
              onClick={() => void save()}>{S.voiceTraining.vhiSave}</button>
          </>
        )}
    </div>
  )
}
