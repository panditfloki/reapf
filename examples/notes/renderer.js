document.querySelector('#export-notes').addEventListener('click', async () => {
  const csv = await window.notes.exportCsv([{ title: 'First note', text: 'Hello' }]);
  document.querySelector('#output').textContent = csv;
});
