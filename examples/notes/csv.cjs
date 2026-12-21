function quote(value) { return '"' + String(value).replaceAll('"', '""') + '"'; }
function renderCsv(rows) {
  return 'title,text\n' + rows.map((row) => [row.title, row.text].map(quote).join(',')).join('\n');
}
module.exports = { renderCsv };
