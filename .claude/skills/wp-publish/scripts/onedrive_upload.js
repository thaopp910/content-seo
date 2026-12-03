// wp-publish step 6b: upload the .docx that mcp__chrome__upload_file put on <input id="__cc_up">
// into the site's OneDrive Word folder. Run with mcp__chrome__javascript_eval on a tab that is open
// on the OneDrive host (azurehthcomm-my.sharepoint.com), after step 6b.3 created the input and
// attached the file. Edit only the CFG line at the bottom (config.local.json sites.<host>.word_folder).
// overwrite=false: if a file with that name already exists, the call fails instead of replacing it.
(async (CFG) => {
  const inp = document.getElementById('__cc_up');
  const f = inp && inp.files[0];
  if (!f) return JSON.stringify({error: 'no file on #__cc_up'});
  const dg = await (await fetch(CFG.base + '/_api/contextinfo', {
    method: 'POST', headers: {Accept: 'application/json;odata=nometadata'}})).json();
  const url = `${CFG.base}/_api/web/GetFolderByServerRelativePath(decodedurl='${CFG.folder}')` +
              `/Files/AddUsingPath(decodedurl='${f.name.replace(/'/g, "''")}',overwrite=false)`;
  const r = await fetch(url, {method: 'POST', body: await f.arrayBuffer(),
    headers: {Accept: 'application/json;odata=nometadata', 'X-RequestDigest': dg.FormDigestValue}});
  const j = await r.json();
  inp.remove();
  return JSON.stringify({status: r.status, name: j.Name, length: j.Length, path: j.ServerRelativeUrl,
                         error: j['odata.error'] && j['odata.error'].message.value});
})({base: '<word_folder.base from config.local.json>',
    folder: '<word_folder.folder from config.local.json>'})
