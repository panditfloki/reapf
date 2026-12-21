const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('notes', {
  exportCsv: (rows) => ipcRenderer.invoke('notes:export', rows)
});
