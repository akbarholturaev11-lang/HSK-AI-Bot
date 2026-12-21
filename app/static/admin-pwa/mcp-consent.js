/* Public consent labels only; no token persistence or API calls. */
(() => {
  'use strict';
  const copy=window.HSKAI_ADMIN_I18N?.uz;
  if(!copy)return;
  document.querySelectorAll('[data-i18n]').forEach(el=>{
    const value=copy[el.dataset.i18n];
    if(typeof value==='string')el.textContent=value;
  });
  document.title='HSK AI · '+(copy[document.querySelector('h1')?.dataset.i18n]||'MCP');
  document.getElementById('mcp-retry')?.addEventListener('click',()=>location.reload());
})();
