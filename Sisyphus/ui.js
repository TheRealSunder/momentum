const $ = selector=>document.querySelector(selector)
const article = $('article'), modal = $('dialog'), errorBox = $('#error')
const escapeHTML = v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;').replaceAll('>','&gt;')
const paths = {
 logo:'M2 19 10 6l3 5 2-3 7 11H2Zm5 0 6-8 M14 4a2 2 0 1 0 .01 0',
 Today:'M4 5h16v16H4zM4 10h16M8 3v4m8-4v4M8 15l3 3 5-5',
 Tasks:'M3 6l2 2 4-5m3 3h9M3 16l2 2 4-5m3 3h9',
 Hobbies:'M12 2l3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1z',
 Weight:'M3 5q0-2 2-2h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2zM7 8q5-4 10 0M12 11l2-3',
 Highlights:'M12 2l2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5zM4 2v4M2 4h4',
 Study:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',

 CVEs:'M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM12 8v5m0 3v.2',
 Appearance:'M12 2A10 10 0 1 0 12 22q3 0 2-3t3-4q5 0 5-5T12 2ZM7 9h.1M11 6h.1M16 7h.1M18 11h.1M6 14h.1',
 sun:'M12 7a5 5 0 1 0 .01 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
 moon:'M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z',
 right:'M9 6l6 6-6 6',left:'M15 6l-6 6 6 6',plus:'M5 12h14m-7-7v14',
 close:'M6 6l12 12M6 18 18 6',circle:'M12 3a9 9 0 1 1-.01 0',
 check:'M12 3a9 9 0 1 1-.01 0M8 12l3 3 5-6',
 edit:'M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4'
}
const icon = k=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`
const btn=(action,content,cls='',title='')=>`<button type="button" class="${cls}" data-do="${action}" ${title?'title="'+title+'" aria-label="'+title+'"':''}>${content}</button>`
const section=(text,extra='')=>`<div class="section"><h2>${text}</h2>${extra}</div>`
const bar=(text,extra='')=>`<div class="bar"><h1>${text}</h1>${extra}</div>`
const dateOf=s=>new Date(s+'T12:00:00')
const shift=(day,n)=>{let d=dateOf(day);d.setDate(d.getDate()+n);return d.toLocaleDateString('sv-SE')}
const fmt=(s,options={month:'short',day:'numeric',year:'numeric'})=>dateOf(s).toLocaleDateString('en-US',options)
const schedules={once:'One time',daily:'Daily',weekly:'Weekly',weekly_goal:'Weekly goal',month_day:'Day of month',month_weekday:'Weekday of month',after_days:'Days after completion',after_weeks:'Weeks after completion',after_months:'Months after completion'}
let state, page='Today', historyData, busy=false
const sources={}
$('#brand').innerHTML=icon('logo')+'<b>Sisyphus</b>'
function nav(){
 const item=k=>btn('page:'+k,icon(k)+'<span>'+k+'</span>',page===k?'active':'',k)
 $('nav').innerHTML=item('Today')+item('Tasks')+'<small>Journal</small>'+['Highlights','Hobbies','Weight'].map(item).join('')+'<small>Sources</small>'+['Study','CVEs'].map(item).join('')
 $('#bottom').innerHTML=item('Appearance')
 $('#crumb').innerHTML=icon(page)+page
}

function landscape(){
 let seed=32
 const rand=()=>((seed=seed*16807%2147483647)/2147483647)
 const stars=Array.from({length:45},()=>`<circle cx="${rand()*600}" cy="${rand()*92}" r="${rand()+.3}" fill="currentColor" opacity=".65"/>`).join('')
 function ridge(points,color,opacity){
   let d='M0 130'
   for(let i=1;i<points.length;i++){
     const [x,y]=points[i-1],[end,h]=points[i]
     for(let j=x;j<end;j+=3)d+=' L'+j+' '+(y+(h-y)*(j-x)/(end-x)+rand()*3)
   }
   return `<path d="${d} L603 130Z" fill="${color}" opacity="${opacity}"/>`
 }
 return `<svg viewBox="0 0 600 130" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
 <defs><radialGradient id="sky"><stop stop-color="currentColor" stop-opacity=".48"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></radialGradient></defs>
 <ellipse cx="402" cy="85" rx="270" ry="120" fill="url(#sky)"/>${stars}
 <circle cx="407" cy="62" r="29" fill="#ffe1b2"/>
 ${ridge([[0,87],[120,52],[220,89],[295,55],[330,70],[360,54],[430,84],[510,35],[540,50],[590,23],[603,33]],'currentColor',.66)}
 ${ridge([[0,80],[165,63],[220,80],[281,43],[309,62],[330,59],[393,97],[474,71],[532,46],[560,57],[603,38]],'#454267',.86)}
 ${ridge([[0,118],[173,86],[220,93],[294,76],[327,85],[357,83],[414,104],[484,82],[510,86],[603,53]],'#292c49',1)}
 ${ridge([[0,73],[132,101],[206,81],[300,103],[380,115],[478,97],[512,99],[603,77]],'#191c32',1)}
 </svg>`
}
function routine(key,title,detail,done,disabled){
 const inner=`<span class="symbol ${key}">${icon(key)}</span><span class="grow"><strong>${title}</strong><small>${detail}</small></span>`
 return done||disabled?`<div class="row routine">${inner}${done?'<span class="checked">'+icon('check')+'</span>':'<small>No entry</small>'}</div>`:btn(key,inner+icon('right'),'row routine')
}
function taskRow(t,all=false){
 const done=t.count && !t.due
 const status=all?(!t.enabled?'Paused':schedules[t.schedule]+(t.status?' · '+t.status:'')):t.status
 const tick=t.due && state.day===state.today?btn('done:'+t.id,icon('circle'),'tick','Mark complete'):`<span class="tick ${done?'checked':''}">${icon(done?'check':'circle')}</span>`
 return `<div class="row">${tick}<div class="grow">${escapeHTML(t.name)}${t.count>1?' × '+t.count:''}</div><small>${status}</small>${all?btn('edit:'+t.id,icon('edit'),'quiet','Edit task'):''}</div>`
}
let monthOpen=false
function dayCalendar(month){
 const {day,today,entries}=state
 const first=day.slice(0,8)+'01'
 const next=shift(first,32).slice(0,8)+'01'
 const monday=d=>shift(d,-((dateOf(d).getDay()+6)%7))
 const start=monday(month?first:day)
 const count=month?dateOf(shift(next,-1)).getDate()+(dateOf(first).getDay()+6)%7:7
 const prior=month?shift(first,-1):shift(day,-7)
 const later=month?next:shift(day,7)
 const label=month?fmt(day,{month:'long',year:'numeric'}):'This week'
 const prev=btn('pick:'+prior,icon('left'),'quiet',month?'Previous month':'Previous week')
 const following=btn('pick:'+(later>today?today:later),icon('right'),'quiet',month?'Next month':'Next week')
 const jump=day===today?'':btn('pick:'+today,'Today','link')
 const toggle=page==='Today'?btn('expand',icon('Today')+(month?'Week':'Month'),'link'):''
 const headings=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(s=>'<small>'+s+'</small>').join('')
 const cells=Array.from({length:count},(_,i)=>{
   const d=shift(start,i)
   if(month&&d<first)return '<span></span>'
   const {note='',rating=null}=entries[d]||{}
   const score=rating===null?'Unrated':rating+' out of 5'
   const title=escapeHTML([fmt(d),score,note].filter(Boolean).join(' · '))
   const tag=rating===null?'':`<b>${rating} ★</b>`
   return `<button data-do="pick:${d}" data-rating="${rating??''}" class="cal-day" aria-pressed="${day===d}"
     ${d>today?'disabled':''} title="${title}" aria-label="${title}">
     <span><strong>${dateOf(d).getDate()}</strong>${tag}</span>
     ${note?'<small>'+escapeHTML(note)+'</small>':''}
   </button>`
 }).join('')
 const entry=entries[day]
 const rating=entry?.rating
 const stars=rating==null?'':`<span class="day-stars" data-rating="${rating}">${'★'.repeat(rating)}${'☆'.repeat(5-rating)} <strong>${rating}/5</strong></span>`
 const action=btn('highlight',icon(entry?'edit':'plus')+(entry?'Edit':'Add highlight'),'link')
 const title=month?label:fmt(start,{month:'short',day:'numeric'})+' – '+fmt(shift(start,6),{month:'short',day:'numeric'})
 const legend=month?'<div class="legend"><small>Unrated</small>'+[0,1,2,3,4,5].map(n=>'<span data-rating="'+n+'">'+n+' ★</span>').join('')+'</div>':''
 return `<div class="cal-bar bar"><strong>${title}</strong><div class="inline">${toggle}${jump}${prev}${(month?next>today:shift(start,7)>today)?following.replace('<button ','<button disabled '):following}</div></div>
   <div class="calendar ${month?'month':''}">${headings}${cells}</div>${legend}
   <div class="bar selected-entry"><div class="inline"><strong>${fmt(day,{month:'short',day:'numeric'})}</strong>${stars||'<small>Unrated</small>'}</div>${action}</div>
   ${entry?.note?'<div class="note full-note">'+escapeHTML(entry.note)+'</div>':''}`
}
function today(){
 const {day,today,weight,reviewed,tasks}=state
 const past=day!==today
 const {morning,evening,hobbies}=state.lists
 const morningSummary=[morning.length && morning.length+(morning.length===1?' habit':' habits'),'Weight'].filter(Boolean).join(' \u00b7 ')
 const eveningSummary=[evening.length && 'Habits',hobbies.length && 'Hobbies','Highlight'].filter(Boolean).join(' \u00b7 ')
 const due=tasks.filter(t=>t.due&&!past), done=tasks.filter(t=>t.count&&!due.includes(t))
 return `<div class="hero">${landscape()}<small>${fmt(day,{weekday:'long'})}</small><h1>${fmt(day,{month:'long',day:'numeric'})}</h1></div>
 ${dayCalendar(monthOpen)}
 ${section('Daily routines',btn('lists','Edit lists','link'))}
 ${routine('sun','Morning check-in',weight?weight+' kg':morningSummary,weight,past)}
 ${routine('moon','Evening review',reviewed?'Saved':eveningSummary,reviewed,day<shift(today,-1))}

 ${section(past?'Completed tasks':'Tasks',past?'':btn('page:Tasks','All tasks'+icon('right'),'link'))}
 ${[...due,...done].map(t=>taskRow(t)).join('')}
 ${past?(done.length?'':'<p>No completions recorded.</p>'):btn('new',icon('plus')+'Add a task <kbd>N</kbd>','add')}`
}
function appearance(){
 const choice=(k,title,i,selected)=>btn(k,icon(i)+title,'choice'+(selected?' active':''))
 const items=[{id:'',name:'Sisyphus default'},...library]
 if(theme.legacy)items.push({id:legacyId,name:theme.legacy.name+' (saved colors)'})
 const options=items.map(t=>'<option value="'+escapeHTML(t.id)+'" '+(t.id===theme.id?'selected':'')+'>'+escapeHTML(t.name)+'</option>').join('')
 const scores=[0,1,2,3,4,5].map(n=>'<span data-rating="'+n+'">'+n+' &#9733;</span>').join('')
 return bar('Appearance',btn('reset-theme','Reset appearance','link'))+
  '<div class="theme-controls"><select id="theme-select" aria-label="Current theme">'+options+'</select>'+
  choice('dark','Dark','moon',!theme.light)+choice('light','Light','sun',theme.light)+'</div>'+
  '<div class="theme-actions">'+btn('theme-folder','Import theme','primary')+btn('theme','Import CSS file')+btn('theme-directory','Open themes')+btn('reload-themes','Reload styles')+'</div>'+
  '<p>Choose a trusted Obsidian folder containing theme.css, or import a standalone CSS file. Edit the local copy in Open themes, then reload styles.</p>'+
  (themeIssues.length?'<p>Check manifest.json in '+escapeHTML(themeIssues.join(', '))+'</p>':'')+
  section('Day ratings')+'<div class="legend preview-scale"><small>Unrated</small>'+scores+'</div>'+
  section('CSS snippet','<small id="css-status" role="status">'+(draft!==(theme.snippet||'')?'Unsaved changes':'')+'</small>')+
  '<p>Override the active theme here. Use <code>--rating-0</code> through <code>--rating-5</code> for individual scores.</p>'+
  '<textarea id="snippet" aria-label="Custom CSS" spellcheck="false" rows="7" placeholder="body { --rating-5: var(--interactive-accent); }">'+escapeHTML(draft)+'</textarea>'+
  '<div class="theme-actions">'+btn('apply-css','Apply CSS','primary')+btn('preview-css','Preview')+btn('revert-css','Revert')+
  '<small>Ctrl+S saves &middot; Ctrl+Shift+R resets appearance</small></div>'
}
function summary(){
 const {weights,hobbies}=historyData
 const days=Array.from({length:28},(_,i)=>shift(state.today,i-27))
 if(page==='Weight'){
   const points=days.map(d=>Number(weights[d]))
   const values=points.filter(Number.isFinite)
   if(!values.length)return ''
   const lo=Math.min(...values),hi=Math.max(...values)
   const y=v=>hi===lo?50:88-76*(v-lo)/(hi-lo)
   const chart=points.map((v,i)=>{
     if(!Number.isFinite(v))return ''
     const x=10+i*20
     const line=Number.isFinite(points[i-1])?`<line x1="${x-20}" y1="${y(points[i-1])}" x2="${x}" y2="${y(v)}" stroke="currentColor" stroke-width="2"/>`:''
     return line+`<circle cx="${x}" cy="${y(v)}" r="4" fill="currentColor"><title>${fmt(days[i])} · ${v} kg</title></circle>`
   }).join('')
   const average=values.reduce((a,b)=>a+b/values.length,0)
   return section('Last 28 days','<small>'+average.toFixed(1)+' kg average · '+values.length+' readings</small>')+
    '<svg style="width:100%;height:140px;color:var(--text-accent)" viewBox="0 0 560 100" aria-label="Daily weight with missing days left blank">'+chart+'</svg>'+section('Weigh-ins')
 }
 if(!days.some(d=>hobbies[d]))return ''
 const rows=state.lists.hobbies.map(h=>{
   const reported=days.map(d=>hobbies[d]?.[h.id]).filter(Boolean)
   const practice=reported.filter(v=>v.practiced)
   const minutes=practice.filter(v=>v.minutes!=='').map(v=>Number(v.minutes))
   return '<div class="row"><strong class="grow">'+escapeHTML(h.label)+'</strong><small>'+
    (reported.length?practice.length+' of '+reported.length+' reported days':'No entries')+
    (minutes.length?' · '+Number(minutes.reduce((a,b)=>a+b,0).toFixed(2))+' min recorded':'')+'</small></div>'
 }).join('')
 return section('Last 28 days')+rows+section('Entries')
}
function journal(){
 const {weights,hobbies}=historyData
 const data=page==='Hobbies'?hobbies:weights
 const rows=Object.keys(data).sort().reverse().map(day=>{
   const value=data[day]
   const text=page==='Hobbies'?Object.entries(value).map(([id,v])=>
     (state.lists.hobbies.find(h=>h.id===id)?.label||state.retired[id]||id)+' · '+(v.practiced?(v.minutes?v.minutes+' min':'Practiced'):'Skipped')).join('\n'):value+(page==='Weight'?' kg':'')
   return text?`<div class="row"><div class="grow"><small>${fmt(day)}</small><div class="note">${escapeHTML(text)}</div></div></div>`:''
 }).join('')
 return bar(page,page==='Hobbies'?btn('list:hobbies','Edit hobbies'):'')+summary()+(rows||'<p class="empty">'+(page==='Weight'?'Your morning weigh-ins will appear here.':'Entries appear here after you save an evening review.')+'</p>')
}
function source(){
 const [action,description,label]={Study:['study','View Timado study durations from a local sessions.csv file.','Open CSV'],CVEs:['vault','View logged CVE notes from a local VulnerabilityKB folder.','Choose folder']}[page]
 const result=sources[page]
 return bar(page,btn('open:'+action,label,'primary'))+'<p>'+description+'</p>'+
 (result?result.issues.map(i=>'<p>'+escapeHTML(i)+'</p>').join('')+(result.rows.sort((a,b)=>b[0].localeCompare(a[0])).map(row=>'<div class="row"><small>'+fmt(row[0])+'</small><span class="grow">'+escapeHTML(row[1])+'</span>'+escapeHTML(row[2])+'</div>').join('')||'<p>No records found.</p>'):'')
}
function render(){
 nav()
 if(page==='Today')article.innerHTML=today()
 else if(page==='Tasks'){
   const items=state.tasks.filter(t=>!t.archived)
   const finished=t=>t.schedule==='once'&&t.last
   const group=(title,list)=>list.length?section(title)+list.map(t=>taskRow(t,true)).join(''):''
   article.innerHTML=bar('Tasks',btn('new',icon('plus')+'New task','primary'))+
    group('Due now',items.filter(t=>t.due))+group('Scheduled & paused',items.filter(t=>!t.due&&!finished(t)))+
    group('Completed',items.filter(finished))+(items.length?'':'<p class="empty">Add a one-time task or a repeating routine.</p>')
 }else if(page==='Appearance'){article.innerHTML=appearance();bindAppearance()}
 else if(page==='Highlights')article.innerHTML=bar('Highlights')+dayCalendar(true)
 else if(['Weight','Hobbies'].includes(page))article.innerHTML=journal()
 else article.innerHTML=source()
}