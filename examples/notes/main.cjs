const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('node:path');
const { renderCsv } = require('./csv.cjs');
ipcMain.handle('notes:export', (_event, notes) => renderCsv(notes));
app.whenReady().then(() => {
  const win = new BrowserWindow({ webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true } });
  win.loadFile('index.html');
});
