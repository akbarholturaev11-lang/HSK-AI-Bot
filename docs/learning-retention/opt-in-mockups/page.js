const SN=["Ertalab dars","Kechqurun dars","Muzlatishdan keyin","Do‘stlar","Kuchli qo‘l","Kristallar","Payvandchi","Quchoq","Arg‘imchoq","Tovada","Isinyapti","Uchqur","Bodibilder","Gullar","Juda katta","Halqa","Sevgi","Hayrat","Bodring","Kamalak"];
const st={lang:"uz",w:390,still:matchMedia("(prefers-reduced-motion: reduce)").matches};
const app=document.getElementById("app");
const seg=(k,opts)=>`<div class="seg" role="group">${opts.map(([v,l])=>`<button type="button" aria-pressed="${st[k]===v}" onclick='st["${k}"]=${JSON.stringify(v)};draw()'>${l}</button>`).join("")}</div>`;
function draw(){const y=scrollY;app.innerHTML=`<div class="bar"><h1>Maket: eslatma va vidjet</h1>${seg("lang",[["uz","O‘zbekcha"],["ru","Русский"],["tj","Тоҷикӣ"]])}${seg("w",[[320,"320"],[390,"390"],[430,"430"]])}${seg("still",[[false,"Harakat bor"],[true,"Kam harakat"]])}</div>
<div class="wall w${st.w}">${IDS.map(id=>`<div class="it"><h2>${NAMES[id]}</h2>${R(id,st.lang,st.w,st.still)}</div>`).join("")}</div>
<h2 class="hh">20 ta sahna</h2><div class="sc20">${SN.map((n,i)=>`<figure><div class="wd">${sc(i+1)}</div><figcaption>${i+1}. ${n}</figcaption></figure>`).join("")}</div>`;scrollTo(0,y)}
if(!window.SHEET)draw();
