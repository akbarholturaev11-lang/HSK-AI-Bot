import { createRequire } from "node:module"; const { chromium } = createRequire(import.meta.url)("playwright"); import { writeFileSync } from "node:fs";
const b=await chromium.launch(); const p=await b.newPage({viewport:{width:1700,height:900},deviceScaleFactor:1}); const errs=[]; p.on("pageerror",e=>errs.push(String(e)));
await p.goto("file://"+process.cwd()+"/maket.html");
const mode=process.argv[2];
if(mode==="scenes"){const q=await b.newPage({viewport:{width:1180,height:900},deviceScaleFactor:2});await q.goto("file://"+process.cwd()+"/maket.html");await q.evaluate(()=>{document.querySelectorAll(".bar,.wall,.hh").forEach(n=>n.remove());const g=document.querySelector(".sc20");g.style.cssText="grid-template-columns:repeat(5,1fr);padding:24px;max-width:none";g.querySelectorAll("figcaption").forEach(n=>n.style.fontSize="17px")});await q.waitForTimeout(500);await q.screenshot({path:process.argv[3],fullPage:true});await b.close();process.exit()}
if(mode==="check"){ let bad=0;
 for(const lang of ["uz","ru","tj"]) for(const w of [320,390,430]) { await p.evaluate(([l,w])=>{st.lang=l;st.w=w;st.still=true;draw()},[lang,w]); await p.waitForTimeout(150);
  const r=await p.evaluate(()=>{const out=[];document.querySelectorAll(".ph").forEach(ph=>{const B=ph.getBoundingClientRect();
   ph.querySelectorAll(".bub,.cta,.txt,.ttl,.dlg,.dlg p,.dlg h4,.yes,.nope,.nt b,.nt em,.bnr p,.bnc,.sh h3,.sh p,.sh li span,.card div,.card p,.hd b,.rw,.hint,.nw,.hero,.reel,.pv,.pv p,.fr").forEach(n=>{const r=n.getBoundingClientRect();if(n.className==="reel")return;
    if(r.left<B.left-1||r.right>B.right+1||r.top<B.top-1||(r.bottom>B.bottom+1))out.push([ph.dataset.id,n.className||n.tagName,"outside",Math.round(r.bottom-B.bottom)]);
    if(n.scrollWidth>n.clientWidth+1&&!n.matches(".fr,.hero,.dlg"))out.push([ph.dataset.id,n.className||n.tagName,"wide",n.textContent.slice(0,40)])});
   const m=ph.querySelector(".mid"),t=ph.querySelector(".ttl,.guide"),f=ph.querySelector(".foot");
   if(m&&t){for(const k of m.children){const r=k.getBoundingClientRect(),tb=t.getBoundingClientRect(),fb=f.getBoundingClientRect(),q=ph.querySelector(".fr");if(!k.classList.contains("reel")&&r.top<tb.bottom-1)out.push([ph.dataset.id,k.className,"under title",Math.round(tb.bottom-r.top)]);if(r.bottom>fb.top+1&&!k.classList.contains("dlg"))out.push([ph.dataset.id,k.className,"under footer",Math.round(r.bottom-fb.top)])}}
   const nm=ph.querySelector(".bnr p");if(nm&&nm.getBoundingClientRect().height>62)out.push([ph.dataset.id,"banner 4 lines"])});return out});
  if(r.length){bad+=r.length;console.log(lang,w,JSON.stringify(r))}}
 console.log("problems",bad) }
else { await p.close(); const p2=await b.newPage({viewport:{width:1700,height:900},deviceScaleFactor:+(process.env.DSF||1)}); await p2.goto("file://"+process.cwd()+"/maket.html"); const [,,,lang,w,still,cols,ids]=process.argv; const W=+w,c=+cols;
 await p2.setViewportSize({width:c*(W+28)+32,height:900});
 await p2.evaluate(([l,w,s,ids])=>{st.lang=l;st.w=w;st.still=true;draw();document.querySelector(".bar").remove();document.querySelectorAll(".hh,.sc20").forEach(n=>n.remove());if(ids)document.querySelectorAll(".it").forEach(n=>{if(!ids.split(",").includes(n.querySelector(".ph").dataset.id))n.remove()})},[lang,W,still==="1",ids]);
 await p2.waitForTimeout(500); await p2.screenshot({path:mode,fullPage:true}); }
console.log(errs.join("\n")); await b.close();
