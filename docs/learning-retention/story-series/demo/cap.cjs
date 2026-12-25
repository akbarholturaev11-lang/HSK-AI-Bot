const{chromium}=require('playwright');const[,,k,n]=process.argv.map(Number);(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:360,height:640},deviceScaleFactor:2});p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+process.cwd()+'/out/index.html');await p.evaluate(()=>document.body.classList.add('shot'));const F=31*30,a=Math.floor(F*k/n),z=Math.floor(F*(k+1)/n);
for(let i=a;i<z;i++){await p.evaluate(t=>EP.draw(t),i/30);await p.screenshot({path:`fr/${String(i).padStart(4,'0')}.jpg`,type:'jpeg',quality:93})}await b.close()})()
