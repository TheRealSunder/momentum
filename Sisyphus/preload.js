const {contextBridge, ipcRenderer} = require('electron')
contextBridge.exposeInMainWorld('desktop',{
  request: data=>ipcRenderer.invoke('request',data),
  connect: callback=>{
    ipcRenderer.on('open-mode',(_,mode)=>callback(mode))
    return ipcRenderer.invoke('connect')
  },
  minimize: callback=>ipcRenderer.on('minimize-to-tray',()=>callback()),
  finish: ()=>ipcRenderer.send('finish'),
  restore: ()=>ipcRenderer.send('restore')
})