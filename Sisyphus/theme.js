const body=document.body
const themeSheet=new CSSStyleSheet()
const snippetSheet=new CSSStyleSheet()
document.adoptedStyleSheets=[themeSheet,snippetSheet]
let theme=JSON.parse(localStorage.getItem('theme')||'{}')
let library=[], themeIssues=[], draft=theme.snippet||'', loadedCSS=''
const legacyId=':saved-palette'
if(theme.name){
  // Keep palettes imported before local theme folders were supported.
  theme={light:theme.light,id:theme.disabled?'':legacyId,
    legacy:{name:theme.name,day:theme.day,night:theme.night}}
}
function updateOverlay(){
  const header=getComputedStyle(document.querySelector('header'))
  const ctx=document.createElement('canvas').getContext('2d')
  function hex(value){
    ctx.fillStyle=value
    ctx.fillRect(0,0,1,1)
    return '#'+Array.from(ctx.getImageData(0,0,1,1).data.slice(0,3),n=>n.toString(16).padStart(2,'0')).join('')
  }
  desktop.request({action:'overlay',color:hex(header.backgroundColor),text:hex(header.color)})
}
function applyTheme(next,css=loadedCSS){
  localStorage.setItem('theme',JSON.stringify(next))
  theme=next
  loadedCSS=next.id?css:''
  body.className='is-desktop '+(next.light?'theme-light':'theme-dark')
  themeSheet.replaceSync(next.id===legacyId?'':loadedCSS)
  if(next.id===legacyId){
    const palette=next.light?next.legacy.day:next.legacy.night
    themeSheet.insertRule(':where(body) {}')
    const style=themeSheet.cssRules[0].style
    for(const [name,value] of Object.entries(palette))style.setProperty('--'+name,value)
  }
  snippetSheet.replaceSync(next.snippet||'')
  updateOverlay()
}
function resetTheme(){
  draft=''
  applyTheme({legacy:theme.legacy})
}
function setLibrary(result){
  library=result.themes
  themeIssues=result.issues
}
async function selectTheme(id){
  const css=id&&id!==legacyId?(await desktop.request({action:'theme-css',id})).css:''
  applyTheme({...theme,id},css)
}
async function reloadThemes(){
  setLibrary(await desktop.request({action:'themes'}))
  if(theme.id&&theme.id!==legacyId&&!library.some(t=>t.id===theme.id)){
    applyTheme({...theme,id:''})
    throw Error('The selected theme folder is missing or invalid. Using Sisyphus defaults.')
  }
  await selectTheme(theme.id||'')
}
async function initTheme(){
  try{await reloadThemes()}
  catch(error){
    applyTheme({...theme,id:''})
    return error.message
  }
}
function applySnippet(preview){
  const test=new CSSStyleSheet()
  test.replaceSync(draft)
  if(draft.trim()&&!test.cssRules.length)throw Error('Enter a CSS rule such as body { --rating-5: teal; }')
  if(preview){
    snippetSheet.replaceSync(draft)
    updateOverlay()
  }else applyTheme({...theme,snippet:draft})
}
function bindAppearance(){
  const editor=$('#snippet')
  const status=$('#css-status')
  editor.oninput=()=>{
    draft=editor.value
    status.textContent=draft===(theme.snippet||'')?'':'Unsaved changes'
  }
  editor.onkeydown=e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
      e.preventDefault()
      run(()=>dispatch('apply-css'))
    }
  }
  $('#theme-select').onchange=e=>run(async()=>{
    try{await selectTheme(e.target.value)}
    finally{render()}
  })
}
