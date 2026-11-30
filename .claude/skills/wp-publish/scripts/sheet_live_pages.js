// Set CFG.tab and CFG.siteHost at the bottom to the target site (config.json "sites"), then paste this whole file into mcp__chrome__javascript_eval on a tab that has the keyword sheet
// open on azurehthcomm.sharepoint.com (the SharePoint login cookie does the auth).
// Edit only the CFG line at the bottom. It downloads the .xlsx through the SharePoint REST API,
// unzips it in the page (DecompressionStream), reads one tab, and returns the rows that are
// Live and have a Live Pages URL: [{row, kw, cat, title, url}]. Nothing leaves the browser
// except that short list.
//
// Columns in a website tab (header row 1): B Main Keyword, H Main Category, I Status,
// U Title, W Live Pages. The script finds them by header text, so a moved column still works.
(async (CFG) => {
  const api = `${CFG.spSite}/_api/web/GetFileById('${CFG.fileId}')/$value`;
  const res = await fetch(api);
  if (!res.ok) return JSON.stringify({error: `download ${res.status}`});
  const u8 = new Uint8Array(await res.arrayBuffer()), dv = new DataView(u8.buffer);

  // Minimal zip reader: central directory -> local header -> raw deflate.
  let eocd = u8.length - 22;
  while (eocd > 0 && dv.getUint32(eocd, true) !== 0x06054b50) eocd--;
  const files = {};
  for (let i = 0, off = dv.getUint32(eocd + 16, true), n = dv.getUint16(eocd + 10, true); i < n; i++) {
    const fl = dv.getUint16(off + 28, true), el = dv.getUint16(off + 30, true), cl = dv.getUint16(off + 32, true);
    files[new TextDecoder().decode(u8.slice(off + 46, off + 46 + fl))] = {
      method: dv.getUint16(off + 10, true), size: dv.getUint32(off + 20, true), lho: dv.getUint32(off + 42, true)};
    off += 46 + fl + el + cl;
  }
  const unzip = async (name) => {
    const f = files[name]; if (!f) return null;
    const s = f.lho + 30 + dv.getUint16(f.lho + 26, true) + dv.getUint16(f.lho + 28, true);
    const data = u8.slice(s, s + f.size);
    if (f.method === 0) return new TextDecoder().decode(data);
    return new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
  };
  const xml = async (name) => new DOMParser().parseFromString(await unzip(name), 'application/xml');

  const wb = await xml('xl/workbook.xml'), rels = await xml('xl/_rels/workbook.xml.rels');
  const relMap = {};
  [...rels.getElementsByTagName('Relationship')].forEach(r => relMap[r.getAttribute('Id')] = r.getAttribute('Target'));
  const R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const tabs = [...wb.getElementsByTagName('sheet')].map(s => ({name: s.getAttribute('name'), target: relMap[s.getAttributeNS(R, 'id')]}));
  const tab = tabs.find(t => t.name.toLowerCase().includes(CFG.tab.toLowerCase()));
  if (!tab) return JSON.stringify({error: 'tab not found', tabs: tabs.map(t => t.name)});

  const ss = [...(await xml('xl/sharedStrings.xml')).getElementsByTagName('si')]
    .map(si => [...si.getElementsByTagName('t')].map(t => t.textContent).join(''));
  const sheet = await xml('xl/' + tab.target.replace(/^\/?xl\//, ''));
  const rows = [...sheet.getElementsByTagName('row')].map(r => {
    const o = {_r: +r.getAttribute('r')};
    [...r.getElementsByTagName('c')].forEach(c => {
      const v = c.getElementsByTagName('v')[0], it = c.getElementsByTagName('t')[0];
      let val = v ? v.textContent : (it ? it.textContent : '');
      if (c.getAttribute('t') === 's' && v) val = ss[+val];
      o[c.getAttribute('r').replace(/\d+/g, '')] = String(val).trim();
    });
    return o;
  });

  const head = rows[0], col = (re) => Object.keys(head).find(k => k !== '_r' && re.test(head[k]));
  const C = {kw: col(/^main keyword$/i), cat: col(/^main category$/i), status: col(/^status$/i),
             title: col(/^title$/i), url: col(/^live pages?$/i)};
  if (!C.url || !C.status) return JSON.stringify({error: 'columns not found', head});

  const live = rows.slice(1)
    .filter(o => /^live$/i.test(o[C.status] || '') && /^https?:\/\//.test(o[C.url] || ''))
    .filter(o => !CFG.siteHost || o[C.url].includes(CFG.siteHost))
    .map(o => ({row: o._r, kw: o[C.kw] || '', cat: o[C.cat] || '', title: o[C.title] || '', url: o[C.url]}));
  return JSON.stringify({tab: tab.name, live: live.length, rows: live});
})({spSite: 'https://azurehthcomm.sharepoint.com/sites/VNSoftwareSolution-Documents',
    fileId: '8CF72020-156D-4F39-8FFE-CB9099E9E92A', tab: 'Root-AI.com', siteHost: 'root-ai.com'})
