/* Mock-up screens E1-E15. `R(id, lang, {w,h,still})` returns one phone screen. */
const T = {
 uz:{ e1:"Eslatib turaman, odatga aylanadi!", e1c:"Eslatib tur", aT:"<b>HSK AI</b> ilovasiga bildirishnoma yuborishga ruxsat berilsinmi?", aY:"Ruxsat berish", aN:"Rad etish",
  iT:"“HSK AI” sizga bildirishnoma yubormoqchi", iB:"Bildirishnomalarda ovoz va belgi bo‘lishi mumkin.", iY:"Ruxsat berish", iN:"Yo‘q",
  e2:"Bosh ekrandan ham qo‘llab turaman!", e2c:"Pandaga joy berish",
  e3:"Seriyangiz bosh ekranda tursin!", add:"Vidjet qo‘shish", no:"Hozir emas", later:"Keyinroq",
  e4:"Panda yordam beradi: vidjet qo‘shing, <i>2× XP</i> oling", e4n:"2× XP siz davom etish", e4x:"Panda yordam beradi! Vidjetini qo‘shing",
  e5:"Panda bosh ekranda bo‘lsa, olov o‘chmaydi!", e6:"Eslatma yoqmaydimi? Vidjetni sinab ko‘ring!",
  e7:"Pandaning eslatmalari sizga yetmayapti!", on:"Yoqish",
  e7h:"Eslatmalar telefonda o‘chiq", s1:"iPhone sozlamalari → <b>Bildirishnomalar</b> → <b>HSK AI</b>", s2:"<b>Bildirishnomalarga ruxsat</b> ni yoqing", ok:"Tushundim",
  en:"Eslatmani yoqish", now:"hozir",
  e8:"Eslatma bilan odat mustahkam bo‘ladi", n8:["Salom, bu Panda! 👋","Xitoychaga tayyormisiz?"],
  e9:"Muzlatish tugasa, Panda aytib tursinmi?", n9:["Muzlatish qolmadi!","Bugun kiring, seriya saqlansin."],
  e10:"Ligada o‘rningizni yo‘qotmang", n10:["5‑o‘ringa tushdingiz!","Bitta dars bilan qaytaring."],
  e11:"Madina eslatmalarini o‘tkazib yubormang", n11:["Madina","🎒 Seriyani yolg‘iz ko‘taryapman!"],
  e12:"Eslatmani yoqamizmi?", e12b:"Mashqni unutmasligingiz uchun eslatib turamiz.", e12n:"Kerak emas",
  set:"Sozlamalar", rows:["Til","Bildirishnomalar","Dars vaqti"], vals:["O‘zbek","O‘chiq","19:40"], e13:"Vidjet sovg‘asi", e13b:"Vidjet qo‘shing, 10 daqiqa 2× XP oling", e13a:"Boshlash", neu:"YANGI", wid:"Vidjetlar",
  e14:["Ertalabki dars!","Vidjetga yangi Panda ochildi"], e14b:["Olov kuchayyapti!","Vidjetga yangi Panda ochildi"], cont:"Davom etish", seeIt:"Uni ko‘rish uchun vidjetni qo‘shing",
  e15:"Vidjet Pandalari", cnt:"20 tadan <b>5</b> tasi ochiq", c1:"Ertalab dars qiling", c2:"Kechqurun dars qiling", c3:"Muzlatishdan keyin qayting", c0:"Seriyani davom ettiring", got:"Ochilgan: 21-dekabr", close:"Yopish" },
 ru:{ e1:"Буду напоминать — и учёба войдёт в привычку!", e1c:"Напоминай мне", aT:"Разрешить приложению <b>HSK AI</b> отправлять вам уведомления?", aY:"Разрешить", aN:"Запретить",
  iT:"Приложение «HSK AI» хочет отправлять вам уведомления", iB:"Уведомления могут быть со звуком и значками.", iY:"Разрешить", iN:"Нет",
  e2:"И с главного экрана буду вас поддерживать!", e2c:"Дать Панде место",
  e3:"Пусть серия будет на главном экране!", add:"Добавить виджет", no:"Не сейчас", later:"Позже",
  e4:"Панда поможет: добавьте виджет и получите <i>2× XP</i>", e4n:"Продолжить без 2× XP", e4x:"Панда поможет! Добавьте её виджет",
  e5:"Пока Панда на главном экране, огонь не погаснет!", e6:"Не любите напоминания? Попробуйте виджет!",
  e7:"Вы пропускаете напоминания Панды!", on:"Включить",
  e7h:"Напоминания выключены на телефоне", s1:"Настройки iPhone → <b>Уведомления</b> → <b>HSK AI</b>", s2:"Включите <b>Допуск уведомлений</b>", ok:"Понятно",
  en:"Включить напоминания", now:"сейчас",
  e8:"С напоминаниями привычка крепче", n8:["Привет, это Панда! 👋","Готовы к китайскому?"],
  e9:"Сказать вам, когда закончится заморозка?", n9:["Заморозок не осталось!","Зайдите сегодня и сохраните серию."],
  e10:"Не потеряйте своё место в лиге", n10:["Вы опустились на 5‑е место!","Один урок — и вы вернётесь."],
  e11:"Не пропускайте напоминания Мадины", n11:["Мадина","🎒 Тащу нашу серию в одиночку!"],
  e12:"Включим напоминания?", e12b:"Напомним, чтобы вы не забывали о занятиях.", e12n:"Не нужно",
  set:"Настройки", rows:["Язык","Уведомления","Время урока"], vals:["Русский","Выкл.","19:40"], e13:"Подарок за виджет", e13b:"Добавьте виджет и получите 2× XP на 10 минут", e13a:"Начать", neu:"НОВОЕ", wid:"Виджеты",
  e14:["Утренний урок!","Для виджета открыта новая Панда"], e14b:["Огонь разгорается!","Для виджета открыта новая Панда"], cont:"Продолжить", seeIt:"Чтобы её увидеть, добавьте виджет",
  e15:"Панды для виджета", cnt:"Открыто <b>5</b> из 20", c1:"Урок утром", c2:"Урок вечером", c3:"Вернитесь после заморозки", c0:"Продолжайте серию", got:"Открыта 21 декабря", close:"Закрыть" },
 tj:{ e1:"Ёдрас мекунам, ки дарс одат шавад!", e1c:"Ба ман ёдрас кун", aT:"Ба <b>HSK AI</b> иҷозат медиҳед, ки огоҳинома фиристад?", aY:"Иҷозат додан", aN:"Рад кардан",
  iT:"«HSK AI» мехоҳад ба шумо огоҳинома фиристад", iB:"Огоҳиномаҳо метавонанд бо садо ва нишона бошанд.", iY:"Иҷозат", iN:"Не",
  e2:"Аз экрани асосӣ ҳам дастгирӣ мекунам!", e2c:"Ба Панда ҷой додан",
  e3:"Силсилаатон дар экрани асосӣ бошад!", add:"Илова кардани виҷет", no:"Ҳоло не", later:"Дертар",
  e4:"Панда кӯмак мекунад: виҷет илова кунед, <i>2× XP</i> гиред", e4n:"Бе 2× XP идома додан", e4x:"Панда кӯмак мекунад! Виҷеташро илова кунед",
  e5:"Панда дар экрани асосӣ бошад, оташ хомӯш намешавад!", e6:"Ёдрасҳо маъқул нестанд? Виҷетро санҷед!",
  e7:"Ёдрасҳои Панда ба шумо намерасанд!", on:"Фаъол",
  e7h:"Ёдрасҳо дар телефон хомӯшанд", s1:"Танзимоти iPhone → <b>Огоҳиномаҳо</b> → <b>HSK AI</b>", s2:"<b>Иҷозати огоҳиномаҳо</b>-ро фаъол кунед", ok:"Фаҳмидам",
  en:"Фаъол кардани ёдрас", now:"ҳоло",
  e8:"Бо ёдрас одат мустаҳкам мешавад", n8:["Салом, ин Панда! 👋","Ба чинӣ тайёред?"],
  e9:"Яхкунӣ тамом шавад, Панда хабар диҳад?", n9:["Яхкунӣ намонд!","Имрӯз дароед, силсила нигоҳ дошта шавад."],
  e10:"Ҷои худро дар лига аз даст надиҳед", n10:["Ба ҷои 5‑ум фаромадед!","Бо як дарс баргардонед."],
  e11:"Ёдрасҳои Мадинаро аз даст надиҳед", n11:["Мадина","🎒 Силсиларо танҳо мебардорам!"],
  e12:"Ёдрасро фаъол кунем?", e12b:"Ёдрас мекунем, то машқро фаромӯш накунед.", e12n:"Лозим нест",
  set:"Танзимот", rows:["Забон","Огоҳиномаҳо","Вақти дарс"], vals:["Тоҷикӣ","Хомӯш","19:40"], e13:"Тӯҳфаи виҷет", e13b:"Виҷет илова кунед, 10 дақиқа 2× XP гиред", e13a:"Оғоз", neu:"НАВ", wid:"Виҷетҳо",
  e14:["Дарси субҳ!","Барои виҷет пандаи нав кушода шуд"], e14b:["Оташ афзуда истодааст!","Барои виҷет пандаи нав кушода шуд"], cont:"Идома додан", seeIt:"Барои дидан виҷетро илова кунед",
  e15:"Пандаҳои виҷет", cnt:"Аз 20-то <b>5</b>-тоаш кушода", c1:"Субҳ дарс кунед", c2:"Бегоҳ дарс кунед", c3:"Пас аз яхкунӣ баргардед", c0:"Силсиларо идома диҳед", got:"Кушода шуд: 21 декабр", close:"Пӯшидан" } };
const NAMES = {E1:"E1. Eslatma, Android",E1i:"E1. Eslatma, iPhone",E2:"E2. Vidjet, onboarding",E3:"E3. 1-kun",E4:"E4. 2-kun, mukofot bilan",E4x:"E4. 2-kun, mukofotsiz",E5:"E5. 3-kun",E6:"E6. Eslatma o‘chiq",E7:"E7. Kurs: banner",E7i:"E7. iPhone: yo‘l ko‘rsatish",E8:"E8. Sabab: seriya",E9:"E9. Sabab: muzlatish",E10:"E10. Sabab: liga",E11:"E11. Sabab: do‘st (keyin)",E12:"E12. Kurs: pastki varaq",E13:"E13. Sozlamalardagi joyi",E14:"E14. Ko‘rinish ochildi",E14x:"E14. Vidjet hali yo‘q",E15:"E15. To‘plam",E15x:"E15. Rasm bosilganda"};
const IDS = Object.keys(NAMES);
const FL = '<svg viewBox="0 0 100 118"><path d="M50 108C27 108 12 92 12 70C12 55 19 43 26 33C28 30 32 31 33 34L36 42C39 29 46 18 55 9C57 7 60 7 62 9C76 24 88 44 88 70C88 92 73 108 50 108Z" fill="#FF9A1F"/><path d="M50 97C40 97 34 90 34 82C34 73 42 65 48 59C49 58 51 58 52 59C58 65 66 73 66 82C66 90 60 97 50 97Z" fill="#FFF0A6"/></svg>';
const BELL = '<svg viewBox="0 0 24 24"><path d="M12 2a1.6 1.6 0 0 0-1.6 1.6v.5A6 6 0 0 0 6 10v4.2L4.4 17a.8.8 0 0 0 .7 1.2h13.8a.8.8 0 0 0 .7-1.2L18 14.2V10a6 6 0 0 0-4.4-5.9v-.5A1.6 1.6 0 0 0 12 2Zm-2.2 17.6a2.3 2.3 0 0 0 4.4 0Z" fill="currentColor"/></svg>';
const BACK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>';
const LOCK = '<svg viewBox="0 0 24 24"><rect x="5" y="10.5" width="14" height="10" rx="3" fill="currentColor"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>';
const sc = n => `<img class="sc" src="${SCENES[n]}" alt="">`;
const wd = (n, num, extra="") => `<div class="wd">${sc(n)}<div class="num">${FL}<b>${num}</b></div>${extra}</div>`;
const bar = (dark) => `<div class="st${dark?" dk":""}"><span>10:24</span><span class="sti"><i></i><i></i><i></i></span></div>`;
const frame = (inner, cls="") => `<div class="fr ${cls}"><div class="gr">${inner}${"<u></u>".repeat(cls==="dk"?5:8)}</div></div>`;
const cta = (t, cls="") => `<div class="cta ${cls}">${t}</div>`;
const li = (t, text, mid, btn, pose) => `${bar()}<div class="top"><span class="bk">${BACK}</span><div class="pb"><i></i></div></div>
  <div class="guide"><div class="pn">${PANDA[pose]}</div><div class="bub">${text}</div></div><div class="mid">${mid}</div><div class="foot">${cta(btn)}</div>`;
const offer = (t, title, inner, cls, yes, no) => `${bar()}<div class="ttl">${title}</div><div class="mid low">${frame(inner, cls)}</div><div class="foot up">${cta(yes)}<div class="txt">${no}</div></div>`;
const note = (t, n) => `<div class="nt"><img src="${LOGO}" alt=""><div><p><span>HSK AI</span><span>${t.now}</span></p><b>${n[0]}</b><em>${n[1]}</em></div></div>`;
const ask = (t, title, n) => `${bar()}<div class="ttl">${title}</div><div class="mid low"><div class="fr nfr">${note(t,n)}<div class="gr">${"<u></u>".repeat(12)}</div></div></div><div class="foot up">${cta(t.en)}<div class="txt">${t.no}</div></div>`;
const reel = (at, open) => `<div class="reel">${[-2,-1,0,1,2].map(d => { const k = ((at-1+d+20)%20)+1; return `<div class="rl${d===0?" on":""}${d>0||!open.includes(k)?" off":""}">${sc(k)}</div>`; }).join("")}</div>`;
const OPEN = [4,5,6,7,1];
const look = (t, head, n, num, open, foot) => `${bar()}<div class="ttl big"><small>${head[0]}</small>${head[1]}</div><div class="mid"><div class="hero"><div class="rays"></div>${wd(n, num)}</div>${reel(n, open)}</div><div class="foot up">${foot}</div>`;
const grid = t => `<div class="col">${Array.from({length:20},(_,i)=>i+1).map(k => { const o=OPEN.includes(k); return `<div class="ck${o?"":" off"}"><div>${sc(k)}${o?"":`<span class="lk">${LOCK}</span>`}</div>${o?"":`<p>${k<=3?t["c"+k]:t.c0}</p>`}</div>`; }).join("")}</div>`;
const SCREEN = {
 E1:t=>li(t,t.e1,`<div class="dlg"><span class="bell">${BELL}</span><p>${t.aT}</p><div class="yes">${t.aY}</div><div class="nope">${t.aN}</div><span class="arr">➜</span></div>`,t.e1c,"wave"),
 E1i:t=>li(t,t.e1,`<div class="dlg ios"><h4>${t.iT}</h4><p>${t.iB}</p><div class="two"><div class="nope">${t.iN}</div><div class="yes">${t.iY}</div></div><span class="arr">➜</span></div>`,t.e1c,"wave"),
 E2:t=>li(t,t.e2,frame(`<div class="swap">${[4,8,12,20].map((n,i)=>`<div style="--i:${i}">${wd(n,n-3)}</div>`).join("")}</div>`,"dk"),t.e2c,"point"),
 E3:t=>offer(t,t.e3,`<div class="pop">${wd(4,1)}</div>`,"",t.add,t.no),
 E4:t=>offer(t,t.e4,`<div class="pop">${wd(5,2,'<span class="xp">2× XP</span>')}</div>`,"",t.add,t.e4n),
 E4x:t=>offer(t,t.e4x,`<div class="pop">${wd(5,2)}</div>`,"",t.add,t.no),
 E5:t=>offer(t,t.e5,`<div class="pop">${wd(6,3)}</div>`,"",t.add,t.no),
 E6:t=>offer(t,t.e6,`<div class="pop">${wd(12,9)}</div>`,"gy",t.add,t.later),
 E7:(t,l,w)=>`<div class="bn">${bar(true)}<div class="bnr"><span class="bnp">${PANDA.wave}<i class="bnb">${BELL}</i></span><p>${t.e7}</p><span class="bnc">${t.on}</span></div></div><img class="bgc" src="${COURSE[l][w]}" alt="">`,
 E7i:(t,l,w)=>`<img class="bgc full" src="${COURSE[l][w]}" alt=""><div class="scr"></div><div class="sh"><i class="gp"></i><div class="shp">${PANDA.point}</div><h3>${t.e7h}</h3><ol><li><b class="n">1</b><span>${t.s1}</span></li><li><b class="n">2</b><span>${t.s2}</span></li></ol>${cta(t.ok)}</div>`,
 E8:t=>ask(t,t.e8,t.n8), E9:t=>ask(t,t.e9,t.n9), E10:t=>ask(t,t.e10,t.n10), E11:t=>ask(t,t.e11,t.n11),
 E12:(t,l,w)=>`<img class="bgc full" src="${COURSE[l][w]}" alt=""><div class="scr"></div><div class="sh"><i class="gp"></i><div class="shp">${PANDA.wave}</div><h3>${t.e12}</h3><p>${t.e12b}</p>${cta(t.en)}<div class="txt">${t.e12n}</div></div>`,
 E13:t=>`${bar()}<div class="hd"><span class="bk">${BACK}</span><b>${t.set}</b></div><div class="rows">${t.rows.map((r,i)=>`<div class="rw"><span>${r}</span><em>${t.vals[i]} ›</em></div>`).join("")}</div><h5>${t.wid}</h5><div class="card"><span class="nw">${t.neu}</span><div class="cp">${wd(18,15)}</div><div><b>${t.e13}</b><p>${t.e13b}</p><i>${t.e13a}</i></div></div>`,
 E14:t=>look(t,t.e14,1,5,OPEN,cta(t.cont)),
 E14x:t=>look(t,t.e14b,7,4,[4,5,6,7],`<div class="hint">${t.seeIt}</div>${cta(t.add)}<div class="txt">${t.no}</div>`),
 E15:t=>`${bar()}<div class="hd"><span class="bk">${BACK}</span><b>${t.e15}</b></div><div class="cn">${t.cnt}</div>${grid(t)}<div class="foot stick">${cta(t.add)}</div>`,
 E15x:t=>`${bar()}<div class="hd"><span class="bk">${BACK}</span><b>${t.e15}</b></div><div class="cn">${t.cnt}</div>${grid(t)}<div class="scr"></div><div class="pv"><div class="wd">${sc(1)}</div><b>${t.e14[0]}</b><p>${t.got}</p>${cta(t.close)}</div>` };
const H = {390:844,320:640,430:932};
function R(id, lang, w, still) { return `<div class="ph ${id}${still?" still":""}" data-id="${id}" style="width:${w}px;height:${H[w]}px">${SCREEN[id](T[lang], lang, w)}</div>`; }
