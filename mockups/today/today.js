// Standalone Today studies, based on app/src/screens/Today.tsx and VoiceResults.tsx.
// Synthetic examples only. No engine calls, safety rules, storage or session changes.
(() => {
  const root = document.getElementById('health-today')
  const pages = [...root.querySelectorAll('.he-phone')]
  const today = 6
  const days = [
    // Weekday, readiness, trend, sleep, time asleep, carried strain, own strain, plan.
    ['Wednesday', 75, 76, 80, '7 h 15 min',  7.8, 12.3, 'Strength B · 52 min logged'],
    ['Thursday',  81, 77, 86, '7 h 55 min', 10.1,  1.8, 'Rest day'],
    ['Friday',    66, 75, 68, '6 h 04 min',  8.6,  5.6, 'Mobility · 24 min logged'],
    ['Saturday',  73, 76, 79, '7 h 08 min',  6.2, 13.2, 'Strength C · 56 min logged'],
    ['Sunday',    86, 79, 91, '8 h 12 min', 11.6,  2.6, 'Rest day'],
    ['Monday',    77, 78, 82, '7 h 20 min',  7.4, 10.2, 'Strength B · 57 min logged'],
    ['Tuesday',   82, 78, 89, '7 h 38 min',  9.4,  2.4, 'Strength A']
  ]
  // Written out as fixture copy so the gallery never classifies a reading.
  const words = [
    ['Good','Ready to train','Good','Adequate rest','Light','Little load carried','Hard'],
    ['Good','Ready to train','Optimal','Well rested','Moderate','Some load carried','Rest'],
    ['Pay attention','Take it measured','Pay attention','Sleep deficit','Moderate','Some load carried','Light'],
    ['Good','Ready to train','Good','Adequate rest','Light','Little load carried','Hard'],
    ['Optimal','Bring it on','Optimal','Well rested','Moderate','Some load carried','Rest'],
    ['Good','Ready to train','Good','Adequate rest','Light','Little load carried','Moderate'],
    ['Good','Ready to train','Optimal','Well rested','Moderate','Some load carried','Light']
  ]
  // The seven exercises and the English figures are from the app's mock fixtures.
  const exercises = [
    ['Standing psoas march', '2 × 20 each side'],
    ['Walking lunge', '3 × 10 each side · 12.5 kg'],
    ['Machine chest press', '3 × 10 · 42.5 kg'],
    ['Machine shoulder press', '3 × 8 · 32.5 kg'],
    ['Reverse cable crossover', '3 × 15 · 5 kg'],
    ['Side plank', '3 × 30 s each side'],
    ['Hip airplane', '3 × 10 each side']
  ]
  const figures = [
    ['Loudness','+10.5','dB','Higher than usual'],
    ['Upper tones','+6.3','dB','Higher than usual'],
    ['Pitch','+2.4','semitones','Usual for you']
  ]
  const paths = {
    back: 'M15 5l-7 7 7 7', next: 'M9 5l7 7-7 7', close: 'M6 6l12 12M6 18L18 6',
    arrow: 'M4 12h16m-7-7 7 7-7 7', tick:'M5 12l5 5L20 6',
    today: 'M20.5 12a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0M15.2 12a3.2 3.2 0 1 1-6.4 0 3.2 3.2 0 0 1 6.4 0',
    checkin:'M9 4H7Q5 4 5 6V19Q5 21 7 21H17Q19 21 19 19V6Q19 4 17 4H15M9 3H15V6H9ZM8.8 13l2.2 2.2 4.3-4.6',
    training:'M3 10v4m2.5-6.5h3v9h-3Zm3 4.5h7m0-4.5h3v9h-3ZM21 10v4',
    insights:'M3 19V12M9 19V5M15 19v-9M21 19V3',
    settings:'M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7',
    readiness:'M2 12h5l3-8 4 16 3-8h5',
    sleep:'M20.8 14.5A9.2 9.2 0 0 1 9.5 3.2a9.1 9.1 0 1 0 11.3 11.3ZM17.5 2v5M15 4.5h5',
    strain:'M14 2 4 14h7l-1 8 10-12h-7z',
    voice:'M2 10v4M6 6v12M10 3v18M14 8v8M18 5v14M22 10v4',
    clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2'
  }
  // DETERMINISTIC: an unfamiliar icon leaves the adjacent text label intact.
  function icon(key) {
    return `<svg aria-hidden="true" class="he-icon he-${key}-icon ${key==='next'||key==='back'?'he-'+key:''}" viewBox="0 0 24 24"><path d="${paths[key] || ''}"/></svg>`
  }
  // DETERMINISTIC: no reading leaves only the track.
  function gauge(portion, type, content) {
    const sweep = type === 'vista' ? 234 : type === 'ticks' ? 300 : 360
    const start = sweep === 360 ? -90 : -90 - sweep / 2
    const scale = sweep / 360 * 100
    const fill = (portion || 0) * scale
    const arc = `<circle cx="50" cy="50" r="44" pathLength="100" transform="rotate(${start} 50 50)"`
    const radians = (start + fill * 3.6) * Math.PI / 180
    const ticks = type === 'ticks' ? Array.from({length:61}, (_,i) =>
      `<path transform="rotate(${-150 + i * 5} 50 50)" d="M50 2v${i%5 ? 7 : 10}"
        stroke="${i/60 <= portion ? 'currentColor' : 'var(--track)'}" stroke-width="2"/>`).join('') : ''
    return `<span class="he-dial he-${type}"><svg viewBox="0 0 100 100" aria-hidden="true">
      ${ticks || `${arc} stroke="var(--track)" stroke-dasharray="${scale} 100"/>
      ${arc} stroke="currentColor" stroke-dasharray="${fill} 100"/>`}
      ${type === 'vista' ? `<circle fill="currentColor" stroke="none" r="2.6" cx="${50+44*Math.cos(radians)}" cy="${50+44*Math.sin(radians)}"/>` : ''}
      </svg><span>${content}</span></span>`
  }
  // DETERMINISTIC: draw only the seven sample days. The text always includes the selected value.
  function graph(index, column, large = false) {
    const values = days.map(d => d[column])
    const low = Math.min(...values)
    const range = Math.max(...values) - low || 1
    const pts = values.map((v,i) => [25+i*50, 70-(v-low)/range*52])
    const route = pts.map(([x,y],i) => i ? `C${x-28} ${pts[i-1][1]} ${x-22} ${y} ${x} ${y}` : `M${x} ${y}`).join(' ')
    const id = large ? 'he-week-fill' : 'he-spark-'+column
    return `<svg aria-hidden="true" class="he-plot" viewBox="0 0 350 90" preserveAspectRatio="none">
      <defs><linearGradient id="${id}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".34"/>
      <stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
      <path d="${route} V90H25Z" fill="url(#${id})"/>
      <path d="${route}" fill="none" stroke="currentColor" stroke-width="${large ? 2 : 1.6}" vector-effect="non-scaling-stroke"/>
      ${pts.map(([x,y],i) => `${large ? `<path d="M${x} ${y}V90" stroke="currentColor" opacity="${i===index ? .7 : .22}" stroke-dasharray="2 3"/>` : ''}
        ${i===index ? `<circle cx="${x}" cy="${y}" r="${large?11:17}" fill="currentColor" opacity=".22"/>` : ''}
        <circle cx="${x}" cy="${y}" r="${large ? (i===index?5:3.4) : (i===index?9:0)}" fill="${i===index?'currentColor':'var(--panel)'}" stroke="currentColor" stroke-width="1.5"/>`).join('')}
    </svg>`
  }
  // DETERMINISTIC: non-data linework in the session and journal headers is optional.
  function lines(style) {
    const rings = style === 'session'
    return `<svg class="he-lines" viewBox="0 0 360 128" preserveAspectRatio="none" aria-hidden="true">
      ${Array.from({length:32},(_,i) => `<path d="${rings
        ? `M${346-4*i} -12 C${372-5*i} 32 ${290-5*i} 40 ${355-4*i} 66 S${350-3*i} 112 ${392-5*i} 150`
        : `M-5 ${24+i*2} C80 ${128-i*3} 98 ${145-i*3} 188 ${67+i*.8} S300 ${16+i*3} 370 ${47+i*2}`}"/>`).join('')}
    </svg>`
  }
  // DETERMINISTIC: omit the return action on the latest day.
  function heading(i) {
    return `<header class="he-head">
      <div><h1>${i===today?'Today':days[i][0]}</h1><span class="he-updated">Updated 2 min ago</span></div>
      <div class="he-date">
        <button data-day="${i-1}" aria-label="Previous day" ${i===0?'disabled':''}>${icon('back')}</button>
        <span>${i===today?'Tue, ':''}${9+i} Dec</span>
        <button data-day="${i+1}" aria-label="Next day" ${i===today?'disabled':''}>${icon('next')}</button>
      </div>
      ${i===today?'':'<button class="he-return" data-day="6">Back to today</button>'}
    </header>`
  }
  // DETERMINISTIC: the selected date and weekday remain visible without graphics.
  function week(style, i) {
    return `<nav class="he-week" aria-label="The last seven days">${days.map(([day,score],j) => {
      const n = j+9
      const ring = style === 'orbit' || style === 'journal'
      return `<button data-day="${j}" aria-label="${day} ${n} December, readiness ${score}" ${i===j?'aria-current="date"':''}>
        <span>${day[0]}</span>${ring ? gauge(score/100,'tiny',n) : `<strong>${n}</strong>`}
        ${ring || style==='rhythm' ? '' : `<span class="he-scoreline" style="--score:${score}%"></span>`}
      </button>`
    }).join('')}</nav>`
  }
  // DETERMINISTIC: group the sample answers with their display copy. Never derive a verdict.
  function readings(i) {
    const [,r,t,s,time,c,own] = days[i]
    const [rb,rh,sb,sh,cb,ch,ob] = words[i]
    return [
      {key:'readiness',name:'Readiness',v:r,band:rb,header:i===today && shared.reduced?'Reduced load today':rh,detail:`Daily ${r} · Trend ${t}`,fraction:r/100,col:1},
      {key:'sleep',name:'Sleep',v:s,band:sb,header:sh,detail:time+' asleep',fraction:s/100,col:3},
      {key:'strain',name:'Strain',v:c.toFixed(1),band:cb,header:ch,detail:`${i===today?'Today':'That day'} ${own.toFixed(1)} · ${ob}`,fraction:c/21,col:5}
    ]
  }
  // DETERMINISTIC: every layout falls back to the same score, word and two context lines.
  function metric(m, style, i) {
    const hero = m.key === 'readiness'
    const title = `<span class="he-label">${icon(m.key)}${m.name}</span>`
    const score = `<span class="he-num">${m.v}</span>`
    const band = `<span class="he-band">${m.band}</span>`
    const note = `<span class="he-note">${m.header}</span><span class="he-detail">${m.detail}</span>`
    let body
    if (style === 'horizon' && hero) {
      body = gauge(m.fraction,'vista',title + score + band) + note
    } else if (style === 'orbit' && hero) {
      body = title + gauge(m.fraction,'ticks',score + band) + note
    } else if (style === 'session') {
      body = title + gauge(m.fraction,'circle',score) + band
    } else if (style === 'rhythm' || style === 'journal') {
      body = `<span class="he-copy">${title}${note}</span>
        ${!hero && style === 'rhythm' ? graph(i,m.col) : ''}
        <span class="he-figure">${score}${band}</span>`
    } else {
      body = title + `<span class="he-reading">${score}${band}</span>` +
        (style === 'orbit' ? `<span class="he-bar" style="--score:${m.fraction*100}%"></span>` : '') + note
    }
    return `<button data-open="${m.key}" class="he-metric he-m-${m.key}">${body}${icon('next')}</button>`
  }
  // DETERMINISTIC: replace only the score arrangement. Keep each day's details with its figures.
  function summary(style, i) {
    const data = readings(i)
    const [ready,sleep,strain] = data.map(m => metric(m,style,i))
    const verdict = shared.reduced && i === today
      ? '<aside class="he-verdict"><b>Reduced load</b><span>Heart rate variability was below your usual range.</span><span>Today’s weights and reps stay at or under your last session.</span></aside>' : ''
    if (style==='rhythm') return `<div class="he-trend">${ready}
      <div class="he-chart">${graph(i,1,true)}${week(style,i)}</div></div>${verdict}
      <div class="he-pair">${sleep}${strain}</div>`
    const strip = week(style,i)
    if (style==='orbit') return strip + `<div class="he-grid">${ready}${sleep}${strain}</div>` + verdict
    if (style==='session') return strip + `<div class="he-ringrow">${ready}${sleep}${strain}</div>
      <div class="he-facts">${data.map(m=>`<div><span>${m.header}</span><span>${m.detail}</span></div>`).join('')}</div>` + verdict
    const lead = style==='journal' ? `<div class="he-lead">${lines(style)}${ready}</div>` : ready
    return strip + lead + verdict + `<div class="he-pair">${sleep}${strain}</div>`
  }
  // DETERMINISTIC: show a check only on its sample date.
  function voice(i, expanded = false) {
    if (i !== today) return ''
    const content = `<span class="he-section-title">${icon('voice')}Voice
        <span class="he-meta">English check · 15 Dec</span>${expanded?'':icon('next')}</span>
      <span class="he-caption">Carried voice compared with everyday voice</span>
      <span class="he-figures">${figures.map(([name,value,unit,range]) =>
        `<span><span>${name}</span><b>${value} <small>${unit}</small></b><small>${range}</small></span>`).join('')}</span>
      <span class="he-baseline">${icon('tick')}English range set · 6 check days</span>`
    return expanded ? `<div class="he-voice">${content}</div>` : `<button data-open="voice" class="he-voice">${content}</button>`
  }
  // DETERMINISTIC: historical plans are read-only and never show today's session.
  function plan(i, style, expanded = false) {
    if (i !== today) return `<article class="he-plan"><span class="he-kicker">The plan</span><h2>${days[i][7]}</h2></article>`
    const first = style === 'session'
    const start = expanded ? '' : `<button class="he-start" data-open="training">Start session ${icon('arrow')}</button>`
    return `<article class="he-plan">
      <div class="he-planhead">
        ${first?lines(style):''}
        <span class="he-kicker">The plan</span>
        <h2>${days[i][7]}</h2>
        <span class="he-meta">${icon('clock')}7 exercises · about 61 min</span>
      </div>
      ${first?start:''}
      <ol>${exercises.map(([name,dose]) => `<li><span>${name}</span><small>${dose}</small></li>`).join('')}</ol>
      ${first?'':start}
    </article>`
  }
  // DETERMINISTIC: the Today tab always returns to the current sample day.
  function dock() {
    return `<nav class="he-dock" aria-label="Health">${['Today','Check-in','Training','Insights','Settings'].map((name,k) => {
      const key = name.toLowerCase().replace('-','')
      return `<button data-open="${key}" ${k===0?'aria-current="page"':''}>${icon(key)}${name}</button>`
    }).join('')}</nav>`
  }
  // DETERMINISTIC: detail sheets are read-only examples except for the preview appearance.
  function detail(key, i) {
    const m = readings(i).find(item => item.key === key)
    if (m) return `<h2>${m.name}</h2><p>${days[i][0]} ${i+9} December</p>
      <div class="he-big">${m.v} <span class="he-band">${m.band}</span></div>
      <p>${m.header} · ${m.detail}</p>
      <div class="he-history">${days.map(([day],j) => {
        const d = readings(j).find(item => item.key === key)
        return `<button data-day="${j}" ${i===j?'aria-current="date"':''}><span>${day[0]}</span>
          <span class="he-stem" style="--score:${d.fraction*100}%"></span><b>${d.v}</b></button>`
      }).join('')}</div>`
    if (key === 'voice') return voice(i,true)
    if (key === 'training') return `<p>Session preview · Sample data</p>${plan(today,'',true)}`
    if (key === 'checkin') return '<h2>Morning check-in</h2><p>Tuesday 15 December · Sample entry</p><p>Pain 0 / 10 · Tightness 2 / 10</p>'
    if (key === 'insights') return `<h2>Insights</h2><p>${days[i][0]} ${9+i} December</p>
      ${readings(i).map(d => `<button class="he-option" data-open="${d.key}">${d.name} · ${d.v} ${icon('next')}</button>`).join('')}`
    if (key === 'settings') return `<h2>Appearance</h2>${['System','Light','Dark'].map((option,k) =>
      `<button class="he-option" data-mode="${['light dark','light','dark'][k]}">${option}${icon('next')}</button>`).join('')}`
    return ''
  }

  const shared = {appearance:'auto', size:100, reduced:false}
  let activeDay = today
  // DETERMINISTIC: an unsupported theme follows the surrounding page.
  function appearance() {
    root.style.colorScheme = ['dark','light'].includes(shared.appearance) ? shared.appearance : ''
    for (const phone of pages) phone.style.removeProperty('color-scheme')
    root.style.setProperty('--he-scale', shared.size/100)
    if (shared.reduced !== root.classList.contains('he-reduced')) {
      root.classList.toggle('he-reduced', shared.reduced)
      showDay(activeDay)
    }
  }
  // DETERMINISTIC: a date outside this week never replaces the visible one.
  function showDay(i, remember = false) {
    if (!Number.isInteger(i) || !days[i]) return
    activeDay = i
    for (const phone of pages) {
      const style = phone.parentElement.dataset.variant.toLowerCase()
      const schedule = plan(i,style)
      const check = voice(i)
      const scroll = phone.querySelector('.he-scroll')
      scroll.innerHTML = heading(i) + summary(style,i) +
        (style === 'session' ? schedule + check : check + schedule)
      scroll.scrollTop = 0
      phone.querySelector('.he-cover').hidden = true
    }
    if (remember) window.openai?.setWidgetState?.({privateContent:{previewDay:i}}).catch(() => {})
  }
  // DETERMINISTIC: all interaction stays in the mockup. A dismissed sheet returns focus to its opener.
  function setup(phone) {
    phone.innerHTML = `<div class="he-scroll"></div>${dock()}
      <div class="he-cover" hidden><div class="he-sheet" role="dialog" aria-label="Sample details">
        <button class="he-close" aria-label="Close">${icon('close')}</button><div class="he-content"></div>
      </div></div>`
    const cover = phone.querySelector('.he-cover')
    const scroll = phone.querySelector('.he-scroll')
    const close = phone.querySelector('.he-close')
    let trigger
    // DETERMINISTIC: no focus change if the original control is gone.
    function dismiss() {
      if (cover.hidden) return
      cover.hidden = true
      trigger?.focus({preventScroll:true})
    }
    phone.addEventListener('keydown', e => {
      if (e.key === 'Escape') dismiss()
    })
    phone.addEventListener('focusout', e => {
      if (!cover.hidden && e.relatedTarget && !cover.contains(e.relatedTarget)) cover.hidden = true
    })
    phone.addEventListener('click', e => {
      const btn = e.target.closest('button')
      if (e.target === cover || btn === close) return dismiss()
      if (!btn) return
      const {day,open,mode} = btn.dataset
      if (mode) {
        phone.style.colorScheme = mode
        return dismiss()
      }
      if (day !== undefined || open === 'today') {
        const index = day === undefined ? today : Number(day)
        const wasWeek = !!btn.closest('.he-week')
        const hadFocus = btn.matches(':focus-visible')
        showDay(index, true)
        if (hadFocus) {
          const control = wasWeek ? '.he-week [aria-current]' : '.he-date button[aria-label="'+btn.getAttribute('aria-label')+'"]:enabled'
          const next = phone.querySelector(control) || phone.querySelector('.he-week [aria-current]')
          next.focus({preventScroll:true})
        }
      } else if (open) {
        if (cover.hidden) trigger = btn
        cover.querySelector('.he-content').innerHTML = detail(open, activeDay)
        cover.hidden = false
        cover.querySelector('.he-sheet').scrollTop = 0
        close.focus({preventScroll:true})
      }
    })
    let start
    scroll.addEventListener('touchstart', e => { start = e.touches[0] }, {passive:true})
    scroll.addEventListener('touchend', e => {
      if (!start) return
      const dx = e.changedTouches[0].clientX - start.clientX
      const dy = e.changedTouches[0].clientY - start.clientY
      if (Math.abs(dx) > 58 && Math.abs(dx) > Math.abs(dy)*2) showDay(activeDay - Math.sign(dx), true)
      start = null
    }, {passive:true})
  }
  pages.forEach(setup)
  const saved = window.openai?.widgetState?.privateContent?.previewDay
  showDay(Number.isInteger(saved) && days[saved] ? saved : today)
  window.addEventListener('openai:set_globals', event => {
    const i = event.detail?.globals?.widgetState?.privateContent?.previewDay
    if (i !== activeDay) showDay(i)
  })
  root.addEventListener('load-example', event => {
    shared.reduced = event.detail
    appearance()
  })
  appearance()
  if (globalThis.Tweak) {
    const tweak = new Tweak({container:root, onChange:appearance})
    tweak.addSelect(shared, 'appearance', {label:'Appearance', options:['auto','dark','light']})
    tweak.addSlider(shared, 'size', {label:'Text size', min:95, max:115, step:5, unit:'%'})
    tweak.addToggle(shared, 'reduced', {label:'Reduced load example'})
  }
})()
