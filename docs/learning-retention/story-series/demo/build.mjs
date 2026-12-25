import fs from 'fs';import{CAST,L,W}from'./data.mjs';
let h=fs.readFileSync('page.html','utf8');const put=(k,v)=>{h=h.split(k).join(v)};
put('/*CAST*/',JSON.stringify(CAST));put('/*LINES*/',JSON.stringify(L));put('/*WORDS*/',JSON.stringify(W));put('/*TRACK*/','data:audio/mpeg;base64,'+fs.readFileSync('track.mp3').toString('base64'));
fs.mkdirSync('out',{recursive:true});fs.writeFileSync('out/index.html',h);console.log(h.length,JSON.stringify(CAST).length);
