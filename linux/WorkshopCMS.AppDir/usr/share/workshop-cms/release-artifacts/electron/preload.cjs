const { contextBridge } = require('electron');
contextBridge.exposeInMainWorld('blackTigerDesktop', {
  version: '4.0.0',
  platform: process.platform,
});
