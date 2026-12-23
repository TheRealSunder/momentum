function showForm(title,content,submit,extra=''){
 modal.innerHTML=`<form><div class="bar"><h2>${title}</h2>${btn('cancel',icon('close'),'quiet','Close')}</div>
 ${content}<footer>${extra}${btn('cancel','Cancel')}<button class="primary" type="submit">${submit}</button></footer></form>`
 modal.showModal()
 modal.scrollTop=0
}
const check=(name,value,text,required=false)=>`<label class="inline"><input type="checkbox" name="${name}" value="${escapeHTML(value)}" ${required?'required':''}>${escapeHTML(text)}</label>`
function highlightFields(day){
 const entry=state.entries[day]
 return `<div class="score-field">
   <div class="bar"><strong>Rate your day</strong><output aria-live="polite"></output></div>
   <div class="inline"><div class="meter" role="group" aria-label="Day rating out of five">
   ${Array.from({length:6},(_,i)=>`<button type="button" data-score="${i}" aria-label="${i} out of 5" title="${i} out of 5">${i?icon('Hobbies'):'0'}</button>`).join('')}
   </div><button type="button" class="link" id="unrate">Clear</button></div>
 </div>
 <label><span>Highlight of the day</span><textarea name="note" rows="3" placeholder="What stood out today?">${escapeHTML(entry?.note)}</textarea></label>`
}
function bindMeter(day){
 let score=state.entries[day]?.rating??null
 const buttons=[...modal.querySelectorAll('[data-score]')]
 const meter=$('.meter')
 function paint(value){
   meter.dataset.rating=value??''
   buttons.forEach((button,i)=>{
     button.classList.toggle('filled',i===0?value===0:i<=value)
     button.setAttribute('aria-pressed',String(i===score))
   })
   $('dialog output').textContent=value===null?'Unrated':value+' / 5'
   $('#unrate').disabled=score===null
 }
 function choose(value){score=value;paint(score)}
 buttons.forEach((button,i)=>{
   button.onpointerenter=()=>paint(i)
   button.onclick=()=>choose(i)
   button.onkeydown=e=>{
     if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
     e.preventDefault()
     const next={ArrowLeft:Math.max(0,i-1),ArrowRight:Math.min(5,i+1),Home:0,End:5}[e.key]
     buttons[next].focus()
     choose(next)
   }
 })
 meter.onpointerleave=()=>paint(score)
 $('#unrate').onclick=()=>choose(null)
 paint(score)
 return ()=>score
}
function highlightForm(){
 const {day}=state
 showForm('Daily highlight','<p>'+fmt(day)+'</p>'+highlightFields(day),'Save highlight')
 const rating=bindMeter(day)
 $('form').onsubmit=e=>{
   e.preventDefault()
   const note=e.target.elements.note.value
   if(!note.trim()&&rating()===null&&state.entries[day]&&!confirm('Clear this highlight and rating?'))return
   run(()=>save({action:'highlight',note,rating:rating()}))
 }
}
const listTitles={morning:'Morning check-in',evening:'Evening review',hobbies:'Hobbies'}
function listForm(key){
 const items=state.lists[key].map(h=>({...h}))
 showForm(listTitles[key],`<p>Changes apply to future check-ins and reviews.</p>
   <div id="list-items"></div>
   <button type="button" class="add" id="add-item">${icon('plus')}Add item</button>`,'Save list')
 const rows=$('#list-items'),add=$('#add-item')
 function draw(focusIndex){
   rows.replaceChildren()
   items.forEach((item,i)=>{
     const row=document.createElement('div')
     row.className='row'
     row.innerHTML=`<input class="grow" required aria-label="Item ${i+1}" placeholder="Item name">
       <button type="button" class="quiet" title="Move item ${i+1} up" ${i?'':'disabled'}>↑</button>
       <button type="button" class="quiet" title="Move item ${i+1} down" ${i===items.length-1?'disabled':''}>↓</button>
       <button type="button" class="quiet" title="Remove item ${i+1}" aria-label="Remove item ${i+1}">${icon('close')}</button>`
     const [input,up,down,remove]=row.children
     input.value=item.label
     input.oninput=()=>item.label=input.value
     function move(to){
       items.splice(i,1)
       items.splice(to,0,item)
       draw(to)
     }
     up.onclick=()=>move(i-1)
     down.onclick=()=>move(i+1)
     remove.onclick=()=>{
       items.splice(i,1)
       draw(Math.min(i,items.length-1))
     }
     rows.append(row)
   })
   if(focusIndex!==undefined)(rows.children[focusIndex]?.firstChild||add).focus()
 }
 add.onclick=()=>{items.push({label:''});draw(items.length-1)}
 draw()
 $('form').onsubmit=e=>{
   e.preventDefault()
   run(()=>save({action:'save-list',list:key,items}))
 }
}
function routineForm(morning){
 const {lists,day,tasks}=state
 const date='<p>'+fmt(day)+'</p>'
 if(morning){
  showForm('Morning check-in',date+lists.morning.map(h=>check('checks',h.id,h.label,true)).join('')+
   '<label><span>Weight (kg)</span><input required name="weight" inputmode="decimal" placeholder="Enter weight"></label>','Save check-in')
  $('form').onsubmit=e=>{
    e.preventDefault()
    const values=new FormData(e.target)
    run(()=>save({action:'morning',checks:values.getAll('checks'),weight:values.get('weight')}))
  }
  return
 }
 const due=tasks.filter(t=>t.due)
 const status=(h,practice)=>`<div class="row"><label for="s-${h.id}" class="grow">${escapeHTML(h.label)}</label>
 ${practice?`<input name="m-${h.id}" type="number" min="0" step="any" aria-label="${escapeHTML(h.label)} minutes" placeholder="min" hidden>`:''}
 <select id="s-${h.id}" name="s-${h.id}"><option value="">—</option><option value="yes">Yes</option><option value="no">No</option></select></div>`
 showForm('Evening review',date+highlightFields(day)+
 (due.length?section('Tasks')+due.map(t=>check('checks',t.id,t.name)).join(''):'')+
 (lists.evening.length?section('Evening habits'):'')+lists.evening.map(h=>status(h,false)).join('')+
 (lists.hobbies.length?section('Hobbies'):'')+lists.hobbies.map(h=>status(h,true)).join(''),'Save review')
 const rating=bindMeter(day)
 const form=$('form')
 for(const h of lists.hobbies){
   const select=form.elements['s-'+h.id],minutes=form.elements['m-'+h.id]
   select.onchange=()=>{minutes.hidden=minutes.disabled=select.value!=='yes'}
 }
 form.onsubmit=e=>{
   e.preventDefault()
   const values=new FormData(form)
   const answer=h=>({'yes':true,'no':false,'':null})[values.get('s-'+h.id)]
   run(()=>save({action:'review',note:values.get('note'),rating:rating(),
    hygiene:Object.fromEntries(lists.evening.map(h=>[h.id,answer(h)])),
    practice:Object.fromEntries(lists.hobbies.map(h=>[h.id,{practiced:answer(h),minutes:values.get('m-'+h.id)||''}])),
    checks:Object.fromEntries(due.filter(t=>values.getAll('checks').includes(t.id)).map(t=>[t.id,t.due]))}))
 }
}
function taskForm(id){
 const t=state.tasks.find(t=>t.id===id)
 const options=Object.entries(schedules).filter(([key])=>!t||(key==='once')===(t.schedule==='once'))
 const days=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
 showForm(t?'Edit task':'New task',`
 <label><span>Task name</span><input name="name" required autofocus value="${escapeHTML(t?.name)}" placeholder="What needs doing?"></label>
 <label><span>Schedule</span><select name="schedule">${options.map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')}</select></label>
 <label><span>Start date</span><input type="date" required name="start" value="${t?.active_from||state.today}"></label>
 <label><span>Last completion or starting point</span><input type="date" name="anchor" value="${t?.anchor||state.today}"></label>
 <label><span></span><input type="number" min="1" name="value" value="${t?.value||1}"></label>
 <label><span>Weekday</span><select name="weekday">${days.map((d,i)=>'<option value="'+i+'">'+d+'</option>').join('')}</select></label>
 <label class="inline"><input type="checkbox" name="enabled" ${t?.enabled===false?'':'checked'}>Enabled</label>`,
 t?'Save changes':'Add task',t?btn('delete:'+t.id,'Delete','danger'):'')
 const f=$('form').elements
 f.schedule.value=t?.schedule||'once'
 f.weekday.value=t?.weekday??(dateOf(state.today).getDay()+6)%7
 function update(){
   const s=f.schedule.value
   const label={weekly_goal:'Completions per week',month_day:'Day (1–31)',month_weekday:'Week (1–5)'}[s]||(s.startsWith('after_')?'Interval':'')
   f.value.parentElement.hidden=!label
   f.value.required=!!label
   f.value.previousElementSibling.textContent=label
   f.weekday.parentElement.hidden=!['weekly','month_weekday'].includes(s)
   f.anchor.parentElement.hidden=!s.startsWith('after_')
   f.anchor.required=s.startsWith('after_')
 }
 update()
 f.schedule.onchange=update
 $('form').onsubmit=e=>{
   e.preventDefault()
   const input=Object.fromEntries(new FormData(e.target))
   if(f.value.parentElement.hidden)input.value=1
   if(f.anchor.parentElement.hidden)input.anchor=input.start
   run(()=>save({...input,action:'save',id,enabled:f.enabled.checked}))
 }
}
async function request(data){
 const result=await desktop.request(data)
 if(result?.error)throw Error(result.error)
 return result
}
async function save(data){
 state=await request({...data,day:state.day})
 if(modal.open){
   body.append(errorBox)
   modal.close()
 }
 render()
 if(state.warning)notice(state.warning)
}
function notice(text){
 ;(modal.open?modal:body).append(errorBox)
 errorBox.textContent=text
 errorBox.hidden=false
}
async function run(fn){
 if(busy)return
 busy=true
 errorBox.hidden=true
 try{await fn()}catch(e){notice(e.message)}finally{busy=false}
}
async function navigate(next,day){
 if(['Today','Tasks','Highlights'].includes(next))state=await request({action:'load',day})
 if(['Weight','Hobbies'].includes(next))historyData=await request({action:'history'})
 if(page==='Appearance'&&next!==page){snippetSheet.replaceSync(theme.snippet||'');updateOverlay()}
 page=next
 render()
 $('main').scrollTop=0
}
async function dispatch(code){
 const [action,arg]=code.split(':')
 switch(action){
  case 'lists':
    modal.innerHTML='<div class="bar"><h2>Edit lists</h2>'+btn('cancel',icon('close'),'quiet','Close')+'</div>'+
      Object.entries(listTitles).map(([key,title])=>btn('list:'+key,'<strong class="grow">'+title+'</strong>'+icon('right'),'row')).join('')
    modal.showModal()
    return
  case 'list':return listForm(arg)
  case 'page':return navigate(arg)
  case 'highlight':return highlightForm()
  case 'expand':monthOpen=!monthOpen;render();return
  case 'pick':
    state=await request({action:'load',day:arg})
    render()
    return
  case 'day':return navigate('Today',arg)
  case 'cancel':return modal.close()
  case 'new':case 'edit':return taskForm(arg)
  case 'delete':
    if(confirm('Delete this task from your list?'))await save({action,id:arg})
    return
  case 'done':return save({action,id:arg})
  case 'sun':case 'moon':return routineForm(action==='sun')
  case 'open':{
    const result=await request({action:arg})
    if(result)sources[page]=result
    break
  }
  case 'light':case 'dark':applyTheme({...theme,light:action==='light'});break
  case 'theme-directory':await request({action});return
  case 'reload-themes':
    try{await reloadThemes()}finally{render()}
    return
  case 'theme-folder':case 'theme':{
    const result=await request({action})
    if(!result)return
    setLibrary(result)
    await selectTheme(result.id)
    break
  }
  case 'preview-css':case 'apply-css':
    applySnippet(action==='preview-css')
    $('#css-status').textContent=action==='preview-css'?'Preview only':'Saved'
    return
  case 'revert-css':
    draft=theme.snippet||''
    applyTheme(theme)
    break
  case 'reset-theme':resetTheme();break
 }
 render()
}
document.addEventListener('click',e=>{
 if(e.target===errorBox)errorBox.hidden=true
 const button=e.target.closest('[data-do]')
 if(button)run(()=>dispatch(button.dataset.do))
})
modal.addEventListener('close',()=>{
 if(!modal.open){
   if(modal.contains(errorBox)){body.append(errorBox);errorBox.hidden=true}
   modal.replaceChildren()
 }
})
document.addEventListener('keydown',e=>{
 if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='r'){e.preventDefault();resetTheme();render();return}
 if(e.target.matches('input,textarea,select,[contenteditable]'))return
 if(!modal.open&&!e.ctrlKey&&!e.altKey&&e.key.toLowerCase()==='n'&&['Today','Tasks'].includes(page)&&state?.day===state?.today)
   run(()=>taskForm())
})
window.addEventListener('focus',()=>{
 if(state&&!modal.open&&['Today','Tasks'].includes(page)&&state.day===state.today)
   run(async()=>{state=await request({action:'load'});render()})
})
nav()
let standalone=false
async function openMode({mode,message},initial=false){
 if(mode==='dashboard')return
 if(mode==='reminder'){
   if(initial){alert(message);desktop.finish()}
   else alert(message)
   return
 }
 if(busy||modal.open){
   notice('Finish the current form first. You can reopen the requested action from the tray.')
   return
 }
 await run(async()=>{
   if(mode==='appearance')return navigate('Appearance')
   if(!initial||state.day!==state.today)await navigate('Today')
   if(mode==='add-task')return taskForm()
   const morning=mode==='morning'
   if(morning?state.weight:state.reviewed){
     notice(morning?'Morning check-in already saved.':'Evening review already saved.')
     return
   }
   standalone=initial
   routineForm(morning)
 })
}
modal.addEventListener('close',()=>{
 if(standalone){
   standalone=false
   if(state.warning)alert(state.warning)
   desktop.finish()
 }
})
desktop.minimize(()=>{
 if(busy||modal.open)desktop.restore()
 else desktop.finish()
})
const ready=(async()=>{
 const themeError=await initTheme()
 await run(()=>navigate('Today'))
 if(themeError)notice(themeError)
 const modes=await desktop.connect(mode=>openMode(mode))
 if(state)for(const [index,mode] of modes.entries())await openMode(mode,index===0)
})()
