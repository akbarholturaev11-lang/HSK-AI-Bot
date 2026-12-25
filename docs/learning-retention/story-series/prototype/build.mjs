// Builds the clickable prototype: node build.mjs <track.mp3 made by ../demo/audio.py> <output.html>
import fs from 'fs';import vm from 'vm';import{CAST,L,W,R,g}from'../demo/data.mjs';
const[,,track,out]=process.argv,read=f=>fs.readFileSync(new URL(f,import.meta.url),'utf8');
vm.runInNewContext(fs.readFileSync(R+'app/static/assets/characters/hsk-scene-settings.js','utf8'),Object.assign(g,{window:g,globalThis:g}));
const s=(d,f)=>`<svg viewBox="0 0 24 24" fill="${f||'none'}" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC={phone:s('<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>'),play:s('<path d="M6 4v16l13-8z"/>','currentColor'),down:s('<path d="M6 7l6 6 6-6M6 13l6 6 6-6"/>'),spark:s('<path d="M11 4c.6 5 2 6.400 7 7c-5 .6-6.400 2-7 7c-.6-5-2-6.400-7-7c5-.6 6.400-2 7-7zM19 3v4M17 5h4"/>'),sound:s('<path d="M15 8a5 5 0 0 1 0 8M17.700 5a9 9 0 0 1 0 14M6 15H4a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1h2l3.500-4.500A.8.8 0 0 1 11 5v14a.8.8 0 0 1-1.500.5z"/>'),x:s('<path d="M18 6L6 18M6 6l12 12"/>'),send:s('<path d="M12 19V5M5 12l7-7 7 7"/>'),star:s('<path d="M12 17.800l-6.200 3.200 1.200-6.900-5-4.900 6.900-1L12 2l3.100 6.200 6.900 1-5 4.900 1.200 6.900z"/>'),
map:s('<path d="M3 7l6-3 6 3 6-3v13l-6 3-6-3-6 3zM9 4v13M15 7v13"/>'),reel:s('<rect x="4" y="3" width="16" height="18" rx="4"/><path d="M10 8.500v7l5.500-3.500z" fill="currentColor"/>'),bar:s('<path d="M2 12h1M6 8H4a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2M6 7v10a1 1 0 0 0 1 1h1a1 1 0 0 0 1-1V7a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1M9 12h6M15 7v10a1 1 0 0 0 1 1h1a1 1 0 0 0 1-1V7a1 1 0 0 0-1-1h-1a1 1 0 0 0-1 1M18 8h2a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-2M22 12h-1"/>'),cup:s('<path d="M8 21h8M12 17v4M7 4h10M17 4v8a5 5 0 0 1-10 0V4M3 9a2 2 0 1 0 4 0a2 2 0 1 0-4 0M17 9a2 2 0 1 0 4 0a2 2 0 1 0-4 0"/>'),user:s('<path d="M8 7a4 4 0 1 0 8 0a4 4 0 0 0-8 0M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/>')};
IC.starf=IC.star.replace('fill="none"','fill="currentColor"');
// The scene is the demo's own drawing code; its player and subtitles stay behind.
const page=read('../demo/page.html'),a=page.indexOf("const $=i=>document.getElementById(i),art=$('art')"),z=page.indexOf('/* ---------- subtitles ---------- */');
let scene=page.slice(a,z);const tail="const ek=pr(t,27.9,28.4)";
if(a<0||z<0||!scene.includes(tail))throw Error('demo scene moved');
scene='window.SCENE=(()=>{'+scene.slice(0,scene.indexOf(tail))+"show(el.end,0)}return{draw,DUR}})();";
const char=(c,m)=>g.HSKCharacters.render(c,m).replace('role="img"','aria-hidden="true"').replace(/ aria-label="[^"]*"/,''),cafe=g.HSKSceneSettings.render('cafe');
let h=read('mock.html');const put=(k,v)=>{if(!h.includes(k))throw Error(k);h=h.split(k).join(v)};
h=h.replace(/<!--i:(\w+)-->/g,(_,k)=>IC[k]).replace(/<!--c:(\w+):([\w-]+)-->/g,(_,c,m)=>char(c,m));
put('<!--second-->',cafe.back+char('rabbit','wrong').replace('<svg ','<svg style="left:14%" ')+char('panda','talk').replace('<svg ','<svg style="right:12%" ')+cafe.front);
put('/*SCENE*/',scene);put('/*CAST*/',JSON.stringify(CAST));put('/*LINES*/',JSON.stringify(L));put('/*WORDS*/',JSON.stringify(W));put('/*ICONS*/',JSON.stringify(IC));put('/*TRACK*/','data:audio/mpeg;base64,'+fs.readFileSync(track).toString('base64'));
fs.writeFileSync(out,h);console.log(out,h.length);
