const {app, BrowserWindow, ipcMain, dialog, session, shell} = require('electron')
const fs = require('node:fs')
const path = require('node:path')
const {execFile} = require('node:child_process')
const smoke = process.argv.includes('--smoke')
if (smoke) {
  app.setPath('userData', fs.mkdtempSync(path.join(app.getPath('temp'),'sisyphus-test-')))
  app.disableHardwareAcceleration()
}
const themeRoot = path.join(smoke?app.getPath('userData'):__dirname,'themes')
function themeText(file,limit){
  const info=fs.lstatSync(file)
  if(!info.isFile()||info.size>limit)throw Error('Choose a local theme with CSS under 5 MB.')
  return fs.readFileSync(file,'utf8').replace(/^\uFEFF/,'')
}
function manifest(dir){
  const file=path.join(dir,'manifest.json')
  if(!fs.existsSync(file))return {name:path.basename(dir)}
  const meta=JSON.parse(themeText(file,128*1024))
  if(typeof meta?.name!=='string'||!meta.name.trim())throw Error('Invalid theme name in manifest.json.')
  return meta
}
function themeList(){
  const themes=[], issues=[]
  for(const entry of fs.readdirSync(themeRoot,{withFileTypes:true})){
    if(!entry.isDirectory()||entry.isSymbolicLink())continue
    const dir=path.join(themeRoot,entry.name)
    try{
      if(!fs.existsSync(path.join(dir,'theme.css')))continue
      themes.push({id:entry.name,name:manifest(dir).name})
    }catch{issues.push(entry.name)}
  }
  return {themes:themes.sort((a,b)=>a.name.localeCompare(b.name)),issues}
}
function readStyle(file){
  const css=themeText(file,5*1024*1024)
  if(!css.trim())throw Error('Theme CSS is empty.')
  return css
}
function copyTheme(file,folder){
  if(file.startsWith('\\\\')||fs.lstatSync(file).isSymbolicLink())throw Error('Choose a local theme.')
  const css=readStyle(folder?path.join(file,'theme.css'):file)
  const meta=folder?manifest(file):{name:path.basename(file).toLowerCase()==='theme.css'?
    path.basename(path.dirname(file)):path.parse(file).name}
  const base=meta.name.replace(/[^a-z0-9_-]+/gi,'-').slice(0,48)||'theme'
  const dir=fs.mkdtempSync(path.join(themeRoot,base+'-'))
  fs.writeFileSync(path.join(dir,'manifest.json'),JSON.stringify(meta,null,2),{flag:'wx'})
  fs.writeFileSync(path.join(dir,'theme.css'),css,{flag:'wx'})
  return {id:path.basename(dir),...themeList()}
}
if (!app.requestSingleInstanceLock()) app.quit()
else app.whenReady().then(start)
const python = process.env.SISYPHUS_PYTHON || 'python'
const modes = ['--morning','--evening','--add-task','--appearance','--dashboard']
function command(args) {
  const arg=args.find(value=>modes.includes(value)||value.startsWith('--reminder=')) || '--dashboard'
  return arg.startsWith('--reminder=') ? {mode:'reminder',message:arg.slice(11)} : {mode:arg.slice(2)}
}
function agent(action) {
  return new Promise((resolve,reject)=>{
    execFile(python,['-B',path.join(__dirname,'desktop.py'),action],{windowsHide:true,cwd:__dirname},
      error=>error?reject(error):resolve())
  })
}
let win, connected=false, trayReady=false
const pending=[command(process.argv.slice(2))]
app.on('second-instance', (_,args) => {
  const next=command(args.slice(2))
  if(connected)win.webContents.send('open-mode',next)
  else pending.push(next)
  if(win){win.show();win.focus()}
})
app.on('window-all-closed', () => app.quit())

async function start() {
  fs.mkdirSync(themeRoot,{recursive:true})
  if(smoke){
    const sample=path.join(app.getPath('userData'),'Example')
    fs.mkdirSync(sample)
    fs.writeFileSync(path.join(sample,'manifest.json'),'{"name":"Example"}')
    fs.writeFileSync(path.join(sample,'theme.css'),':root{--base:#112233} .theme-dark{--background-primary:var(--base);--color-red:#884422} body.theme-light{--background-primary:#fdfdfd;--color-red:#992211}')
    copyTheme(sample,true)
  }
  const {pathToFileURL}=require('node:url')
  const assets=new Set(['index.html','theme.js','ui.js','forms.js','app.css'].map(file=>pathToFileURL(path.join(__dirname,file)).href))
  session.defaultSession.webRequest.onBeforeRequest((details, respond) =>
    respond({cancel: !assets.has(details.url) && !details.url.startsWith('data:')}))
  session.defaultSession.setPermissionRequestHandler((wc, permission, respond) => respond(false))
  win = new BrowserWindow({
    width: 1120, height: 794, minWidth: 690, minHeight: 540, show: !smoke,
    titleBarStyle:'hidden', titleBarOverlay:{color:'#18191f',symbolColor:'#bbbbc5',height:36},
    backgroundColor:'#18191f', autoHideMenuBar:true,
    webPreferences:{preload:path.join(__dirname,'preload.js'), sandbox:true, contextIsolation:true, nodeIntegration:false}
  })
  win.removeMenu()
  if (!smoke) {
    try {
      await agent('--ensure')
      trayReady=true
    } catch(error) {
      dialog.showErrorBox('Tray unavailable',error.message)
    }
    win.on('minimize',()=>{
      if (!trayReady) return
      win.webContents.send('minimize-to-tray')
    })
  }
  ipcMain.handle('connect',()=>{
    connected=true
    return pending.splice(0)
  })
  ipcMain.on('finish',()=>{if(!smoke)win.close()})
  ipcMain.on('restore',()=>win.restore())
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
  win.webContents.on('will-navigate', event => event.preventDefault())
  ipcMain.handle('request', async (_, input) => {
    const {action,...fields} = input
    if (action === 'overlay') {
      win.setTitleBarOverlay({color:fields.color, symbolColor:fields.text})
      return {}
    }
    const request = {...fields,action,file:null}
    if(action==='themes')return themeList()
    if(action==='theme-css'){
      const item=themeList().themes.find(t=>t.id===fields.id)
      if(!item)throw Error('Theme unavailable. Reload styles or choose another theme.')
      return {css:readStyle(path.join(themeRoot,item.id,'theme.css'))}
    }
    if(action==='theme-directory'){
      const error=await shell.openPath(themeRoot)
      if(error)throw Error(error)
      return {}
    }
    if (['theme','theme-folder','study','vault'].includes(action)) {
      const folder = action === 'vault'||action==='theme-folder'
      const selection = await dialog.showOpenDialog(win,{
        properties:[folder?'openDirectory':'openFile'],
        filters:folder?[]:[{name:action,extensions:[action==='theme'?'css':'csv']}]
      })
      if (selection.canceled) return null
      const file = selection.filePaths[0]
      if (file.startsWith('\\\\')) throw Error('Choose a local file.')
      if(action==='theme'||action==='theme-folder')return copyTheme(file,folder)
      request.file = file
    }
    return new Promise((resolve,reject)=>{
      const child = execFile(python,['-B','-X','utf8',path.join(__dirname,'backend.py'),...(smoke?[app.getPath('userData')]:[])],
        {windowsHide:true,cwd:__dirname,maxBuffer:32*1024*1024},(error,out)=>{
          if(error) return reject(error)
          try {
            const result=JSON.parse(out)
            if(!smoke&&!result.error&&['save','delete','done','review'].includes(action))
              agent('--refresh').catch(console.error)
            resolve(result)
          } catch(e) {reject(e)}
        })
      child.stdin.on('error',reject)
      child.stdin.end(JSON.stringify(request))
    })
  })
  if (smoke) win.webContents.setBackgroundThrottling(false)
  await win.loadFile('index.html')
  if (smoke) {
    try {
      await win.webContents.executeJavaScript(fs.readFileSync(path.join(__dirname,'smoke.js'),'utf8'))
      win.setContentSize(710,600)
      await new Promise(r=>setTimeout(r,500))
      const fits = await win.webContents.executeJavaScript("article.scrollWidth<=article.clientWidth && document.body.scrollWidth<=innerWidth")
      if(!fits)throw Error('Narrow layout overflow')
      const picture = await win.webContents.capturePage()
      fs.writeFileSync(path.join(app.getPath('userData'),'today.png'),picture.toPNG())
      console.log('Passed',app.getPath('userData'))
      app.exit(0)
    } catch(e) { console.error(e); app.exit(1) }
  }
}