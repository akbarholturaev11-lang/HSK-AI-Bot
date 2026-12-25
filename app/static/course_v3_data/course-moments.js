/* HSK AI — once-only full-screen moments (ALR-15/16/16b/17/18/19).
 *
 * The server decides (app/services/course_moments.py); this module draws the
 * decision for the Telegram Mini App and the iPhone PWA, which share
 * course-v3.html. Owner direction 2026-12-15: the screens match Duolingo's
 * streak ignition and streak-goal screens one to one, except the bottom
 * button, which keeps the brand colour; the panda is the speaker; copy is
 * short, typed out letter by letter, and the panda moves smoothly into place.
 *
 * Rules: never before a lesson; at most one moment, drawn on the existing
 * result stage (#levelup, back navigation blocked like any reward); shown once
 * (the server forgets it after the "shown" report and this page remembers
 * handled keys for the session); every number is real (goal XP comes from the
 * server, which credits it when the streak reaches the goal).
 */
(function (root) {
  "use strict";

  /* The first four are everybody's; the rest belongs to the streak journey (course-streak.js). */
  var GOALS = [7, 14, 30, 50, 75, 100, 150, 200, 250, 300, 365];
  var SWIPE_PX = 56;
  var TYPE_MS = 42;
  var KEY = /^ignite:(\d{4})-(\d{2})-(\d{2})$/;
  var STORE = "hsk_moments_handled_v2:";
  var YEAR_KEY = /^year:(\d{4})$/;
  /* ALR-20/30: the month's recap, offered by the server on the course home. */
  var RECAP_KEY = /^month:\d{4}-\d{2}$/;
  /* ALR-18: goal reached and a new record, decided by the award like the ignition. */
  var MILESTONE_KEY = /^(goal-reached|record):\d{4}-\d{2}-\d{2}:\d{1,4}$/;
  /* ALR-05: a freeze kept the streak; decided by the award like the ignition. */
  var FREEZE_KEY = /^freeze-used:\d{4}-\d{2}-\d{2}$/;
  var ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
  var CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;

  var COPY = {
    uz: {
      swipe: "Yuqoriga suring", day: "kun ketma-ket!", tomorrow: "Ertagacha!", share: "Ulashish",
      first: "Kuniga bitta dars yetadi!", restart: "Yana boshladik!", comeback: "Qaytganingiz yaxshi!",
      pick: "Keling, seriyaga maqsad qo'yamiz — hammasi jiddiy bo'lsin!", goalIs: "Seriyangiz <em>{n} barobar</em> uzayadi!", days: "{n} kun", cta: "Maqsadga!",
      later: "Keyinroq", error: "Saqlanmadi, qayta bosing",
      shareText: "Xitoy tili: seriyam boshlandi! 🔥",
      back: "Qaytaman!", shareDay: "Xitoy tili: {n} {label} 🔥",
      d2: "Qaytishingizni bilardim! Ertaga ham kutaman.",
      d3: "Zo'r ketyapsiz! Ertaga ham shunday.", d0: "Olov kuchayyapti!",
      d1: "Har kuni bir qadam — ana natija!", d2b: "Sizdan faxrlanaman!",
      reached: "Maqsadga yetdingiz!", nextGoal: "Keyingi maqsad", record: "Yangi rekord: {n} kun!",
      freezeUsed: "Muzlatish seriyangizni saqlab qoldi!", freezeEarned: "+1 muzlatish",
      repairLine: "{n} kunlik seriyangiz uzildi. Pro bilan uni oyiga bir marta tiklash mumkin.",
      repair: "Tiklash", repaired: "Seriya qaytdi! Davom etamiz.",
      /* ALR-30: the year in review and the month's recap as story cards.
         [..] marks the highlighted figure; {p} is the period ("Bu yil", "Noyabrda"). */
      story: {
        close: "Yopish", share: "Ulashish",
        intro: { year: "Yilingizni ko'rib chiqamiz!", month: "Oyingizni ko'rib chiqamiz!" },
        p: { year: "Bu yil", month: "{monthIn}" },
        line: {
          days: "{p} [{n} kun] o'qidingiz.", lessons: "{p} [{n} ta dars] o'tdingiz.",
          xp: "{p} [{n} XP] to'pladingiz.", words: "{p} [{n} ta yangi so'z] o'rgandingiz.",
          streak: "Eng uzun seriya — [{n} kun].", level: "Hozir siz [{level}] darajasidasiz.",
          persona: "Bu yilgi unvoningiz"
        },
        quip: { days: "Qadamma-qadam.", lessons: "Zo'r natija!", xp: "Saxiy hosil!",
          words: "Lug'atingiz o'smoqda.", streak: "Keyingisi — undan ham uzun?", level: "Davom etamiz!" },
        reveal: "Moment keldi. Natijani ochamizmi?",
        summary: { year: "Yilingizni ulashing!", month: "Oyingizni ulashing!" },
        persona: { lessons: "Dars ustasi", practice: "Mashq chempioni", voice: "Nutq ustasi", streak: "Olov qo'riqchisi" },
        tile: { days: "kun", lessons: "dars", xp: "XP", words: "yangi so'z", streak: "eng uzun seriya" },
        shareLine: {
          days: "{p} {n} kun xitoy tilini o'qidim!", lessons: "{p} {n} ta dars o'tdim!",
          xp: "{p} {n} XP to'pladim!", words: "{p} {n} ta xitoycha so'z o'rgandim!",
          streak: "Eng uzun seriyam — {n} kun!", level: "Mening darajam — {level}!",
          persona: "Men — {persona}!"
        },
        tag: { year: "{year}-yil yakuni", month: "{month} yakuni" },
        brand: "HSK AI — xitoy tili o'z tilingizda", save: "Rasmni bosib turib saqlang",
        months: ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"],
        monthsIn: ["Yanvarda", "Fevralda", "Martda", "Aprelda", "Mayda", "Iyunda", "Iyulda", "Avgustda", "Sentabrda", "Oktabrda", "Noyabrda", "Dekabrda"]
      },
      /* ALR-21: a new HSK level and today's goal. */
      levelUp: "{level} ochildi!", levelCta: "Davom etish", goalBeat: "Bugungi maqsad bajarildi!"
    },
    ru: {
      swipe: "Смахните вверх", day: "день в ударе!", tomorrow: "До завтра!", share: "Поделиться",
      first: "Хватит одного урока в день!", restart: "Снова в деле!", comeback: "С возвращением!",
      pick: "Давайте поставим цель для ударного режима, чтобы всё было серьёзно!", goalIs: "Ваш ударный режим вырастет <em>в {n} раз</em>!", days: "{n} дней", cta: "К цели!",
      later: "Позже", error: "Не сохранилось, нажмите ещё раз",
      shareText: "Китайский: моя серия началась! 🔥",
      back: "Я вернусь!", shareDay: "Китайский: {n} {label} 🔥",
      d2: "Я знал, что вы вернётесь! Жду вас и завтра.",
      d3: "Отличный темп! Завтра так же.", d0: "Огонь разгорается!",
      d1: "Шаг за шагом — вот результат!", d2b: "Горжусь вами!",
      reached: "Цель достигнута!", nextGoal: "Следующая цель", record: "Новый рекорд: {n} дн.!",
      freezeUsed: "Заморозка спасла ваш ударный режим!", freezeEarned: "+1 заморозка",
      repairLine: "Ваш ударный режим ({n} дн.) прервался. С Pro его можно вернуть раз в месяц.",
      repair: "Вернуть", repaired: "Ударный режим вернулся! Продолжаем.",
      story: {
        close: "Закрыть", share: "Поделиться",
        intro: { year: "Посмотрим ваш год!", month: "Посмотрим ваш месяц!" },
        p: { year: "В этом году", month: "В {monthIn}" },
        line: {
          days: ["{p} вы занимались [{n} день].", "{p} вы занимались [{n} дня].", "{p} вы занимались [{n} дней]."],
          lessons: ["{p} вы прошли [{n} урок].", "{p} вы прошли [{n} урока].", "{p} вы прошли [{n} уроков]."],
          xp: "{p} вы набрали [{n} XP].",
          words: ["{p} вы выучили [{n} новое слово].", "{p} вы выучили [{n} новых слова].", "{p} вы выучили [{n} новых слов]."],
          streak: ["Самая длинная серия — [{n} день].", "Самая длинная серия — [{n} дня].", "Самая длинная серия — [{n} дней]."],
          level: "Сейчас ваш уровень — [{level}].", persona: "Ваше звание года"
        },
        quip: { days: "Шаг за шагом.", lessons: "Отличный результат!", xp: "Щедрый урожай!",
          words: "Словарь растёт.", streak: "Следующая — ещё длиннее?", level: "Продолжаем!" },
        reveal: "Момент настал. Откроем итог?",
        summary: { year: "Поделитесь итогами года!", month: "Поделитесь итогами месяца!" },
        persona: { lessons: "Мастер уроков", practice: "Чемпион практики", voice: "Мастер речи", streak: "Хранитель огня" },
        tile: { days: ["день", "дня", "дней"], lessons: ["урок", "урока", "уроков"], xp: "XP",
          words: ["новое слово", "новых слова", "новых слов"], streak: "самая длинная серия" },
        shareLine: {
          days: ["{p}: {n} день китайского!", "{p}: {n} дня китайского!", "{p}: {n} дней китайского!"],
          lessons: ["{p}: {n} урок китайского!", "{p}: {n} урока китайского!", "{p}: {n} уроков китайского!"],
          xp: "{p}: {n} XP в китайском!",
          words: ["{p}: {n} новое слово на китайском!", "{p}: {n} новых слова на китайском!", "{p}: {n} новых слов на китайском!"],
          streak: ["Моя самая длинная серия — {n} день!", "Моя самая длинная серия — {n} дня!", "Моя самая длинная серия — {n} дней!"],
          level: "Мой уровень — {level}!", persona: "Я — {persona}!"
        },
        tag: { year: "Итоги {year} года", month: "Итоги {monthGen}" },
        brand: "HSK AI — китайский на вашем языке", save: "Нажмите и удерживайте, чтобы сохранить",
        months: ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
        monthsIn: ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"],
        monthsGen: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
      },
      levelUp: "Открыт {level}!", levelCta: "Продолжить", goalBeat: "Цель на сегодня выполнена!"
    },
    tj: {
      swipe: "Ба боло кашед", day: "рӯз пайдарпай!", tomorrow: "То фардо!", share: "Мубодила",
      first: "Рӯзе як дарс кифоя!", restart: "Боз сар кардем!", comeback: "Хуш омадед!",
      pick: "Биёед барои силсила мақсад гузорем, то ҳамааш ҷиддӣ бошад!", goalIs: "Силсилаи шумо <em>{n} баробар</em> дароз мешавад!", days: "{n} рӯз", cta: "Ба сӯи мақсад!",
      later: "Баъдтар", error: "Захира нашуд, боз пахш кунед",
      shareText: "Забони чинӣ: силсилаи ман оғоз шуд! 🔥",
      back: "Бармегардам!", shareDay: "Забони чинӣ: {n} {label} 🔥",
      d2: "Медонистам, ки бармегардед! Фардо ҳам интизорам.",
      d3: "Олӣ меравед! Фардо ҳам ҳамин тавр.", d0: "Оташ қавитар мешавад!",
      d1: "Ҳар рӯз як қадам — ана натиҷа!", d2b: "Аз шумо фахр мекунам!",
      reached: "Ба мақсад расидед!", nextGoal: "Мақсади навбатӣ", record: "Рекорди нав: {n} рӯз!",
      freezeUsed: "Яхкунӣ силсилаи шуморо наҷот дод!", freezeEarned: "+1 яхкунӣ",
      repairLine: "Силсилаи {n}-рӯзаи шумо қатъ шуд. Бо Pro онро моҳе як бор барқарор кардан мумкин.",
      repair: "Барқарор кардан", repaired: "Силсила барқарор шуд! Идома медиҳем.",
      story: {
        close: "Пӯшидан", share: "Мубодила",
        intro: { year: "Соли шуморо мебинем!", month: "Моҳи шуморо мебинем!" },
        p: { year: "Имсол", month: "Дар {monthIn}" },
        line: {
          days: "{p} [{n} рӯз] хондед.", lessons: "{p} [{n} дарс] гузаштед.",
          xp: "{p} [{n} XP] ҷамъ кардед.", words: "{p} [{n} калимаи нав] омӯхтед.",
          streak: "Силсилаи дарозтарин — [{n} рӯз].", level: "Ҳоло сатҳи шумо — [{level}].",
          persona: "Унвони шумо дар ин сол"
        },
        quip: { days: "Қадам ба қадам.", lessons: "Натиҷаи олӣ!", xp: "Ҳосили бой!",
          words: "Луғататон меафзояд.", streak: "Навбатӣ — боз ҳам дарозтар?", level: "Идома медиҳем!" },
        reveal: "Лаҳза расид. Натиҷаро мекушоем?",
        summary: { year: "Натиҷаи солро мубодила кунед!", month: "Натиҷаи моҳро мубодила кунед!" },
        persona: { lessons: "Устоди дарсҳо", practice: "Қаҳрамони машқ", voice: "Устоди нутқ", streak: "Посбони оташ" },
        tile: { days: "рӯз", lessons: "дарс", xp: "XP", words: "калимаи нав", streak: "силсилаи дарозтарин" },
        shareLine: {
          days: "{p} {n} рӯз забони чинӣ хондам!", lessons: "{p} {n} дарс гузаштам!",
          xp: "{p} {n} XP ҷамъ кардам!", words: "{p} {n} калимаи чинӣ омӯхтам!",
          streak: "Силсилаи дарозтаринам — {n} рӯз!", level: "Сатҳи ман — {level}!",
          persona: "Ман — {persona}!"
        },
        tag: { year: "Натиҷаҳои соли {year}", month: "Натиҷаҳои {monthIn}" },
        brand: "HSK AI — забони чинӣ бо забони худатон", save: "Барои захира расмро пахш карда нигоҳ доред",
        months: ["Январ", "Феврал", "Март", "Апрел", "Май", "Июн", "Июл", "Август", "Сентябр", "Октябр", "Ноябр", "Декабр"],
        monthsIn: ["январ", "феврал", "март", "апрел", "май", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр"]
      },
      levelUp: "{level} кушода шуд!", levelCta: "Идома", goalBeat: "Мақсади имрӯза иҷро шуд!"
    }
  };

  /* Duolingo dark-mode palette; only .lu-cta keeps the brand cinnabar. */
  var CSS = [
    ".levelup.mo-mode{background:#131F24}.levelup.mo-mode::before{background:linear-gradient(#C8202F,rgba(200,32,47,0) 46%);opacity:var(--mo-heat,0);transition:opacity .5s}.levelup.mo-mode .lu-panda{display:none}",
    ".levelup.mo-mode .lu-cta{text-transform:uppercase;letter-spacing:.06em;font-weight:800;border-radius:16px;box-shadow:0 4px 0 #A8332C;transition:opacity .3s,background .2s,box-shadow .2s,color .2s}",
    ".levelup.mo-mode .lu-cta:active{transform:translateY(2px);box-shadow:0 2px 0 #A8332C}",
    ".levelup.mo-mode .lu-cta:disabled{background:#37464F;color:#52656D;box-shadow:none;opacity:1}",
    ".levelup.mo-mode.mo-nocta .lu-cta{visibility:hidden}",
    /* Keep the goal's footer in the WebView; only the choice body may scroll. */
    ".levelup.mo-mode .lu-stage:has(.mo-goal){min-height:0}.levelup.mo-mode .lu-stage:has(.mo-goal)+.lu-cta{flex-shrink:0}",
    ".levelup.mo-mode.mo-share .lu-cta{margin-left:84px}",
    "#mo-share{position:absolute;left:16px;bottom:calc(16px + var(--safe-b,0px));width:56px;height:52px;border:2px solid #37464F;border-bottom-width:4px;border-radius:16px;background:transparent;color:#AFB8C1;display:flex;align-items:center;justify-content:center;z-index:3;animation:moUp .4s both}",
    ".mo{position:relative;flex:1;width:100%;display:flex;flex-direction:column;align-items:center;padding:18px 20px 0;color:#F1F7FB;-webkit-user-select:none;user-select:none;touch-action:none;overflow:hidden}",
    ".mo-say{width:100%;max-width:350px;min-height:64px;position:relative;opacity:0;transform:scale(.85);transform-origin:50% 100%;transition:opacity .3s,transform .45s cubic-bezier(.2,1.5,.4,1)}",
    ".mo-say.in{opacity:1;transform:none}",
    ".mo-bubble{position:relative;border:2px solid #37464F;border-radius:16px;padding:12px 16px;font-size:16px;line-height:1.4;text-align:left;background:#131F24;min-height:48px}",
    ".mo-bubble::after{content:'';position:absolute;left:62%;bottom:-9px;width:14px;height:14px;background:#131F24;border-right:2px solid #37464F;border-bottom:2px solid #37464F;transform:rotate(45deg)}",
    ".mo-hero{position:relative;width:210px;height:196px;margin-top:14px;transform:translateY(130px);transition:transform .7s cubic-bezier(.3,1.2,.5,1)}",
    ".mo.lit .mo-hero{transform:none}",
    ".mo-flame{position:absolute;left:50%;bottom:6px;width:150px;height:168px;margin-left:-75px}",
    ".mo-flame svg{width:100%;height:100%;display:block;overflow:visible}",
    ".mo-dark .mo-core{animation:moEmber 1.6s ease-in-out infinite;transform-origin:50% 80%}",
    ".mo-halo{position:absolute;left:50%;top:58%;width:120px;height:120px;margin:-60px;border-radius:50%;background:radial-gradient(closest-side,rgba(255,200,0,.42),rgba(255,200,0,0));animation:moHalo 1.6s ease-in-out infinite}",
    ".mo-lit{opacity:0;transform:scale(.3);transform-origin:50% 92%}",
    ".mo.lit .mo-lit{animation:moPop .7s cubic-bezier(.2,1.5,.4,1) forwards}",
    ".mo.lit .mo-dark,.mo.lit .mo-halo{opacity:0;transition:opacity .25s}",
    ".mo-spark{position:absolute;left:50%;bottom:-140px;width:12px;height:56px;margin-left:-6px;border-radius:8px;background:linear-gradient(#FFF3B0,#FFC800 55%,rgba(255,150,0,0));opacity:0;pointer-events:none}",
    ".mo.firing .mo-spark{animation:moSpark .38s cubic-bezier(.4,0,.2,1) forwards}",
    ".mo-pd{position:absolute;right:-8px;bottom:-4px;width:112px;height:118px;opacity:0;transform:translate(46px,40px) scale(.45) rotate(-10deg)}",
    ".mo-pd svg{width:100%;height:100%;display:block}",
    ".mo-pd.in{animation:moArrive .75s cubic-bezier(.2,1.4,.4,1) forwards}",
    ".mo-poof{position:absolute;right:6px;bottom:10px;width:100px;height:100px;pointer-events:none}",
    ".mo-poof i{position:absolute;border-radius:50%;background:#fff;opacity:0}",
    ".mo-poof.go i{animation:moPoof .6s ease-out forwards}",
    ".mo-hint{margin-top:215px;font-size:19px;font-weight:800;text-align:center;color:#F1F7FB;transition:opacity .2s}",
    ".mo-chev{margin-top:10px;color:#FFC800;animation:moChev 1.3s ease-in-out infinite}",
    ".mo.lit .mo-hint,.mo.lit .mo-chev{opacity:0;display:none}",
    ".mo-count{height:84px;overflow:hidden;font-size:80px;font-weight:900;line-height:84px;color:#FF9600;opacity:0;margin-top:6px}",
    ".mo.lit .mo-count{opacity:1;transition:opacity .2s .25s}",
    ".mo-count i{display:block;font-style:normal;text-align:center}",
    ".mo-count i:first-child{color:#52656D}",
    ".mo-count.roll i{transform:translateY(-84px);transition:transform .55s cubic-bezier(.2,1.4,.4,1)}",
    ".mo-label{font-size:22px;font-weight:800;color:#FF9600;opacity:0;transform:translateY(8px);transition:opacity .35s,transform .35s}",
    ".mo-label.in{opacity:1;transform:none}",
    ".mo-xp{font-size:34px;font-weight:900;color:#FFC800;opacity:0;transform:scale(.6);transition:opacity .3s,transform .35s cubic-bezier(.2,1.4,.4,1)}",
    ".mo-xp.in{opacity:1;transform:none}",
    ".mo-xp.mo-ice{font-size:24px;color:#84D8FF;margin-top:4px}",
    ".mo-dot.ice{background:#1CB0F6}.mo-dot.ice svg{opacity:1}",
    ".mo-repair .mo-hero{transform:none}.mo-repair .mo-count{opacity:1}.mo-repair .mo-hint,.mo-repair .mo-chev{display:none}",
    ".mo-repair .mo-week{opacity:1}.mo-repair .mo-later{display:inline-block;margin-top:8px}",
    ".mo-week{display:flex;gap:8px;justify-content:center;margin-top:26px;opacity:0;transition:opacity .35s}",
    ".mo-week.in{opacity:1}",
    ".mo-wd{display:flex;flex-direction:column;align-items:center;gap:6px;font-size:13px;font-weight:700;color:#52656D}",
    ".mo-wd.tod{color:#FF9600}",
    ".mo-dot{width:34px;height:34px;border-radius:50%;background:#37464F;display:flex;align-items:center;justify-content:center}",
    ".mo-dot.on{background:#FF9600}.mo-dot svg{opacity:0}.mo-dot.on svg{opacity:1}",
    ".mo-dot.pop{animation:moDot .5s cubic-bezier(.2,1.6,.4,1)}",
    ".mo-goal{min-height:0;padding-top:10px;touch-action:pan-y;overflow-y:auto}",
    ".mo-goal>*{flex-shrink:0}",
    ".mo-title{position:relative;font-size:26px;line-height:1.22;font-weight:800;text-align:center;max-width:350px;min-height:96px;margin:0;display:flex;align-items:center;justify-content:center;color:#F1F7FB}",
    ".mo-title em{font-style:normal;color:#FF4B4B}",
    ".mo-fire{position:relative;width:300px;height:220px;margin:8px 0 18px}",
    ".mo-fire .mo-f{position:absolute;bottom:0;transition:transform .55s cubic-bezier(.2,1.5,.4,1)}",
    ".mo-fire .mo-f svg{width:100%;height:100%;display:block;overflow:visible}",
    ".mo-fire .ghost{left:50%;width:236px;height:212px;margin-left:-118px;opacity:.22}",
    ".mo-fire .mid{left:50%;width:150px;height:170px;margin-left:-75px;transform-origin:50% 100%}",
    ".mo-fire .side.l{left:10px;width:70px;height:80px;bottom:14px}",
    ".mo-fire .side.r{right:10px;width:70px;height:80px;bottom:14px}",
    ".mo-ember-fall{position:absolute;top:0;width:7px;height:18px;border-radius:5px;opacity:0;animation:moFall 2.4s linear infinite}",
    ".mo-list{position:relative;width:100%;max-width:360px;display:flex;flex-direction:column;gap:12px}",
    ".mo-opt{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;padding:17px 20px;border-radius:16px;border:2px solid #37464F;border-bottom-width:4px;background:transparent;color:#F1F7FB;font-family:inherit;font-size:18px;font-weight:800;text-align:left;cursor:pointer;transition:border-color .15s,background .15s,color .15s}",
    ".mo-opt small{font-size:16px;font-weight:500;color:#DCE6EC}",
    ".mo-opt[aria-checked=true]{border-color:#3F8EC0;background:#1B2B33;color:#49C0F8}",
    ".mo-opt[aria-checked=true] small{color:#49C0F8}",
    ".mo-opt:disabled{opacity:.6}",
    /* ALR-31: tomorrow's study time on the first-day screen, and the choice. */
    "#mo-time{flex-shrink:0;align-self:center;position:relative;z-index:2;display:inline-flex;align-items:center;gap:7px;min-height:44px;margin:0 0 8px;padding:0 18px;border:0;background:none;color:#AFB8C1;font-family:inherit;font-size:15px;font-weight:700}",
    ".mo-nocta #mo-time{visibility:hidden}",
    "#mo-ts{position:absolute;inset:0;z-index:6;display:flex;align-items:flex-end;background:rgba(0,0,0,.55);animation:moFade .2s both}",
    "#mo-ts .mo-ts-box{width:100%;max-height:calc(100% - var(--safe-t,0px) - 12px);overflow-y:auto;box-sizing:border-box;padding:22px 20px calc(14px + var(--safe-b,0px));border-radius:24px 24px 0 0;background:#131F24;animation:moRise .28s cubic-bezier(.2,.9,.3,1) both}",
    "#mo-ts h2{margin:0 0 16px;font-size:23px;line-height:1.25;font-weight:800;text-align:center;color:#F1F7FB}",
    "#mo-ts .st-list{display:flex;flex-direction:column;gap:12px;max-width:360px;margin:0 auto}#mo-ts .mo-opt{min-height:52px;padding:12px 18px;cursor:pointer}",
    "#mo-ts .mo-opt.on{border-color:#3F8EC0;background:#1B2B33;color:#49C0F8}#mo-ts .mo-opt.on small{color:#49C0F8}",
    "#mo-ts .st-own input{color-scheme:dark}#mo-ts .st-err{min-height:20px;margin-top:8px;font-size:14px;color:#FF7A7A;text-align:center}",
    "#mo-ts .st-save{display:block;width:100%;min-height:52px;margin-top:6px;border:0;border-radius:16px;background:#E04A40;color:#160C09;font-family:inherit;font-size:16px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;box-shadow:0 4px 0 #A8332C}",
    "#mo-ts .st-save:disabled{background:#37464F;color:#52656D;box-shadow:none}",
    "#mo-ts .st-auto{display:block;min-height:44px;margin:8px auto 0;padding:0 18px;border:0;background:none;color:#AFB8C1;font-family:inherit;font-size:15px;font-weight:700}",
    /* The kept time lands on the button; the clock beside it turns once. */
    ".mo-timed .lu-cta.mo-kept{animation:moKept .45s ease-out}#mo-time.kept path{transform-origin:12px 12px;animation:moClock .6s cubic-bezier(.3,.9,.4,1)}@keyframes moKept{0%{transform:scale(.94)}45%{transform:scale(1.05)}100%{transform:none}}@keyframes moClock{0%{transform:rotate(0)}100%{transform:rotate(360deg)}}",
    ".levelup.mo-timed .lu-stage{min-height:0}.levelup.mo-mode.mo-timed .lu-cta{padding-left:8px;padding-right:8px;white-space:nowrap}",
    "@media (max-width:359px){.mo-week{gap:4px}.levelup.mo-mode.mo-timed .lu-cta{font-size:15px;letter-spacing:.02em}}",
    /* A small phone or a short WebView: the flame gives its room to the button. */
    "@media (max-height:640px){.mo-timed .mo{padding-top:8px}.mo-timed .mo.lit .mo-hero{margin-top:4px;margin-bottom:-60px;transform:scale(.7);transform-origin:50% 0}.mo-timed .mo-week{margin-top:12px}#mo-ts .mo-ts-box{padding-top:16px}#mo-ts h2{margin-bottom:12px;font-size:21px}#mo-ts .st-list{gap:8px}#mo-ts .mo-opt{min-height:48px;padding:8px 18px}}",
    "@keyframes moFade{0%{opacity:0}100%{opacity:1}}@keyframes moRise{0%{transform:translateY(60px)}100%{transform:none}}",
    ".mo-err{min-height:20px;margin-top:10px;font-size:14px;color:#FF7A7A;text-align:center}",
    ".mo-later{display:none;margin-top:2px;padding:8px 16px;border:0;background:none;color:#AFB8C1;font-family:inherit;font-size:15px;font-weight:700}",
    ".mo-goal.failed .mo-later,.mo-goal.mo-next .mo-later{display:inline-block}",
    ".mo-goal.done .mid{animation:moBurst .7s cubic-bezier(.2,1.5,.4,1)}",
    "@keyframes moEmber{0%,100%{opacity:.75;transform:scale(.92)}50%{opacity:1;transform:scale(1.06)}}",
    "@keyframes moHalo{0%,100%{opacity:.6;transform:scale(.9)}50%{opacity:1;transform:scale(1.1)}}",
    "@keyframes moPop{0%{opacity:0;transform:scale(.3)}60%{opacity:1;transform:scale(1.12)}100%{opacity:1;transform:scale(1)}}",
    "@keyframes moSpark{0%{opacity:0;transform:translateY(0)}20%{opacity:1}100%{opacity:0;transform:translateY(-200px) scaleY(.5)}}",
    "@keyframes moArrive{0%{opacity:0;transform:translate(46px,40px) scale(.45) rotate(-10deg)}60%{opacity:1;transform:translate(-4px,-10px) scale(1.06) rotate(4deg)}80%{transform:translate(2px,2px) scale(.97) rotate(-2deg)}100%{opacity:1;transform:none}}",
    "@keyframes moPoof{0%{opacity:.95;transform:scale(.2)}100%{opacity:0;transform:scale(1.6)}}",
    "@keyframes moChev{0%,100%{transform:translateY(5px);opacity:.5}50%{transform:translateY(-5px);opacity:1}}",
    "@keyframes moUp{0%{opacity:0;transform:translateY(10px)}100%{opacity:1;transform:none}}",
    "@keyframes moDot{0%{transform:scale(.4)}100%{transform:scale(1)}}",
    "@keyframes moFall{0%{opacity:0;transform:translateY(-30px) rotate(-20deg)}15%{opacity:1}100%{opacity:0;transform:translateY(190px) rotate(25deg)}}",
    "@keyframes moBurst{0%{transform:scale(var(--mo-scale,1))}45%{transform:scale(calc(var(--mo-scale,1)*1.25))}100%{transform:scale(var(--mo-scale,1))}}",
    ".levelup.mo-mode.mo-yr-on{background:var(--mo-yr-bg,#131F24);transition:background .35s}",
    ".mo-yr{justify-content:flex-start;padding-top:12px}",
    ".mo-yr-top{display:flex;align-items:center;gap:10px;width:100%;max-width:380px}",
    ".mo-yr-bars{flex:1;display:flex;gap:4px}.mo-yr-bars i{flex:1;height:4px;border-radius:2px;background:rgba(255,255,255,.3)}.mo-yr-bars i.on{background:#fff}",
    ".mo-yr-page{font-size:13px;font-weight:800;color:rgba(255,255,255,.85);min-width:42px;text-align:right}",
    ".mo-yr-x{width:36px;height:36px;border:0;border-radius:50%;background:rgba(0,0,0,.18);color:#fff;font-size:22px;line-height:36px;padding:0;font-family:inherit}",
    ".mo-yr-big{margin-top:34px;font-size:72px;line-height:1.05;font-weight:900;color:#FFE16B;text-align:center;max-width:360px;word-break:break-word;animation:moPop .6s cubic-bezier(.2,1.5,.4,1) both}",
    ".mo-yr-big.word{font-size:40px;color:#fff}",
    ".mo-yr .mo-say{margin-top:22px}",
    ".mo-yr .mo-bubble{background:rgba(0,0,0,.22);border-color:rgba(255,255,255,.35)}",
    ".mo-yr .mo-bubble::after{background:#0000;border-color:rgba(255,255,255,.35)}",
    ".mo-yr-pd{width:150px;height:158px;margin-top:22px;animation:moArrive .75s cubic-bezier(.2,1.4,.4,1) both}",
    ".mo-yr-pd svg{width:100%;height:100%;display:block}",
    ".mo-yr .mo-hint{margin-top:18px}",
    ".mo-yr-tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px;width:100%;max-width:340px;margin-top:20px}",
    ".mo-yr-tile{border-radius:16px;background:rgba(255,255,255,.1);border:2px solid rgba(255,255,255,.18);padding:12px 10px;text-align:center}",
    ".mo-yr-tile b{display:block;font-size:28px;font-weight:900;color:#FFE16B}.mo-yr-tile span{font-size:14px;font-weight:700;color:#DCE6EC}",
    /* ALR-21: the level-up moment and the short daily goal beat. */
    ".mo-lv .mo-yr-big.word{margin-top:64px;font-size:44px;line-height:1.1}",
    ".mo-lv .mo-yr-pd{width:190px;height:200px;margin-top:30px}",
    "#mo-beat{position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 14px);z-index:10050;transform:translateX(-50%);display:flex;align-items:center;gap:10px;max-width:calc(100% - 32px);padding:10px 16px;border-radius:16px;background:#131F24;border:2px solid #37464F;color:#F1F7FB;font-weight:800;font-size:15px;box-shadow:0 6px 18px rgba(0,0,0,.28);animation:moUp .3s ease-out both}",
    "#mo-beat small{font-size:13px;font-weight:800;color:#FFC800;white-space:nowrap}",
    "@media (prefers-reduced-motion:reduce){.mo *,#mo-share,#mo-beat,#mo-ts,#mo-ts *,.lu-cta.mo-kept,#mo-time path,.mo-st *,.rcb{animation:none!important;transition:none!important}"
      /* the flame and the panda are revealed by an animation, so show them as it ends */
      + ".mo.lit .mo-lit,.mo-pd.in{opacity:1;transform:none}}",
    /* ALR-30: story cards — hybrid (colour and shine on top, white below), the
       canonical Panda centred on a pedestal, changed by a vertical swipe. */
    "#levelup.mo-st-on{background:#fff}#levelup.mo-st-on .lu-rays,#levelup.mo-st-on .lu-sky,#levelup.mo-st-on .lu-cine,#levelup.mo-st-on .lu-panda{display:none}",
    "#levelup.mo-st-on #lu-stage{position:absolute;inset:0;margin:0;padding:0;max-width:none;width:auto;overflow:hidden}",
    "#levelup.mo-st-on #lu-cta{display:none}",
    ".mo-st{position:absolute;inset:0;overflow:hidden;background:#fff;color:#211D17;-webkit-user-select:none;user-select:none;touch-action:none;font-family:inherit}",
    ".mo-st.in-up{animation:stIn .36s cubic-bezier(.2,.9,.3,1) both}.mo-st.in-down{animation:stBack .36s cubic-bezier(.2,.9,.3,1) both}",
    ".mo-st-hero{position:absolute;left:0;right:0;top:0;height:64%;background:linear-gradient(180deg,var(--st-top) 0%,var(--st-mid) 62%,#fff 100%);overflow:hidden}",
    ".mo-st-rays{position:absolute;left:50%;top:54%;width:200vmax;height:200vmax;margin:-100vmax 0 0 -100vmax;background:repeating-conic-gradient(from 4deg,rgba(255,255,255,.17) 0deg 11deg,rgba(255,255,255,0) 11deg 30deg);-webkit-mask:radial-gradient(circle,#000 0,#000 22%,transparent 46%);mask:radial-gradient(circle,#000 0,#000 22%,transparent 46%);animation:stRays 1.4s cubic-bezier(.2,.8,.3,1) both}",
    ".mo-st-glow{position:absolute;left:50%;top:54%;width:340px;height:340px;margin:-170px 0 0 -170px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.92) 0,rgba(255,255,255,.34) 48%,rgba(255,255,255,0) 70%);animation:stGlow 1s ease-out both}",
    ".mo-st-sp{position:absolute;width:20px;height:20px;background:#fff;clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%);animation:stSpark 1.6s ease-in-out .5s 2 both}",
    ".mo-st-sp.s1{left:16%;top:22%}.mo-st-sp.s2{left:80%;top:17%;width:15px;height:15px;animation-delay:.75s}.mo-st-sp.s3{left:85%;top:52%;width:11px;height:11px;animation-delay:.95s}.mo-st-sp.s4{left:12%;top:58%;width:12px;height:12px;background:#FFF2C4;animation-delay:.65s}",
    ".mo-st-ped{position:absolute;left:50%;bottom:4%;width:216px;height:52px;margin-left:-108px;border-radius:50%;background:var(--st-deep);animation:stPed .5s cubic-bezier(.2,1.2,.4,1) .1s both}",
    ".mo-st-ped::after{content:'';position:absolute;left:0;right:0;top:-6px;height:50px;border-radius:50%;background:var(--st-ped);box-shadow:inset 18px 6px 0 -8px rgba(255,255,255,.28)}",
    ".mo-st-pd{position:absolute;left:50%;bottom:calc(4% + 24px);width:min(232px,56vw);margin-left:calc(min(232px,56vw) / -2);aspect-ratio:100/110;transform-origin:50% 100%;animation:stPanda 1.14s cubic-bezier(.3,.7,.3,1) .12s both}",
    ".mo-st-pd svg{width:100%;height:100%;display:block;overflow:visible}.mo-st .pd-smile,.rcb .pd-smile{display:none}",
    ".mo-st-x{position:absolute;left:14px;top:calc(10px + var(--safe-t,0px));width:40px;height:40px;border:0;border-radius:50%;background:rgba(0,0,0,.16);color:#fff;font-size:26px;line-height:40px;padding:0;font-family:inherit;z-index:3}",
    ".mo-st-body{position:absolute;left:0;right:0;top:62%;padding:0 26px;text-align:center}",
    ".mo-st-big{font-size:clamp(44px,15vw,66px);line-height:1.04;font-weight:900;color:var(--st-ink);letter-spacing:-.01em;animation:stPop .55s cubic-bezier(.2,1.5,.4,1) .3s both}",
    ".mo-st-big.word{font-size:clamp(30px,9vw,40px)}",
    ".mo-st .mo-st-line{margin:10px auto 0;max-width:340px;font-size:21px;line-height:1.3;font-weight:600;color:#211D17;animation:stUp .42s ease-out .5s both}",
    ".mo-st .mo-st-line b{font-weight:800;color:var(--st-ink)}",
    ".mo-st .mo-st-quip{margin:10px auto 0;max-width:330px;font-size:17px;line-height:1.35;font-weight:500;color:#665D50;animation:stUp .42s ease-out .72s both}",
    ".mo-st-foot{position:absolute;left:0;right:0;bottom:calc(14px + var(--safe-b,0px));display:flex;flex-direction:column;align-items:center;gap:14px;padding:0 24px}",
    ".mo-st-share{display:inline-flex;align-items:center;gap:8px;height:44px;padding:0 22px;border:2px solid #E2DACB;border-bottom-width:4px;border-radius:14px;background:#fff;color:#2E86C1;font:inherit;font-size:14px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;animation:stUp .4s ease-out .85s both}",
    ".mo-st-main{width:100%;max-width:420px;height:52px;border:0;border-radius:16px;background:#E04A40;color:#160C09;font:inherit;font-size:16px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;box-shadow:0 4px 0 #B23530}",
    ".mo-st-next{display:inline-flex;align-items:center;gap:8px;border:0;background:transparent;color:#A89E8E;font:inherit;font-size:14px;font-weight:700;padding:4px 10px}",
    ".mo-st-next .arr{width:24px;height:24px;border-radius:50%;background:#A89E8E;display:inline-flex;align-items:center;justify-content:center;animation:moChev 1.6s ease-in-out infinite}",
    ".mo-st-hint{font-size:15px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#2E86C1}",
    ".mo-st[data-card=reveal]{background:var(--st-deep);color:#fff}.mo-st[data-card=reveal] .mo-st-hero{height:100%;background:linear-gradient(180deg,var(--st-top),var(--st-mid) 55%,var(--st-deep))}",
    ".mo-st[data-card=reveal] .mo-st-line{color:#fff;font-weight:800;font-size:23px}.mo-st[data-card=reveal] .mo-st-hint{color:#fff}",
    ".mo-st[data-card=share] .mo-st-hero{height:46%}.mo-st[data-card=share] .mo-st-pd,.mo-st[data-card=share] .mo-st-ped{display:none}",
    ".mo-st-title{position:absolute;left:24px;right:24px;top:calc(64px + var(--safe-t,0px));text-align:center;color:#fff;font-size:24px;line-height:1.2;font-weight:900;animation:stUp .4s ease-out .1s both}",
    ".mo-st-prevbox{position:absolute;left:0;right:0;top:calc(130px + var(--safe-t,0px));display:flex;justify-content:center}.mo-st-prev{height:min(56vh,470px);aspect-ratio:9/16;border-radius:20px;box-shadow:0 14px 34px rgba(33,29,23,.24);background:#fff;object-fit:cover;animation:stPop .5s cubic-bezier(.2,1.3,.4,1) .2s both}",
    ".mo-st-sheet{position:absolute;inset:0;z-index:5;background:rgba(23,19,16,.78);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:24px}",
    ".mo-st-sheet img{max-height:72vh;max-width:86vw;border-radius:18px}.mo-st .mo-st-sheet p{margin:0;max-width:none;color:#fff;font-size:15px;font-weight:600;text-align:center}",
    ".mo-st.calm,.mo-st.calm *{animation:none!important}",
    /* ALR-29 (owner 2026-12-15): every congratulation screen is hybrid, colour
       and shine on top, white below, the canonical Panda centred on a pedestal. */
    "#levelup.mo-hy-on{background:#fff;color:#211D17;padding-top:0}#levelup.mo-hy-on::before{display:none}",
    "#levelup.mo-hy-on .lu-rays,#levelup.mo-hy-on .lu-sky,#levelup.mo-hy-on .lu-cine,#levelup.mo-hy-on .lu-panda{display:none}",
    "#levelup.mo-hy-on #lu-stage{justify-content:flex-start;padding:0 0 10px;width:100%;overflow-x:hidden;overflow-y:auto;text-align:center}",
    "#levelup.mo-hy-on .lu-cta{font-weight:800;border-radius:16px;background:#E04A40;color:#fff;box-shadow:0 4px 0 #B23530}",
    "#levelup.mo-hy-on .lu-cta:active{transform:translateY(2px);box-shadow:0 2px 0 #B23530}",
    "#levelup.mo-hy-on .lu-cta:disabled{background:#EDE6DA;color:#B5AB9B;box-shadow:none;opacity:1}",
    "#levelup.mo-hy-on #mo-share{border-color:#E2DACB;color:#2E86C1;background:#fff}",
    ".mo-hy{position:relative;width:100%;display:flex;flex-direction:column;align-items:center;text-align:center;color:#211D17}",
    ".mo.mo-hy{flex:none;padding:0 0 8px;touch-action:pan-y;overflow:visible}",
    ".mo-hy-top{position:relative;align-self:stretch;height:min(46vh,370px);flex-shrink:0;margin-bottom:6px}",
    ".mo-hy-top .mo-st-hero{height:100%}.mo-hy-top .mo-st-glow{top:58%}.mo-hy-top .mo-st-rays{top:58%}",
    ".mo-hy-top .mo-st-pd{width:min(200px,50vw);margin-left:calc(min(200px,50vw) / -2)}",
    ".mo-hy .pd-smile{display:none}",
    ".mo-hy .mo-count{margin-top:0;height:74px;line-height:74px;font-size:70px;color:var(--st-ink)}",
    ".mo-hy .mo-count i:first-child{color:#D9D1C3}.mo-hy .mo-count.roll i{transform:translateY(-74px)}",
    ".mo-hy .mo-label{font-size:22px;color:#211D17}",
    ".mo-hy .mo-line{margin:6px 24px 0;max-width:330px;font-size:16px;line-height:1.4;font-weight:500;color:#665D50;opacity:0;transform:translateY(8px);transition:opacity .35s,transform .35s}",
    ".mo-hy .mo-line.in{opacity:1;transform:none}",
    ".mo-hy .mo-xp{font-size:30px;color:var(--st-ink)}.mo-hy .mo-xp.mo-ice{font-size:22px;color:#1D5F8C}",
    ".mo-hy .mo-week{margin-top:18px}.mo-hy .mo-wd{color:#A89E8E}.mo-hy .mo-wd.tod{color:var(--st-ink)}",
    ".mo-hy .mo-dot{background:#EDE6DA}.mo-hy .mo-dot.on{background:#FF9600}.mo-hy .mo-dot.ice{background:#1CB0F6}",
    ".mo-hy .mo-err{color:#C0392B}.mo-hy .mo-later{color:#8A8070}",
    ".mo-hy .mo-yr-big.word{margin-top:4px;font-size:clamp(30px,9vw,40px);line-height:1.12;color:var(--st-ink)}",
    "#levelup.mo-hy-on h2{margin:2px 24px 4px;font-size:26px;line-height:1.2;font-weight:800;color:#211D17}",
    "#levelup.mo-hy-on p{margin:0 auto 16px;padding:0 24px;max-width:330px;font-size:16px;line-height:1.4;color:#665D50}",
    "#levelup.mo-hy-on .lu-rewards{justify-content:center;flex-wrap:wrap;padding:0 16px}",
    "#levelup.mo-hy-on .lu-rw,#levelup.mo-hy-on .lu-rw.a-jade,#levelup.mo-hy-on .lu-rw.a-blue{background:var(--st-soft);border:0;border-radius:14px;min-width:84px;padding:11px 12px}",
    "#levelup.mo-hy-on .lu-rw b,#levelup.mo-hy-on .lu-rw.a-jade b,#levelup.mo-hy-on .lu-rw.a-blue b{font-size:20px;font-weight:800;color:var(--st-ink)}",
    "#levelup.mo-hy-on .lu-rw small{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--st-ink);opacity:.72}",
    "#levelup.mo-hy-on .chest-xp{font-size:42px;font-weight:900;color:var(--st-ink);opacity:1;transform:none;animation:stPop .55s cubic-bezier(.2,1.5,.4,1) .35s both}",
    ".mo-hy.calm *,.mo-hy.calm{animation:none!important;transition:none!important}",
    "@keyframes stIn{0%{opacity:0;transform:translateY(56px)}100%{opacity:1;transform:none}}",
    "@keyframes stBack{0%{opacity:0;transform:translateY(-56px)}100%{opacity:1;transform:none}}",
    "@keyframes stRays{0%{opacity:0;transform:scale(.45) rotate(-14deg)}45%{opacity:1;transform:scale(1.08) rotate(0)}100%{opacity:1;transform:scale(1) rotate(6deg)}}",
    "@keyframes stGlow{0%{opacity:0;transform:scale(.35)}55%{opacity:1;transform:scale(1.12)}100%{opacity:1;transform:scale(1)}}",
    "@keyframes stSpark{0%,100%{transform:scale(0) rotate(0)}50%{transform:scale(1) rotate(45deg)}}",
    "@keyframes stPed{0%{opacity:0;transform:translateY(18px) scaleX(.55)}100%{opacity:1;transform:none}}",
    "@keyframes stPanda{0%{opacity:0;transform:translateY(48px) scale(.92,.82)}16%{opacity:1;transform:translateY(8px) scale(1.07,.86)}40%{transform:translateY(-66px) scale(.95,1.07) rotate(-3deg)}66%{transform:translateY(0) scale(1.09,.89)}82%{transform:translateY(-6px) scale(.98,1.03)}100%{opacity:1;transform:none}}",
    "@keyframes stPop{0%{opacity:0;transform:scale(.6)}100%{opacity:1;transform:none}}",
    "@keyframes stUp{0%{opacity:0;transform:translateY(12px)}100%{opacity:1;transform:none}}",
    /* ALR-30: the course map badge of the year in review or the month's recap. */
    ".rcb-dock{position:sticky;top:calc(var(--safe-t,0px) + var(--rcb-top,12px));height:0;z-index:4}",
    ".rcb{position:absolute;left:8px;top:54px;width:64px;height:80px;border:0;padding:0;border-radius:18px;overflow:hidden;background:linear-gradient(180deg,#BCDCF1,#2E86C1);box-shadow:0 4px 0 #1F6596,0 8px 18px rgba(33,29,23,.22);animation:stPop .45s cubic-bezier(.2,1.4,.4,1) both}",
    ".rcb .rcb-pd{position:absolute;left:4px;right:4px;top:3px;height:60px}.rcb .rcb-pd svg{width:100%;height:100%;display:block}",
    ".rcb .rcb-lb{position:absolute;left:0;right:0;bottom:0;height:24px;background:#1F6596;color:#fff;font-size:13px;font-weight:900;line-height:24px;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:0 3px}",
  ].join("\n");

  /* One rounded flame with a left tongue, as on Duolingo's streak screens. */
  var BODY = "M50 108C27 108 12 92 12 70C12 55 19 43 26 33C28 30 32 31 33 34L36 42C39 29 46 18 55 9C57 7 60 7 62 9C76 24 88 44 88 70C88 92 73 108 50 108Z";
  var CORE = "M50 97C40 97 34 90 34 82C34 73 42 65 48 59C49 58 51 58 52 59C58 65 66 73 66 82C66 90 60 97 50 97Z";
  var FLAMES = {
    lit: ["#FFD93B", "#FFB800", "#FFF0B3"],
    dark: ["#2B3A42", "#25333A", "#FFC800"],
    ghost: ["#5A3A2E", "#3A2A25", "#5A3A2E"],
    left: ["#C45BFF", "#FF9A3C", "#F4C9A0"],
    right: ["#FF7A00", "#FF9600", "#FFC800"],
    7: ["#FFC800", "#FF9600", "#FFE99A"],
    14: ["#FF9F1A", "#FF6B2C", "#FFD19A"],
    30: ["#FF4B5C", "#FF8A00", "#FFB27A"],
    50: ["#E0408A", "#FF4B4B", "#FFB4C2"],
    75: ["#8E5BFF", "#E0408A", "#EBCBFF"],
    100: ["#3E9BFF", "#8E5BFF", "#D3E6FF"],
    150: ["#17C3B2", "#3E9BFF", "#CFF7F2"],
    200: ["#63D471", "#17B3A0", "#E2FBE4"],
    250: ["#FF5FA2", "#8E5BFF", "#FFD9EA"],
    300: ["#FFB020", "#E0408A", "#FFEBC2"],
    365: ["#FFE27A", "#FF9A1F", "#FFFFFF"]
  };
  var HEAT = { 7: 0.15, 14: 0.35, 30: 0.6, 50: 0.9 };
  var SCALE = { 7: 0.84, 14: 0.94, 30: 1.04, 50: 1.14 };
  var svgSeq = 0;

  var pending = null;
  var active = null;
  /* ALR-05: the award's «+1 freeze», shown once with that day's screen. */
  var earned = 0;

  function lang() {
    var value = typeof root.LANG === "string" ? root.LANG : "uz";
    return COPY[value] ? value : "uz";
  }
  function copy() { return COPY[lang()]; }
  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fill(text, values) {
    return String(text).replace(/\{(\w+)\}/g, function (_, k) { return values[k] == null ? "" : values[k]; });
  }
  function el(id) { return document.getElementById(id); }
  function calm() { try { return typeof root.fxOff === "function" && !!root.fxOff(); } catch (e) { return false; } }
  function haptic(kind) { try { if (typeof root.haptic === "function") root.haptic(kind); } catch (e) {} }
  /* The shared score (hsk-cues.js) once it is there; until then, and on pages without it, today's plain tones. */
  function cue(name, kind, seq) {
    if (root.HSKCues && typeof root.momentCue === "function") root.momentCue(name);
    else { haptic(kind); if (seq) beep(seq); }
  }
  function beep(seq) { try { if (typeof root.beep === "function") root.beep(seq); } catch (e) {} }
  function later(fn, ms) {
    var mine = active;
    if (calm()) { fn(); return; }
    setTimeout(function () { if (active && active === mine) fn(); }, ms);
  }

  /* A date or year is not a learner identity. Keep the old unscoped v1
     cache out of every account. localUserScope separates the PWA cookie
     owner and Telegram user; this is a UI cache, never authorization.
     Persist no raw id: use a tab-salted digest, or just memory without
     storage/Web Crypto. The server remains the source of truth. */
  var histories = Object.create(null);
  function ledger() {
    var scope = typeof root.localUserScope === "function" ? root.localUserScope() : "preview";
    if (histories[scope]) return histories[scope];
    var entry = histories[scope] = { keys: [], slot: null };
    if (!/^(pwa:)?[1-9][0-9]*$/.test(scope)) return entry;
    try {
      var storage = root.sessionStorage, crypto = root.crypto;
      if (!storage || !crypto || !crypto.subtle) return entry;
      var salt = storage.getItem(STORE + "salt");
      if (!salt) {
        salt = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
        storage.setItem(STORE + "salt", salt);
      }
      var bytes = new TextEncoder().encode(salt + ":" + scope);
      entry.ready = crypto.subtle.digest("SHA-256", bytes).then(function (hash) {
        entry.slot = STORE + Array.from(new Uint8Array(hash)).map(function (v) {
          return v.toString(16).padStart(2, "0");
        }).join("");
        var prior = JSON.parse(storage.getItem(entry.slot) || "[]");
        var early = entry.keys.length;
        if (Array.isArray(prior)) entry.keys = Array.from(new Set(prior.concat(entry.keys))).slice(-10);
        if (early) storage.setItem(entry.slot, JSON.stringify(entry.keys));
      }).catch(function () {});
    } catch (e) {}
    return entry;
  }
  function isHandled(key) { return ledger().keys.indexOf(key) >= 0; }
  function markHandled(key) {
    var entry = ledger();
    entry.keys = entry.keys.filter(function (k) { return k !== key; }).slice(-9);
    entry.keys.push(key);
    if (entry.slot) {
      try { root.sessionStorage.setItem(entry.slot, JSON.stringify(entry.keys)); } catch (e) {}
    }
  }

  function valid(moment) {
    return !!(moment && moment.kind === "ignite" && typeof moment.key === "string" && KEY.test(moment.key));
  }
  function validMilestone(moment) {
    return !!(moment && (moment.kind === "goal_reached" || moment.kind === "record")
      && typeof moment.key === "string" && MILESTONE_KEY.test(moment.key) && Number(moment.streak) > 0);
  }
  function validFreeze(moment) {
    return !!(moment && moment.kind === "freeze_used" && typeof moment.key === "string"
      && FREEZE_KEY.test(moment.key) && Number(moment.streak) > 0);
  }
  /* ALR-05: this week's days a freeze or a repair kept, from the server. */
  function iceDays(source) {
    var box = (source && source.streak_freezes) || (root.MAP && root.MAP.progress && root.MAP.progress.streak_freezes);
    var days = box && Array.isArray(box.days) ? box.days : [], out = {};
    days.forEach(function (d) { if (ISO_DAY.test(String(d))) out[d] = true; });
    return out;
  }
  function report(key, action, extra, card, bare) {
    if (typeof root.savePreferences !== "function") return Promise.resolve(null);
    if (bare) return root.savePreferences(bare);
    var body = { moment: { key: key, action: action } };
    if (card) body.moment.card = card;
    if (extra) for (var k in extra) body[k] = extra[k];
    return root.savePreferences(body);
  }

  function flameSvg(colors) {
    var id = "moG" + (++svgSeq);
    return '<svg viewBox="0 -4 100 118" aria-hidden="true"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1">'
      + '<stop offset="0" stop-color="' + colors[0] + '"/><stop offset="1" stop-color="' + colors[1] + '"/></linearGradient></defs>'
      + '<ellipse cx="50" cy="109" rx="30" ry="6" fill="rgba(0,0,0,.28)"/>'
      + '<path d="' + BODY + '" fill="url(#' + id + ')"/>'
      + '<path class="mo-core" d="' + CORE + '" fill="' + colors[2] + '"/></svg>';
  }
  function panda(mood) { return typeof root.pandaChar === "function" ? root.pandaChar(mood) : ""; }

  function ensureStyle() {
    if (document.getElementById("hsk-moments-css")) return;
    var style = document.createElement("style");
    style.id = "hsk-moments-css";
    style.textContent = CSS;
    document.head.appendChild(style);
  }

  function setCta(label, handler, disabled) {
    var cta = el("lu-cta");
    cta.removeAttribute("onclick");
    cta.onclick = function (event) { event.stopPropagation(); handler(); };
    cta.disabled = !!disabled;
    cta.textContent = label;
  }

  /* Letter by letter; the panda talks while it types, then settles. */
  function typeLine(node, text, done) {
    if (!node) return;
    if (calm()) { node.textContent = text; if (done) done(); return; }
    var i = 0, mine = active;
    node.textContent = "";
    (function next() {
      if (!node.isConnected || active !== mine) return;
      i += 1;
      node.textContent = text.slice(0, i);
      if (i < text.length) setTimeout(next, TYPE_MS);
      else if (done) done();
    })();
  }

  var ICE_SVG = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5"/></svg>';
  /* Real week: the server's local week and active dates when known. */
  function weekHtml(source) {
    var labels = ["1", "2", "3", "4", "5", "6", "7"], meta = null;
    try { if (typeof root.pl === "function") labels = root.pl().calDays || labels; } catch (e) {}
    try { if (typeof root.weekCalendarMeta === "function") meta = root.weekCalendarMeta(source); } catch (e) {}
    var today = meta ? meta.today : 0, ice = iceDays(source);
    return labels.map(function (label, i) {
      var on = !!(meta && meta.real && meta.active[meta.dates[i]] && i !== today);
      var frozen = !!(meta && meta.real && !on && i !== today && ice[meta.dates[i]]);
      return '<div class="mo-wd' + (i === today ? " tod" : "") + '"><span>' + esc(label) + "</span>"
        + '<div class="mo-dot' + (on ? " on" : "") + (frozen ? " ice" : "") + (i === today ? " today" : "") + '">'
        + (frozen ? ICE_SVG : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')
        + "</div></div>";
    }).join("");
  }

  function shareTarget() {
    var bot = root.MAP && root.MAP.bot_username;
    return /^[A-Za-z0-9_]{5,32}$/.test(String(bot || "")) ? "https://t.me/" + bot : root.location.origin;
  }
  function canShare() {
    var tg = root.Telegram && root.Telegram.WebApp;
    return !!(root.navigator.share || (tg && typeof tg.openTelegramLink === "function"));
  }
  function share() {
    var c = copy(), url = shareTarget(), tg = root.Telegram && root.Telegram.WebApp;
    var text = (active && active.shareText) || c.shareText;
    haptic("light");
    if (active && active.onShare) active.onShare();
    if (root.navigator.share) { root.navigator.share({ text: text, url: url }).catch(function () {}); return; }
    if (tg && tg.openTelegramLink) {
      tg.openTelegramLink("https://t.me/share/url?url=" + encodeURIComponent(url) + "&text=" + encodeURIComponent(text));
    }
  }
  function showShare(on) {
    var ov = el("levelup"), btn = el("mo-share");
    if (!on || !canShare()) { if (btn) btn.remove(); if (ov) ov.classList.remove("mo-share"); return; }
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.id = "mo-share";
      btn.innerHTML = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V4M7.5 8.5L12 4l4.5 4.5M5 13v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></svg>';
      btn.onclick = function (event) { event.stopPropagation(); share(); };
      ov.appendChild(btn);
    }
    btn.setAttribute("aria-label", copy().share);
    ov.classList.add("mo-share");
  }

  /* ALR-31: the first-day screen names tomorrow's study time when the server
     does not know the learner's time yet. The button keeps it softly (the habit
     replaces it later); a time picked in the sheet is fixed. */
  function message(key, fallback) { return typeof root.courseMessage === "function" ? root.courseMessage(key, fallback) : fallback; }
  function timeOffer(moment) {
    var offer = moment && moment.study_time;
    if (!offer || typeof offer !== "object" || typeof root.bindStudyTime !== "function") return null;
    if (!root.deviceZone() || !message("studyTime.cta", "")) return null;
    return { clock: CLOCK.test(String(offer.time || "")) ? offer.time : null, picked: false };
  }
  function tomorrowText() {
    var offer = active && active.offer;
    return offer && offer.clock ? message("studyTime.cta", "").replace("{time}", offer.clock) : copy().tomorrow;
  }
  function showTime(on) {
    var ov = el("levelup"), btn = el("mo-time"), sheet = el("mo-ts");
    on = !!(on && active && active.offer);
    if (sheet) sheet.remove();
    if (ov) ov.classList[on ? "add" : "remove"]("mo-timed");
    if (!on) { if (btn) btn.remove(); return; }
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.id = "mo-time";
      btn.onclick = function (event) { event.stopPropagation(); openTimeSheet(); };
      ov.insertBefore(btn, el("lu-cta"));
    }
    btn.innerHTML = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/></svg>'
      + "<span>" + esc(message("studyTime.other", "")) + "</span>";
  }
  function openTimeSheet() {
    var ov = el("levelup"), mine = active;
    if (!mine || !mine.offer || el("mo-ts")) return;
    haptic("light");
    var behind = Array.from(ov.children), sheet = document.createElement("div");
    sheet.id = "mo-ts";
    sheet.innerHTML = '<div class="mo-ts-box" role="dialog" aria-modal="true" aria-labelledby="mo-ts-h"><h2 id="mo-ts-h" tabindex="-1">'
      + esc(message("studyTime.title", "")) + "</h2>" + root.studyTimeRows("mo-opt")
      + '<div class="st-err" role="status"></div><button type="button" class="st-save">' + esc(message("studyTime.save", "")) + "</button>"
      + '<button type="button" class="st-auto">' + esc(message("studyTime.auto", "")) + "</button></div>";
    function close() {
      sheet.remove();
      behind.forEach(function (node) { node.inert = false; });
    }
    behind.forEach(function (node) { node.inert = true; });
    ov.appendChild(sheet);
    sheet.addEventListener("click", function (event) {
      event.stopPropagation();
      if (event.target === sheet) { close(); el("mo-time").focus({ preventScroll: true }); }
    });
    sheet.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { close(); el("mo-time").focus({ preventScroll: true }); }
    });
    root.bindStudyTime(sheet.firstChild, {
      place: "streak", error: copy().error,
      selected: mine.offer.picked && mine.offer.clock ? mine.offer.clock : root.nearestStudyTime(mine.offer.clock),
      saved: function (state) {
        close();
        if (active !== mine) return;
        mine.offer.picked = true;
        mine.offer.clock = state.mode === "fixed" ? state.time : null;
        el("lu-cta").textContent = tomorrowText();
        el("lu-cta").classList.add("mo-kept");
        el("mo-time").classList.add("kept");
        setTimeout(function () { ["lu-cta", "mo-time"].forEach(function (id) { if (el(id)) el(id).classList.remove("mo-kept", "kept"); }); }, 700);
        el("lu-cta").focus({ preventScroll: true });
      }
    });
    sheet.querySelector("h2").focus({ preventScroll: true });
  }
  /* The learner has already left the screen, so a lost request is sent once more
     for the same account; the server keeps a time only once. */
  function keepTime(clock) {
    if (typeof root.savePreferences !== "function") return;
    var scope = typeof root.localUserScope === "function" ? root.localUserScope() : "";
    var body = { study_time: { mode: "keep", time: clock, timezone: root.deviceZone(), place: "streak" } };
    root.savePreferences(body).then(function (j) {
      if (j) return;
      setTimeout(function () {
        if (typeof root.localUserScope !== "function" || root.localUserScope() === scope) root.savePreferences(body);
      }, 4000);
    });
  }
  function seeYou() {
    if (!active) return;
    var offer = active.offer;
    /* Its own request: a refused time must never cost the moment's report. */
    if (offer && offer.clock && !offer.picked) keepTime(offer.clock);
    if (active.moment.ask_goal) renderGoal();
    else finish("close");
  }

  function igniteHtml(c, from, to, label, lit) {
    return '<div class="mo' + (lit ? " lit" : "") + '">'
      + '<div class="mo-say"><div class="mo-bubble" aria-live="polite"></div></div>'
      + '<div class="mo-hero" role="button" tabindex="0" aria-label="' + esc(c.swipe) + '">'
      + '<div class="mo-halo"></div>'
      + '<div class="mo-flame mo-dark">' + flameSvg(FLAMES.dark) + "</div>"
      + '<div class="mo-flame mo-lit">' + flameSvg(FLAMES.lit) + "</div>"
      + '<div class="mo-spark"></div>'
      + '<div class="mo-poof">' + [[30, 40, 44], [58, 22, 38], [64, 58, 34], [18, 64, 30], [44, 70, 40]].map(function (p) {
        return '<i style="left:' + p[0] + 'px;top:' + p[1] + 'px;width:' + p[2] + 'px;height:' + p[2] + 'px"></i>';
      }).join("") + "</div>"
      + '<div class="mo-pd" aria-hidden="true"></div></div>'
      + '<div class="mo-hint">' + esc(c.swipe) + "</div>"
      + '<svg class="mo-chev" width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg>'
      + '<div class="mo-count"><i>' + esc(from) + "</i><i>" + esc(to) + "</i></div>"
      + '<div class="mo-label">' + esc(label) + "</div>"
      + '<div class="mo-week">' + weekHtml(active.source) + "</div>"
      + "</div>";
  }

  function render(moment, ctx) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    ensureStyle();
    markHandled(moment.key);
    pending = null;
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: false, goal: 0, saving: false, offer: timeOffer(moment) };
    report(moment.key, "shown");
    var c = copy();
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    hybridOn(false); /* the ignition keeps the dark Duolingo layout */
    stage.innerHTML = igniteHtml(c, 0, 1, c.day, false);
    stage.scrollTop = 0;
    setCta(tomorrowText(), function () {}, true);
    ov.classList.add("on");
    if (typeof root.loadCues === "function") root.loadCues(); // the first touch must already sound
    var hero = stage.querySelector(".mo-hero");
    bindSwipe(stage.querySelector(".mo"), hero);
    hero.addEventListener("click", ignite);
    hero.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); ignite(); }
    });
    try { hero.focus({ preventScroll: true }); } catch (e) {}
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }

  function bindSwipe(box, hero) {
    if (!box) return;
    var start = null;
    box.addEventListener("pointerdown", function (event) {
      if (active && !active.lit) start = event.clientY;
    });
    box.addEventListener("pointermove", function (event) {
      if (start == null || !hero) return;
      var dy = Math.max(-44, Math.min(0, event.clientY - start));
      hero.style.transform = "translateY(" + (130 + dy) + "px)";
    });
    function end(event) {
      if (start == null) return;
      var dy = event.clientY - start;
      start = null;
      if (hero) hero.style.transform = "";
      if (dy <= -SWIPE_PX) ignite();
    }
    box.addEventListener("pointerup", end);
    box.addEventListener("pointercancel", function () { start = null; if (hero) hero.style.transform = ""; });
  }

  function ignite() {
    if (!active || active.lit) return;
    active.lit = true;
    var box = el("lu-stage").querySelector(".mo"), c = copy(), moment = active.moment;
    var line = c[moment.trigger] || c.first;
    function light() {
      if (!active || !box.isConnected) return;
      box.classList.remove("firing");
      box.classList.add("lit");
      showEarned(box);
      showTime(true);
      play(box, line, tomorrowText(), seeYou);
    }
    if (calm()) {
      light();
      return;
    }
    box.classList.add("firing");
    cue("kindle", "light");
    setTimeout(light, 360);
  }

  /* The lit sequence shared by the ignition and every later streak day:
     count roll, label, the panda arrives and types its line, the week, then
     share and the button. */
  function play(box, line, ctaLabel, onCta) {
    cue("blaze", "heavy", [392, 523, 659, 784]);
    later(function () { box.querySelector(".mo-count").classList.add("roll"); }, 450);
    later(function () { box.querySelector(".mo-label").classList.add("in"); }, 650);
    later(arrive, 950);
    function arrive() {
      var pd = box.querySelector(".mo-pd");
      pd.innerHTML = panda("talk");
      pd.classList.add("in");
      box.querySelector(".mo-poof").classList.add("go");
      haptic("light");
      later(function () {
        box.querySelector(".mo-say").classList.add("in");
        typeLine(box.querySelector(".mo-bubble"), line, function () {
          later(function () { pd.innerHTML = panda("happy"); }, 250);
          later(week, 200);
        });
      }, 420);
    }
    function week() {
      box.querySelector(".mo-week").classList.add("in");
      later(function () {
        var dot = box.querySelector(".mo-dot.today");
        if (dot) { dot.classList.add("on", "pop"); cue("today", "light", [784, 1046]); }
        later(finishIgnite, 450);
      }, 300);
    }
    function finishIgnite() {
      el("levelup").classList.remove("mo-nocta");
      showShare(true);
      setCta(ctaLabel, onCta);
      try { el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
    }
  }

  function goalTitle(n) {
    var c = copy();
    /* After a goal is reached the streak is already longer than one day, so
       «n times» would not be true; the next goal keeps the plain headline. */
    if (active && active.moment && active.moment.kind === "goal_reached") return "<span>" + (active.pick || esc(c.pick)) + "</span>";
    /* Duolingo's headline shape, honest numbers: the goal is asked only on a
       streak's first day, so reaching n days makes the streak n times longer. */
    return "<span>" + (n ? fill(c.goalIs, { n: Number(n) }) : esc(c.pick)) + "</span>";
  }

  function renderGoal() {
    if (!active) return;
    var c = copy(), moment = active.moment, stage = el("lu-stage");
    var xp = (moment.goal && moment.goal.xp) || {};
    var offered = moment.goal && moment.goal.choices && moment.goal.choices.length
      ? GOALS.filter(function (n) { return moment.goal.choices.indexOf(n) >= 0; }) : GOALS.slice(0, 4);
    var current = moment.goal && offered.indexOf(moment.goal.current) >= 0 ? moment.goal.current : 0;
    showShare(false);
    showTime(false);
    hybridOn(false); /* the goal step keeps the dark Duolingo layout */
    var embers = [[38, "#FF9600", 0], [70, "#FF4B4B", 0.8], [226, "#FFC800", 1.4], [252, "#FF4B4B", 0.4]].map(function (e) {
      return '<i class="mo-ember-fall" style="left:' + e[0] + "px;background:" + e[1] + ";animation-delay:" + e[2] + 's"></i>';
    }).join("");
    stage.innerHTML = '<div class="mo mo-goal lit' + (moment.kind === "goal_reached" ? " mo-next" : "") + '">'
      + '<h2 class="mo-title" aria-live="polite">' + goalTitle(0) + "</h2>"
      + '<div class="mo-fire" aria-hidden="true">' + embers
      + '<div class="mo-f ghost">' + flameSvg(FLAMES.ghost) + "</div>"
      + '<div class="mo-f side l">' + flameSvg(FLAMES.left) + "</div>"
      + '<div class="mo-f side r">' + flameSvg(FLAMES.right) + "</div>"
      + '<div class="mo-f mid">' + flameSvg(FLAMES[7]) + "</div></div>"
      + '<div class="mo-list" role="radiogroup" aria-label="' + esc(c.pick) + '">'
      + offered.map(function (n) {
        var reward = Number(xp[String(n)]) > 0 ? "+" + Number(xp[String(n)]) + " XP" : "";
        return '<button type="button" class="mo-opt" role="radio" aria-checked="false" data-goal="' + n + '">'
          + "<span>" + esc(fill(c.days, { n: n })) + "</span><small>" + esc(reward) + "</small></button>";
      }).join("")
      + '</div><div class="mo-err" role="status"></div>'
      + '<button type="button" class="mo-later">' + esc(c.later) + "</button></div>";
    stage.scrollTop = 0;
    var box = stage.querySelector(".mo-goal");
    box.querySelectorAll(".mo-opt").forEach(function (button) {
      button.addEventListener("click", function () { choose(Number(button.getAttribute("data-goal"))); });
    });
    box.querySelector(".mo-later").addEventListener("click", function () { if (active && !active.saving) finish("close"); });
    setCta(c.cta, confirm, true);
    if (current) choose(current, true);
  }

  function choose(n, quiet) {
    if (!active || active.saving || GOALS.indexOf(n) < 0) return;
    if (!el("lu-stage").querySelector('.mo-opt[data-goal="' + n + '"]')) return;
    active.goal = n;
    var box = el("lu-stage").querySelector(".mo-goal");
    box.querySelectorAll(".mo-opt").forEach(function (button) {
      button.setAttribute("aria-checked", String(Number(button.getAttribute("data-goal")) === n));
    });
    box.querySelector(".mo-title").innerHTML = goalTitle(n);
    var mid = box.querySelector(".mid");
    mid.innerHTML = flameSvg(FLAMES[n]);
    mid.style.setProperty("--mo-scale", SCALE[n] || 1.14);
    mid.style.transform = "scale(" + (SCALE[n] || 1.14) + ")";
    el("levelup").style.setProperty("--mo-heat", HEAT[n] || 0.9);
    box.querySelector(".mo-err").textContent = "";
    el("lu-cta").disabled = false;
    if (!quiet) haptic("light");
  }

  function confirm() {
    if (!active || active.saving || !active.goal) return;
    var c = copy(), n = active.goal, key = active.moment.key, mine = active;
    var box = el("lu-stage").querySelector(".mo-goal");
    active.saving = true;
    el("lu-cta").disabled = true;
    box.querySelectorAll(".mo-opt,.mo-later").forEach(function (b) { b.disabled = true; });
    report(key, "goal", { streak_target_days: n }).then(function (j) {
      if (!j || !j.ok || !j.profile || j.profile.streak_target_days !== n) throw new Error("goal_rejected");
      if (active !== mine) return;
      if (root.MAP && root.MAP.study_setup) root.MAP.study_setup.streak_target_days = n;
      box.classList.add("done");
      haptic("heavy");
      beep([523, 659, 784, 1046]);
      setTimeout(function () { if (active === mine) finish(null); }, calm() ? 0 : 750);
    }).catch(function () {
      if (active !== mine) return;
      active.saving = false;
      box.classList.add("failed");
      box.querySelectorAll(".mo-opt,.mo-later").forEach(function (b) { b.disabled = false; });
      box.querySelector(".mo-err").textContent = c.error;
      el("lu-cta").disabled = false;
    });
  }

  function cleanup() {
    var ov = el("levelup"), cta = el("lu-cta");
    showShare(false);
    showTime(false);
    if (ov) {
      ov.classList.remove("mo-mode", "mo-nocta", "mo-yr-on", "mo-hy-on");
      ov.style.removeProperty("--mo-heat");
      ov.style.removeProperty("--mo-yr-bg");
    }
    if (cta) { cta.onclick = null; cta.disabled = false; }
  }

  function finish(action) {
    if (!active) return;
    var moment = active.moment, done = active.done;
    active = null;
    if (action) report(moment.key, action);
    cleanup();
    done();
  }

  function closeOverlay() {
    var ov = el("levelup"), stage = el("lu-stage");
    if (ov) ov.classList.remove("on");
    if (stage) stage.innerHTML = "";
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
  }

  /* The colour at the very top of the stage, for the strip above the page
     (courseStrip in course-v3.html). It is read from the screen that is drawn:
     the scene of an ending, a flame, a card or a level, else the stage itself. */
  function rgba(text) {
    var n = (/rgba?\(([^)]*)\)/.exec(text) || ["", "0,0,0,0"])[1].split(",").map(Number);
    return n.length < 4 ? n.concat(1) : n;
  }
  function mix(from, to, part) { return from.map(function (value, i) { return value + (to[i] - value) * part; }); }
  /* The colour of a gradient that starts at the top edge, `part` of its way down. */
  function shade(image, part) {
    var stops = [], at = 1, find = /(rgba?\([^)]*\))(?: ([\d.]+)%)?/g, stop;
    if (!/^(?:linear-gradient\((?:180deg, )?rgb|radial-gradient\([^,(]*at 50% 0(?:px|%)?, )/.test(image)) return null;
    while ((stop = find.exec(image))) stops.push([rgba(stop[1]), stop[2] === undefined ? (stops.length ? 1 : 0) : stop[2] / 100]);
    while (at < stops.length - 1 && stops[at][1] < part) at++;
    return mix(stops[at - 1][0], stops[at][0], Math.min(1, (part - stops[at - 1][1]) / (stops[at][1] - stops[at - 1][1] || 1)));
  }
  function paint(css, below, part) {
    if (css.display === "none") return below;
    return [rgba(css.backgroundColor), shade(css.backgroundImage, part || 0)].reduce(function (under, layer) {
      return layer ? mix(under, layer.slice(0, 3), layer[3] * Number(css.opacity)) : under;
    }, below);
  }
  function top() {
    var ov = el("levelup"), stage = el("lu-stage"), scene = stage && stage.querySelector(".rs-top,.mo-st-hero");
    if (!ov || !ov.classList.contains("on")) return "";
    var colour = paint(root.getComputedStyle(ov, "::before"), paint(root.getComputedStyle(ov), [255, 255, 255]));
    if (scene && stage.scrollTop < scene.offsetHeight) colour = paint(root.getComputedStyle(scene), colour, stage.scrollTop / scene.offsetHeight);
    return "#" + colour.map(function (value) { return ("0" + Math.round(value).toString(16)).slice(-2); }).join("").toUpperCase();
  }
  function watchTop() {
    var ov = el("levelup"), stage = el("lu-stage"), tell = function () { if (root.courseStrip) root.courseStrip(); };
    if (!ov || !stage || !root.MutationObserver) return;
    var eye = new root.MutationObserver(tell);
    eye.observe(ov, { attributes: true, attributeFilter: ["class", "style"] });
    eye.observe(stage, { childList: true });
    ov.addEventListener("transitionend", function (event) { if (event.target === ov) tell(); });
    stage.addEventListener("scroll", tell, { passive: true });
  }

  /* ALR-16b: the streak label in the course's own plural forms. */
  /* ALR-29 (owner 2026-12-15): the congratulation screens' hybrid hero.
     Colour by meaning (the story palette): growth jade, reward gold,
     checkpoint blue, energy flame, steadiness ice, knowledge violet, mastery
     indigo. The canonical #434 Panda stands on the pedestal in a pose of its
     own, jumps in once with the rays and settles (about 1.1 s). */
  var HY = {
    lesson: ["jade", "rig", "complete"], perfect: ["gold", "rig", "trophy"], checkpoint: ["blue", "guide", "cheer"],
    level: ["violet", "rig", "fist"], xp: ["gold", "rig", "trophy"], daily: ["flame", "rig", "streak"],
    freeze: ["ice", "rig", "surprise"], reached: ["gold", "rig", "trophy"], record: ["violet", "rig", "fist"],
    repair: ["flame", "guide", "think"], repaired: ["flame", "rig", "streak"], chest: ["gold", "rig", "gift"],
    chestFreeze: ["ice", "rig", "gift"], levelUp: ["indigo", "guide", "cheer"], learned: ["violet", "guide", "read"],
    climb: ["indigo", "rig", "fist"]
  };
  var HY_RIG = { streak: ["correct", "streak"], gift: ["correct", "gift"] };
  function hyPanda(spec) {
    var H = root.HSKCharacters;
    try {
      if (H && spec[1] === "guide" && typeof H.pandaWardrobe === "function") return H.pandaWardrobe("guide", spec[2], false) || panda("happy");
      if (H && typeof H.pandaRig === "function") {
        var rig = HY_RIG[spec[2]] || ST_RIG[spec[2]] || ["idle", "idle"];
        return H.pandaRig(rig[0], rig[1]);
      }
    } catch (e) {}
    return panda("happy");
  }
  function hero(name) {
    ensureStyle();
    var own = name && name.pal ? name : null, spec = own ? null : HY[name] || HY.lesson, P = own ? own.pal : ST_PAL[spec[0]];
    return {
      vars: "--st-top:" + P.top + ";--st-mid:" + P.mid + ";--st-deep:" + P.deep + ";--st-ped:" + P.ped + ";--st-ink:" + P.ink + ";--st-soft:" + P.soft,
      calm: calm(),
      html: '<div class="mo-hy-top" aria-hidden="true"><div class="mo-st-hero"><div class="mo-st-rays"></div><div class="mo-st-glow"></div>'
        + '<i class="mo-st-sp s1"></i><i class="mo-st-sp s2"></i><i class="mo-st-sp s3"></i><i class="mo-st-sp s4"></i>'
        + '<div class="mo-st-ped"></div><div class="mo-st-pd">' + (own ? own.panda : hyPanda(spec)) + "</div></div></div>"
    };
  }
  function hybridOn(on) {
    var ov = el("levelup");
    if (!ov) return;
    if (on) { ensureStyle(); ov.classList.add("mo-hy-on"); }
    else ov.classList.remove("mo-hy-on");
  }
  /* A lit streak screen: count, label, the Panda's short line and the week. */
  function litHtml(name, from, to, label, line) {
    var h = hero(name);
    return '<div class="mo mo-hy lit' + (h.calm ? " calm" : "") + '" data-hy="' + esc(name) + '" style="' + h.vars + '">' + h.html
      + '<div class="mo-count"><i>' + esc(from) + "</i><i>" + esc(to) + "</i></div>"
      + '<div class="mo-label">' + esc(label) + "</div>"
      + '<p class="mo-line" aria-live="polite">' + esc(line) + "</p>"
      + '<div class="mo-week">' + weekHtml(active.source) + "</div></div>";
  }
  /* The lit sequence of the hybrid layout: count roll, label, line, week,
     today's dot, then share and the button. Reduced motion shows it at once. */
  function playLit(box, ctaLabel, onCta) {
    cue("blaze", "heavy", [392, 523, 659, 784]);
    function show(sel) { var n = box.querySelector(sel); if (n) n.classList.add(sel === ".mo-count" ? "roll" : "in"); }
    function today() {
      var dot = box.querySelector(".mo-dot.today");
      if (dot) { dot.classList.add("on", "pop"); cue("today", "light", [784, 1046]); }
    }
    function ready() {
      el("levelup").classList.remove("mo-nocta");
      showShare(true);
      setCta(ctaLabel, onCta);
      try { el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
    }
    if (calm()) { [".mo-count", ".mo-label", ".mo-line", ".mo-week"].forEach(show); today(); ready(); return; }
    later(function () { show(".mo-count"); }, 450);
    later(function () { show(".mo-label"); }, 650);
    later(function () { show(".mo-line"); }, 820);
    later(function () { show(".mo-week"); }, 1000);
    later(today, 1300);
    later(ready, 1650);
  }

  function dayLabel(n) {
    var c = copy(), msg = typeof root.courseMessage === "function" ? root.courseMessage : function (_, f) { return f; };
    var one = msg("streakDisplay.one", c.day), few = msg("streakDisplay.few", c.day), many = msg("streakDisplay.many", c.day);
    if (lang() !== "ru") return one;
    return n % 10 === 1 && n % 100 !== 11 ? one : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? few : many);
  }
  function dailyLine(n) {
    var c = copy();
    if (n <= 1) return c.first;
    if (n === 2) return c.d2;
    return [c.d0, c.d1, c.d2b, c.d3][n % 4];
  }

  /* Where a streak screen leads: the lesson result's own path, or `then` when
     no result screen is open under it (Starter 0). */
  function leave(next, then) {
    return function () {
      if (typeof then === "function") { closeOverlay(); then(); }
      else if (next === "checkpoint" || next === "next") root.App.openCheckpointNext();
      else root.App.closeLevelUp();
    };
  }

  /* The streak journey (course-streak.js, openspec/changes/course-streak-journey)
     draws its own steps on this stage. It is on the page only for a learner whose
     map has `streak_journey`; without it every screen here is as it was. */
  var WON_KEY = /^earnback-done:\d{4}-\d{2}-\d{2}$/;
  function journey() { return root.HskStreak && root.HskStreak.shown() ? root.HskStreak : null; }
  function validWon(moment) {
    return !!(moment && moment.kind === "earnback_done" && typeof moment.key === "string" && WON_KEY.test(moment.key)
      && Number(moment.streak) > 0);
  }
  function wonBack() {
    if (validWon(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return validWon(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }
  /* After the day's own screen: how much is left until the lost streak is back. */
  function onward(next, then, streak) {
    var go = leave(next, then);
    return function () { if (!(streak.journey && journey() && journey().earn(ways(next, then), streak))) go(); };
  }
  function ways(next, then) {
    var own = typeof then === "function", go = leave(next, then);
    /* The button of the step starts a lesson, so a next part that is ready opens; "later" goes to the course. */
    return { go: go, later: own || next !== "next" ? go : function () { root.App.closeLevelUp(); }, home: !own && !next };
  }
  function stageFor(moment, ctx, html, hybrid) {
    var ov = el("levelup"), stage = el("lu-stage");
    if (!ov || !stage || !el("lu-cta")) return null;
    ensureStyle();
    if (moment.key) { markHandled(moment.key); pending = null; report(moment.key, "shown"); }
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: true, goal: 0, saving: false, shareText: ctx.shareText, pick: ctx.pick };
    ov.classList.remove("cine", "flying", "sales-bridge", "mo-nocta");
    ov.classList.add("mo-mode");
    showShare(false);
    hybridOn(hybrid);
    stage.innerHTML = html;
    stage.scrollTop = 0;
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return stage.firstElementChild;
  }

  function renderDaily(streak, done) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var n = Number(streak.now), c = copy(), label = dayLabel(n);
    ensureStyle();
    active = {
      moment: { kind: "daily", key: null }, source: streak, lit: true, goal: 0, saving: false,
      shareText: fill(c.shareDay, { n: n, label: label }), done: done
    };
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    hybridOn(true);
    stage.innerHTML = litHtml("daily", Math.max(0, n - 1), n, label, dailyLine(n));
    showEarned(stage);
    stage.scrollTop = 0;
    setCta(n > 1 ? c.back : c.tomorrow, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    playLit(stage.querySelector(".mo"), n > 1 ? c.back : c.tomorrow, function () { finish(null); });
    return true;
  }

  /* ALR-05: «+1 freeze» under the day's label, once, when the award earned one. */
  function showEarned(stage) {
    if (earned !== 1) return;
    earned = 0;
    var anchor = stage.querySelector(".mo-xp") || stage.querySelector(".mo-label");
    if (!anchor) return;
    anchor.insertAdjacentHTML("afterend", '<div class="mo-xp mo-ice">' + esc(copy().freezeEarned) + "</div>");
    later(function () { var b = stage.querySelector(".mo-ice"); if (b) b.classList.add("in"); }, 900);
  }

  /* ALR-05: a freeze kept the streak; the daily layout, the used days in ice. */
  function renderFreeze(moment, ctx) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var c = copy(), n = Number(moment.streak), label = dayLabel(n);
    ensureStyle();
    markHandled(moment.key);
    pending = null;
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: true, goal: 0, saving: false,
      shareText: fill(c.shareDay, { n: n, label: label }) };
    report(moment.key, "shown");
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    hybridOn(true);
    stage.innerHTML = litHtml("freeze", Math.max(0, n - 1), n, label, c.freezeUsed);
    showEarned(stage);
    stage.scrollTop = 0;
    setCta(c.back, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    playLit(stage.querySelector(".mo"), c.back, function () { finish("close"); });
    return true;
  }
  function freezeMoment() {
    if (validFreeze(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return validFreeze(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  /* ALR-05: the Pro learner's monthly repair, offered by the server within
     48 hours of a break. Nothing changes until the learner presses it. */
  function validRepair(offer) {
    return !!(offer && Number(offer.streak) > 0 && ISO_DAY.test(String(offer.until)));
  }
  function renderRepair(offer) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var c = copy(), n = Number(offer.streak), key = "repair:" + offer.until, label = dayLabel(n);
    ensureStyle();
    markHandled(key);
    active = { moment: { kind: "repair", key: null }, done: closeOverlay, source: root.MAP && root.MAP.progress,
      lit: false, goal: 0, saving: false };
    var mine = active;
    ov.classList.remove("cine", "flying", "sales-bridge", "mo-nocta");
    ov.classList.add("mo-mode");
    hybridOn(true);
    stage.innerHTML = litHtml("repair", n, n, label, fill(c.repairLine, { n: n })).replace('class="mo mo-hy lit', 'class="mo mo-hy mo-repair');
    var box = stage.querySelector(".mo");
    box.querySelector(".mo-count").classList.add("roll");
    box.querySelector(".mo-label").classList.add("in");
    box.querySelector(".mo-line").classList.add("in");
    box.insertAdjacentHTML("beforeend", '<div class="mo-err" role="status"></div>'
      + '<button type="button" class="mo-later">' + esc(c.later) + "</button>");
    box.querySelector(".mo-later").addEventListener("click", function () { if (active === mine && !mine.saving) finish(null); });
    setCta(c.repair, function () {
      if (active !== mine || mine.saving) return;
      mine.saving = true;
      el("lu-cta").disabled = true;
      box.querySelector(".mo-later").disabled = true;
      box.querySelector(".mo-err").textContent = "";
      report(null, null, null, null, { streak_repair: true }).then(function (j) {
        if (!j || !j.ok) throw new Error("repair_rejected");
        if (active !== mine) return;
        if (root.MAP && root.MAP.progress) root.MAP.progress.streak_repair = null;
        if (typeof root.refreshCourseProgress === "function") root.refreshCourseProgress(true);
        mine.lit = true;
        box.classList.add("lit");
        box.querySelector(".mo-later").remove();
        var pd = box.querySelector(".mo-st-pd");
        if (pd) pd.innerHTML = hyPanda(HY.repaired);
        cue("blaze", "heavy", [392, 523, 659, 784]);
        box.querySelector(".mo-line").textContent = c.repaired;
        setCta(c.back, function () { finish(null); });
      }).catch(function () {
        if (active !== mine) return;
        mine.saving = false;
        box.querySelector(".mo-later").disabled = false;
        box.querySelector(".mo-err").textContent = c.error;
        el("lu-cta").disabled = false;
      });
    });
    ov.classList.add("on");
    try { el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }
  function repairOffer() {
    var offer = root.MAP && root.MAP.progress && root.MAP.progress.streak_repair;
    return validRepair(offer) && !isHandled("repair:" + offer.until) ? offer : null;
  }

  /* ALR-18: goal reached («+XP» and the next, larger goals) or a new record,
     in the daily layout. Reported shown once; the next goal saves like the
     ignition's goal step. */
  function renderMilestone(moment, ctx) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var c = copy(), n = Number(moment.streak), label = dayLabel(n), reached = moment.kind === "goal_reached";
    if (reached && journey() && journey().renew(moment, ctx)) return true;
    var xp = reached ? count(moment.xp) : 0;
    var more = reached && moment.goal && moment.goal.choices && moment.goal.choices.length > 0;
    ensureStyle();
    markHandled(moment.key);
    pending = null;
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: true, goal: 0, saving: false,
      shareText: fill(c.shareDay, { n: n, label: label }) };
    report(moment.key, "shown");
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    hybridOn(true);
    stage.innerHTML = litHtml(reached ? "reached" : "record", Math.max(0, n - 1), n, label,
      reached ? c.reached : fill(c.record, { n: n }));
    if (xp) {
      stage.querySelector(".mo-label").insertAdjacentHTML("afterend", '<div class="mo-xp">+' + xp + " XP</div>");
      later(function () { var b = stage.querySelector(".mo-xp"); if (b) b.classList.add("in"); }, 800);
    }
    showEarned(stage);
    stage.scrollTop = 0;
    var ctaLabel = more ? c.nextGoal : c.back;
    setCta(ctaLabel, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    playLit(stage.querySelector(".mo"), ctaLabel, more ? renderGoal : function () { finish("close"); });
    return true;
  }
  function milestone() {
    if (validMilestone(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return validMilestone(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  /* ALR-19/20/30: the year in review and the month's recap as story cards.
     Every value comes from the server (app/services/course_year_review.py,
     course_recap.py); a zero card is left out. Owner 2026-12-15: hybrid cards
     (colour and shine on top, white below), the canonical Panda centred in a
     pose of its own, cards changed by a vertical swipe with no Next button, a
     ready share image per card, and a course-map badge for the whole window. */
  var ST_SWIPE = 48;
  var ST_PAL = {
    blue: { top: "#2E86C1", mid: "#BCDCF1", deep: "#1F6596", ped: "#4E9FD4", ink: "#1D5F8C", soft: "#E8F2FA" },
    jade: { top: "#2FA06A", mid: "#BFE6CF", deep: "#1F7A4E", ped: "#4DB883", ink: "#175B3A", soft: "#E3F4EA" },
    ice: { top: "#3FA9E0", mid: "#CBE9F8", deep: "#2380B3", ped: "#6CC2EC", ink: "#1D5F8C", soft: "#E6F5FD" },
    gold: { top: "#E9A916", mid: "#F7E2A4", deep: "#B98207", ped: "#F2C03F", ink: "#725000", soft: "#FAF0D3" },
    flame: { top: "#FF9600", mid: "#FFD6A0", deep: "#C96F00", ped: "#FFAB33", ink: "#873800", soft: "#FFEFD6" },
    violet: { top: "#7C5CD6", mid: "#DAD0F6", deep: "#5A3FB0", ped: "#9479E2", ink: "#4A3295", soft: "#EFEAFC" },
    indigo: { top: "#4357C8", mid: "#CBD2F4", deep: "#2E3D99", ped: "#6676D6", ink: "#2E3D99", soft: "#ECEFFC" },
    night: { top: "#1B3A78", mid: "#2B56A8", deep: "#10285A", ped: "#3E6BC4", ink: "#1B3A78", soft: "#E8F2FA" }
  };
  /* Colour by meaning (owner 2026-12-15): growth green, steadiness ice, reward
     gold, energy flame, knowledge violet, mastery indigo, suspense night;
     never a red background. Pose: the canonical Panda model's own poses. */
  var ST_CARD = {
    intro: ["blue", "guide", "wave"], days: ["ice", "guide", "read"], lessons: ["jade", "guide", "write"],
    xp: ["gold", "rig", "trophy"], words: ["violet", "guide", "point"], streak: ["flame", "rig", "fist"],
    level: ["indigo", "guide", "cheer"], reveal: ["night", "rig", "surprise"], persona: ["jade", "rig", "complete"],
    share: ["blue", "guide", "cheer"]
  };
  var ST_PERSONA_PAL = { lessons: "jade", practice: "flame", voice: "violet", streak: "flame" };
  var ST_FACTS = [["days", "days"], ["lessons", "lessons"], ["xp", "xp"], ["words", "words"], ["streak", "longest_streak"]];
  var ST_RIG = { trophy: ["correct", "trophy"], fist: ["proud", "correct"], surprise: ["idle", "surprise"], complete: ["correct", "complete"] };
  var LOGO_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="108" height="108" viewBox="0 0 108 108"><defs>'
    + '<linearGradient id="c" x1="0" y1="0" x2="108" y2="108" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#F0614C"/><stop offset="1" stop-color="#C02F32"/></linearGradient>'
    + '<linearGradient id="g" x1="0" y1="28" x2="0" y2="80" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#F7C948"/><stop offset="1" stop-color="#D9920F"/></linearGradient></defs>'
    + '<rect width="108" height="108" fill="url(#c)"/><g fill="none" stroke-linejoin="round">'
    + ["M39.5,35 H68.5 A4.5,4.5 0 0 1 73,39.5 V68.5 A4.5,4.5 0 0 1 68.5,73 H39.5 A4.5,4.5 0 0 1 35,68.5 V39.5 A4.5,4.5 0 0 1 39.5,35 Z",
      "M57.18,30.31 L77.69,50.82 A4.5,4.5 0 0 1 77.69,57.18 L57.18,77.69 A4.5,4.5 0 0 1 50.82,77.69 L30.31,57.18 A4.5,4.5 0 0 1 30.31,50.82 L50.82,30.31 A4.5,4.5 0 0 1 57.18,30.31 Z",
      "M39.5,35 H52.9 M73,39.5 V52.9 M68.5,73 H55.1 M35,68.5 V55.1"].map(function (d) {
      return '<path d="' + d + '" stroke="url(#c)" stroke-width="9.5"/><path d="' + d + '" stroke="url(#g)" stroke-width="6"/>';
    }).join("") + "</g></svg>";

  function validYear(moment) {
    return !!(moment && moment.kind === "year" && typeof moment.key === "string" && YEAR_KEY.test(moment.key));
  }
  function validRecap(moment) {
    if (!moment || moment.kind !== "recap" || typeof moment.key !== "string" || !RECAP_KEY.test(moment.key)) return false;
    if (moment.period !== "month" || moment.key.indexOf("month:") !== 0) return false;
    return ISO_DAY.test(String(moment.start)) && ISO_DAY.test(String(moment.end));
  }
  /* Russian forms come as [one, few, many]; other languages have one form. */
  function form(value, n) {
    if (Object.prototype.toString.call(value) !== "[object Array]") return value;
    if (n % 10 === 1 && n % 100 !== 11) return value[0];
    return n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? value[1] : value[2];
  }
  function count(value) {
    var n = Number(value);
    return isFinite(n) && n > 0 ? Math.floor(n) : 0;
  }
  function group(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
  function monthIndex(data) { return Number(String(data.start).split("-")[1]) - 1; }
  /* The period words of a story: the big label, "{p}" and the share tag. */
  function storyPeriod(story) {
    var c = copy().story, data = story.data;
    if (story.kind === "year") {
      return { big: String(data.year), p: c.p.year, tag: fill(c.tag.year, { year: data.year }) };
    }
    var m = monthIndex(data), values = { month: c.months[m], monthIn: c.monthsIn[m], monthGen: (c.monthsGen || c.months)[m] };
    return { big: c.months[m], p: fill(c.p.month, values), tag: fill(c.tag.month, values) };
  }
  function storyCards(kind, data) {
    var c = copy().story, cards = [], tiles = [];
    if (kind === "year" ? !count(data && data.year) : !validRecap(data)) return [];
    var story = { kind: kind, data: data }, per = storyPeriod(story);
    cards.push({ card: "intro", big: per.big, word: kind !== "year", line: c.intro[kind] });
    ST_FACTS.forEach(function (fact) {
      var n = count(data[fact[1]]);
      if (!n || (fact[0] === "streak" && n < 2)) return;
      cards.push({ card: fact[0], n: n, line: fill(form(c.line[fact[0]], n), { p: per.p, n: "\u0001" }), quip: c.quip[fact[0]] });
      if (tiles.length < 4 && fact[0] !== "streak") tiles.push({ card: fact[0], n: n, label: form(c.tile[fact[0]], n) });
    });
    if (kind === "year") {
      if (data.level) cards.push({ card: "level", level: String(data.level), line: fill(c.line.level, { level: "\u0002" }), quip: c.quip.level });
      if (c.persona[data.persona]) {
        cards.push({ card: "reveal", line: c.reveal });
        cards.push({ card: "persona", persona: data.persona, big: c.persona[data.persona], word: true, line: c.line.persona });
      }
    }
    cards.push({ card: "share", line: c.summary[kind], tiles: tiles });
    return cards;
  }
  /* Plain text of a card's line, as read aloud and shared. */
  function lineText(item) {
    return String(item.line || "").replace(/\u0001/g, group(item.n || 0)).replace(/\u0002/g, item.level || "").replace(/[\[\]]/g, "");
  }
  function lineHtml(item) {
    return esc(item.line || "")
      .replace(/\[/g, "<b>").replace(/\]/g, "</b>")
      .replace(/\u0001/g, '<span class="mo-st-num" data-n="' + (item.n || 0) + '">' + group(item.n || 0) + "</span>")
      .replace(/\u0002/g, esc(item.level || ""));
  }
  /* The first-person line printed on the share image. */
  function shareLine(story, item) {
    var c = copy().story, per = storyPeriod(story), card = item.card;
    if (card === "share" || card === "intro" || card === "reveal") {
      var days = count(story.data.days);
      return days ? fill(form(c.shareLine.days, days), { p: per.p, n: days }) : per.tag;
    }
    if (card === "level") return fill(c.shareLine.level, { level: item.level });
    if (card === "persona") return fill(c.shareLine.persona, { persona: item.big });
    return fill(form(c.shareLine[card], item.n), { p: per.p, n: group(item.n) });
  }
  function cardPal(item) {
    var key = item.card === "persona" ? (ST_PERSONA_PAL[item.persona] || "jade") : (ST_CARD[item.card] || ST_CARD.intro)[0];
    return ST_PAL[key];
  }
  /* The canonical Panda (#434 model); the course pose is the fallback. */
  function storyPanda(item) {
    var spec = ST_CARD[item.card] || ST_CARD.intro, H = root.HSKCharacters;
    try {
      if (H && spec[1] === "guide" && typeof H.pandaWardrobe === "function") return H.pandaWardrobe("guide", spec[2], false) || panda("happy");
      if (H && typeof H.pandaRig === "function") { var rig = ST_RIG[spec[2]] || ["idle", "idle"]; return H.pandaRig(rig[0], rig[1]); }
    } catch (e) {}
    return panda("happy");
  }
  function storyHtml(story) {
    var c = copy().story, cards = story.cards, i = story.index, item = cards[i], P = cardPal(item), last = i === cards.length - 1;
    var vars = "--st-top:" + P.top + ";--st-mid:" + P.mid + ";--st-deep:" + P.deep + ";--st-ped:" + P.ped + ";--st-ink:" + P.ink + ";--st-soft:" + P.soft;
    var html = '<div class="mo-st ' + (story.dir < 0 ? "in-down" : "in-up") + (calm() ? " calm" : "") + '" data-card="' + esc(item.card) + '" style="' + vars + '">'
      + '<div class="mo-st-hero" aria-hidden="true"><div class="mo-st-rays"></div><div class="mo-st-glow"></div>'
      + '<i class="mo-st-sp s1"></i><i class="mo-st-sp s2"></i><i class="mo-st-sp s3"></i><i class="mo-st-sp s4"></i>'
      + '<div class="mo-st-ped"></div><div class="mo-st-pd">' + (item.card === "share" ? "" : storyPanda(item)) + "</div></div>"
      + '<button type="button" class="mo-st-x" aria-label="' + esc(c.close) + '">×</button>';
    if (item.card === "share") {
      html += '<div class="mo-st-title" role="heading" aria-level="2">' + esc(item.line) + "</div>"
        + '<div class="mo-st-prevbox"><img class="mo-st-prev" alt="" hidden></div>';
    } else {
      html += '<div class="mo-st-body">';
      if (item.card === "persona" && item.line) html += '<p class="mo-st-quip">' + esc(item.line) + "</p>";
      if (item.big) html += '<div class="mo-st-big' + (item.word ? " word" : "") + '" role="heading" aria-level="2">' + esc(item.big) + "</div>";
      if (item.line && item.card !== "persona") html += '<p class="mo-st-line" aria-live="polite">' + lineHtml(item) + "</p>";
      if (item.quip) html += '<p class="mo-st-quip">' + esc(item.quip) + "</p>";
      html += "</div>";
    }
    var arrow = '<span class="arr"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v13M6 12l6 6 6-6"/></svg></span>';
    html += '<div class="mo-st-foot">';
    if (item.card === "share") html += '<button type="button" class="mo-st-main">' + esc(c.share) + "</button>";
    else if (item.card !== "intro" && item.card !== "reveal") {
      html += '<button type="button" class="mo-st-share"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V4M7.5 8.5L12 4l4.5 4.5M5 13v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></svg>' + esc(c.share) + "</button>";
    }
    if (item.card === "intro" || item.card === "reveal") html += '<span class="mo-st-hint">' + esc(copy().swipe) + "</span>";
    html += '<button type="button" class="mo-st-next" aria-label="' + esc(last ? c.close : copy().swipe) + '">' + arrow
      + (item.card === "intro" ? "" : "<span class=\"pg\">" + (i + 1) + " / " + cards.length + "</span>") + "</button></div>";
    return html + "</div>";
  }
  function countUp(box) {
    if (calm()) return;
    var nodes = box.querySelectorAll(".mo-st-num");
    Array.prototype.forEach.call(nodes, function (node) {
      var to = count(node.getAttribute("data-n")), t0 = 0;
      if (to < 4) return;
      node.textContent = "0";
      function tick(t) {
        if (!node.isConnected) return;
        if (!t0) t0 = t;
        var k = Math.min(1, Math.max(0, (t - t0 - 420) / 720));
        node.textContent = group(Math.round(to * (1 - Math.pow(1 - k, 3))));
        if (k < 1) root.requestAnimationFrame(tick);
      }
      root.requestAnimationFrame(tick);
    });
  }
  function storyShow(dir) {
    var story = active && active.story, stage = el("lu-stage");
    if (!story || !stage) return;
    story.dir = dir || 1;
    var item = story.cards[story.index];
    active.shareText = shareLine(story, item);
    stage.innerHTML = storyHtml(story);
    var box = stage.querySelector(".mo-st");
    box.querySelector(".mo-st-x").addEventListener("click", function (event) { event.stopPropagation(); storyFinish("close"); });
    box.querySelector(".mo-st-next").addEventListener("click", function (event) { event.stopPropagation(); storyStep(1); });
    var shareBtn = box.querySelector(".mo-st-share") || box.querySelector(".mo-st-main");
    if (shareBtn) shareBtn.addEventListener("click", function (event) { event.stopPropagation(); storyShare(item); });
    if (item.card === "share") {
      shareImage(story, item).then(function (blob) {
        var img = box.querySelector(".mo-st-prev");
        if (!blob || !img || !box.isConnected) return;
        return dataUrl(blob).then(function (url) {
          if (!box.isConnected) return;
          img.src = url;
          img.hidden = false;
        });
      }).catch(function () {});
    }
    countUp(box);
    haptic("light");
  }
  function storyStep(delta) {
    var story = active && active.story;
    if (!story) return;
    var next = story.index + delta;
    if (next < 0) return;
    if (next >= story.cards.length) { storyFinish("done"); return; }
    story.index = next;
    storyShow(delta);
  }
  function bindStoryGestures(stage) {
    if (stage._stBound) return;
    stage._stBound = true;
    var start = null, wheelAt = 0;
    function own() { return !!(active && active.story); }
    stage.addEventListener("pointerdown", function (event) { if (own()) start = { x: event.clientX, y: event.clientY }; });
    stage.addEventListener("pointerup", function (event) {
      if (!start || !own()) return;
      var dx = event.clientX - start.x, dy = event.clientY - start.y;
      start = null;
      if (Math.abs(dy) < ST_SWIPE || Math.abs(dy) < Math.abs(dx)) return;
      storyStep(dy < 0 ? 1 : -1);
    });
    stage.addEventListener("pointercancel", function () { start = null; });
    stage.addEventListener("wheel", function (event) {
      if (!own() || Math.abs(event.deltaY) < 24 || Date.now() - wheelAt < 600) return;
      wheelAt = Date.now();
      storyStep(event.deltaY > 0 ? 1 : -1);
    }, { passive: true });
    root.document.addEventListener("keydown", function (event) {
      if (!own()) return;
      if (event.key === "ArrowDown" || event.key === "PageDown" || event.key === " ") { event.preventDefault(); storyStep(1); }
      else if (event.key === "ArrowUp" || event.key === "PageUp") { event.preventDefault(); storyStep(-1); }
      else if (event.key === "Escape") storyFinish("close");
    });
  }
  function storyFinish(action) {
    var story = active && active.story;
    if (!story) return;
    var item = story.cards[story.index], done = active.done;
    active = null;
    report(story.key, action, null, item && item.card);
    cleanup();
    var ov = el("levelup");
    if (ov) ov.classList.remove("mo-st-on");
    done();
  }
  function renderStory(kind, data, done) {
    var ov = el("levelup"), stage = el("lu-stage");
    if (!ov || !stage || active) return false;
    var cards = storyCards(kind, data);
    if (cards.length < 3) return false;
    ensureStyle();
    markHandled(data.key);
    active = { moment: { kind: kind === "year" ? "year" : "recap", key: data.key }, done: done, lit: true, goal: 0, saving: false,
      story: { kind: kind, key: data.key, data: data, cards: cards, index: 0, dir: 1 } };
    report(data.key, "shown", null, "intro");
    ov.classList.remove("cine", "flying", "sales-bridge", "mo-yr-on");
    hybridOn(false);
    ov.classList.add("mo-mode", "mo-nocta", "mo-st-on");
    bindStoryGestures(stage);
    storyShow(1);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }

  /* ---- The ready share image (1080 × 1920), drawn on a canvas. ---- */
  function svgImage(markup) {
    return new Promise(function (resolve, reject) {
      var svg = String(markup || "");
      if (!svg) { reject(new Error("no svg")); return; }
      if (svg.indexOf("xmlns=") < 0) svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
      /* The guide's smile eyes are a hidden state (pages switch them with CSS). */
      svg = svg.replace(/<g class="pd-smile">[\s\S]*?<\/g>/g, "");
      /* WebKit (iPhone PWA) gives an SVG image with a percentage or missing size
         no intrinsic size, so it cannot be drawn: pin pixels from the viewBox. */
      svg = svg.replace(/<svg\b[^>]*>/, function (tag) {
        var box = /viewBox="([^"]+)"/.exec(tag), parts = box ? box[1].split(/[\s,]+/).map(Number) : [0, 0, 100, 110];
        var w = Math.round((parts[2] || 100) * 6), h = Math.round((parts[3] || 110) * 6);
        return tag.replace(/\s(width|height)="[^"]*"/g, "").replace("<svg", '<svg width="' + w + '" height="' + h + '"');
      });
      /* The pack's CSS opacities, inline: an image has no stylesheet. */
      /* (only where the tag has none yet: a second attribute breaks the XML). */
      svg = svg.replace(/class="hc-depth"(?![^>]*\sopacity=)/g, 'class="hc-depth" opacity=".26"')
        .replace(/class="hc-highlight"(?![^>]*\sopacity=)/g, 'class="hc-highlight" opacity=".72"')
        .replace(/class="hc-shadow"(?![^>]*\sopacity=)/g, 'class="hc-shadow" opacity=".18"');
      /* A data URL, not a blob URL: the iPhone PWA's WebKit will not load an SVG blob. */
      var img = new root.Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error("svg")); };
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    });
  }
  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function wrap(ctx, text, maxWidth) {
    var words = String(text).split(" "), lines = [], line = "";
    words.forEach(function (w) {
      var probe = line ? line + " " + w : w;
      if (ctx.measureText(probe).width > maxWidth && line) { lines.push(line); line = w; } else line = probe;
    });
    if (line) lines.push(line);
    return lines;
  }
  var FONT = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, Arial, sans-serif';
  function shareImage(story, item) {
    if (!root.document || !root.document.createElement || !root.Promise) return Promise.reject(new Error("no canvas"));
    var c = copy().story, per = storyPeriod(story), P = item.card === "share" || item.card === "intro" || item.card === "reveal" ? ST_PAL.blue : cardPal(item);
    var poseItem = item.card === "share" || item.card === "intro" || item.card === "reveal" ? { card: "share" } : item;
    return Promise.all([svgImage(storyPanda(poseItem)), svgImage(LOGO_SVG)]).then(function (imgs) {
      var W = 1080, H = 1920, canvas = root.document.createElement("canvas"), ctx;
      canvas.width = W; canvas.height = H; ctx = canvas.getContext("2d");
      ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, W, H);
      var sky = ctx.createLinearGradient(0, 0, 0, 1380);
      sky.addColorStop(0, P.top); sky.addColorStop(0.6, P.mid); sky.addColorStop(1, "#fff");
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, 1380);
      var cx = 540, cy = 860, i;
      ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, 1380); ctx.clip(); ctx.fillStyle = "rgba(255,255,255,.15)";
      for (i = 0; i < 12; i++) {
        var a = (i * 30 + 8) * Math.PI / 180, d = 5.5 * Math.PI / 180;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + 1600 * Math.cos(a - d), cy + 1600 * Math.sin(a - d));
        ctx.lineTo(cx + 1600 * Math.cos(a + d), cy + 1600 * Math.sin(a + d)); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
      var glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, 520);
      glow.addColorStop(0, "rgba(255,255,255,.9)"); glow.addColorStop(0.55, "rgba(255,255,255,.35)"); glow.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, 520, 0, Math.PI * 2); ctx.fill();
      [[190, 470, 30], [880, 400, 22], [930, 840, 16], [150, 900, 17]].forEach(function (s) {
        ctx.save(); ctx.translate(s[0], s[1]); ctx.fillStyle = "#fff"; ctx.beginPath();
        ctx.moveTo(0, -s[2]); ctx.lineTo(s[2] * .26, -s[2] * .26); ctx.lineTo(s[2], 0); ctx.lineTo(s[2] * .26, s[2] * .26);
        ctx.lineTo(0, s[2]); ctx.lineTo(-s[2] * .26, s[2] * .26); ctx.lineTo(-s[2], 0); ctx.lineTo(-s[2] * .26, -s[2] * .26);
        ctx.closePath(); ctx.fill(); ctx.restore();
      });
      ctx.fillStyle = P.deep; ctx.beginPath(); ctx.ellipse(cx, 1262, 310, 80, 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = P.ped; ctx.beginPath(); ctx.ellipse(cx, 1240, 310, 74, 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,.28)"; ctx.beginPath(); ctx.ellipse(cx - 50, 1222, 190, 26, 0, 0, Math.PI * 2); ctx.fill();
      var pd = imgs[0], pw = 560, ph = pw * (pd.height / pd.width || 1.1);
      ctx.drawImage(pd, cx - pw / 2, 1250 - ph * 0.95, pw, ph);
      ctx.save(); roundRect(ctx, 54, 54, 96, 96, 28); ctx.clip(); ctx.drawImage(imgs[1], 54, 54, 96, 96); ctx.restore();
      ctx.fillStyle = "#fff"; ctx.textBaseline = "middle";
      ctx.font = "900 50px " + FONT; ctx.textAlign = "left"; ctx.fillText("HSK AI", 172, 104);
      ctx.font = "800 30px " + FONT; ctx.textAlign = "right"; ctx.fillText(String(per.tag).toUpperCase(), 1026, 104);
      ctx.textAlign = "center"; ctx.textBaseline = "alphabetic";
      var big = item.card === "share" || item.card === "intro" || item.card === "reveal" ? per.big
        : item.card === "level" ? item.level : item.card === "persona" ? item.big : group(item.n);
      var size = 150; ctx.font = "900 " + size + "px " + FONT;
      while (ctx.measureText(big).width > 960 && size > 70) { size -= 8; ctx.font = "900 " + size + "px " + FONT; }
      ctx.fillStyle = P.ink; ctx.fillText(big, cx, 1460);
      ctx.font = "800 54px " + FONT; ctx.fillStyle = "#211D17";
      var y = 1560;
      wrap(ctx, shareLine(story, item), 940).slice(0, 2).forEach(function (line) { ctx.fillText(line, cx, y); y += 68; });
      if (item.card === "share" && item.tiles && item.tiles.length) {
        var tw = 471, th = 120, x0 = 54;
        item.tiles.slice(0, 4).forEach(function (t, k) {
          var tx = x0 + (k % 2) * (tw + 30), ty = y + 6 + Math.floor(k / 2) * (th + 22);
          ctx.fillStyle = P.soft; roundRect(ctx, tx, ty, tw, th, 32); ctx.fill();
          ctx.textAlign = "left"; ctx.fillStyle = P.ink; ctx.font = "800 48px " + FONT; ctx.fillText(group(t.n), tx + 32, ty + 60);
          ctx.fillStyle = "#665D50"; ctx.font = "600 28px " + FONT; ctx.fillText(t.label, tx + 32, ty + 100);
        });
        ctx.textAlign = "center";
      }
      ctx.fillStyle = "#A89E8E"; ctx.font = "600 30px " + FONT; ctx.fillText(c.brand, cx, 1880);
      return new Promise(function (resolve) { canvas.toBlob(function (blob) { resolve(blob); }, "image/png"); });
    });
  }
  /* Blob -> data URL, for images WebKit shows inside the installed PWA. */
  function dataUrl(blob) {
    return new Promise(function (resolve, reject) {
      var reader = new root.FileReader();
      reader.onload = function () { resolve(String(reader.result)); };
      reader.onerror = function () { reject(new Error("read")); };
      reader.readAsDataURL(blob);
    });
  }
  function storyShare(item) {
    var story = active && active.story;
    if (!story) return;
    report(story.key, "share", null, item.card);
    haptic("light");
    var text = shareLine(story, item) + " " + shareTarget();
    shareImage(story, item).then(function (blob) {
      if (!blob) throw new Error("no image");
      var nav = root.navigator, file = null;
      try { file = new root.File([blob], "hsk-ai-" + story.key.replace(/[^0-9a-z-]/gi, "-") + ".png", { type: "image/png" }); } catch (e) {}
      if (file && nav.canShare && nav.share && nav.canShare({ files: [file] })) {
        return nav.share({ files: [file], text: text }).catch(function () {});
      }
      saveSheet(blob);
    }).catch(function () { share(); });
  }
  /* No file sharing (Telegram's web view, older browsers): the ready image
     to keep with a long press, and the link share beside it. */
  function saveSheet(blob) {
    var box = el("lu-stage") && el("lu-stage").querySelector(".mo-st"), c = copy().story;
    if (!box) return;
    var sheet = root.document.createElement("div");
    sheet.className = "mo-st-sheet";
    sheet.innerHTML = '<img alt=""><p>' + esc(c.save) + '</p><button type="button" class="mo-st-main">' + esc(c.share) + "</button>";
    dataUrl(blob).then(function (url) { sheet.querySelector("img").src = url; });
    sheet.addEventListener("click", function (event) { if (event.target === sheet) sheet.remove(); });
    sheet.querySelector("button").addEventListener("click", function (event) { event.stopPropagation(); share(); });
    box.appendChild(sheet);
  }

  /* ---- The course map badge: the year in review or the month's recap,
     for the whole window the server gives it (``recap_badge``). ---- */
  function badgeOffer() {
    var b = root.MAP && root.MAP.progress && root.MAP.progress.recap_badge;
    return validYear(b) || validRecap(b) ? b : null;
  }
  function badgeHtml() {
    var b = badgeOffer();
    if (!b) return "";
    /* The badge is drawn on a fresh course load before any moment has run, so
       its rules must be in the page first (else a full-width bare button). */
    ensureStyle();
    var c = copy().story, label = b.kind === "year" ? String(YEAR_KEY.exec(b.key)[1]) : c.months[monthIndex(b)];
    var pd = storyPanda({ card: "share" });
    return '<div class="rcb-dock"><button type="button" class="rcb" onclick="HSKMoments.openBadge()" aria-label="' + esc(label) + '">'
      + '<span class="rcb-pd" aria-hidden="true">' + pd + '</span><span class="rcb-lb">' + esc(label) + "</span></button></div>";
  }
  function openBadge() {
    var b = badgeOffer();
    if (!b || active) return;
    ensureStyle();
    if (b.kind === "year") loadYear(b, true);
    else renderStory("month", b, closeOverlay);
  }

  /* ALR-21: a new HSK level as a full-screen moment in place of the old
     lesson-end level card. The label is the server's next level
     (`next_level` of the completion); nothing is reported. */
  function levelUp(label) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta"), c = copy();
    label = String(label || "").trim();
    if (!ov || !stage || !cta || !label || active) return false;
    ensureStyle();
    active = { moment: { kind: "level_up", key: "" }, done: function () {}, lit: true, goal: 0, saving: false };
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    hybridOn(true);
    var h = hero("levelUp");
    stage.innerHTML = '<div class="mo mo-hy mo-lv lit' + (h.calm ? " calm" : "") + '" data-card="level-up" style="' + h.vars + '">' + h.html
      + '<div class="mo-yr-big word" role="heading" aria-level="2">' + esc(fill(c.levelUp, { level: label })) + "</div></div>";
    stage.scrollTop = 0;
    ov.classList.remove("mo-nocta");
    setCta(c.levelCta, function () {
      active = null;
      cleanup();
      var App = root.App, streak = root._pendingStreak;
      if (streak && (streak.extended || streak.journey) && Number(streak.now) > 0 && App && App.showStreakScreen) App.showStreakScreen();
      else if (App && App.closeLevelUp) App.closeLevelUp();
    });
    ov.classList.add("on");
    haptic("success");
    try { cta.focus({ preventScroll: true }); } catch (e) {}
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }

  /* ALR-21: a short beat the first time today's XP reaches the daily goal;
     both numbers are the server's (`daily_goal_reached` of the award). */
  function validBeat(beat) {
    return !!(beat && count(beat.goal) > 0 && count(beat.xp) >= count(beat.goal));
  }
  function goalBeat(beat, day) {
    if (!validBeat(beat) || !document.body) return false;
    var key = "daily-goal:" + (ISO_DAY.test(String(day)) ? day : "today");
    if (isHandled(key)) return false;
    markHandled(key);
    ensureStyle();
    var old = el("mo-beat");
    if (old) old.remove();
    var node = document.createElement("div");
    node.id = "mo-beat";
    node.setAttribute("role", "status");
    node.setAttribute("aria-live", "polite");
    node.innerHTML = "<span>" + esc(copy().goalBeat) + "</span><small>" + count(beat.xp) + " / " + count(beat.goal) + " XP</small>";
    node.addEventListener("click", function () { node.remove(); });
    document.body.appendChild(node);
    haptic("success");
    setTimeout(function () { if (node.isConnected) node.remove(); }, 2600);
    return true;
  }

  function homeIdle() {
    if (active || root.SCREEN !== "course" || document.visibilityState !== "visible") return false;
    var NavBack = root.NavBack;
    return !(NavBack && (NavBack.blocked() || NavBack.top()));
  }
  /* The facts are fetched only when the server offers the review (the
     moment once, or the course map badge for the rest of the window). */
  function loadYear(moment, fromBadge) {
    if (typeof root._apiPost !== "function" || loadYear.busy) return;
    var owner = ledger();
    loadYear.busy = true;
    root._apiPost("/api/v3/year-review", {}).then(function (r) {
      return r && r.ok ? r.json() : null;
    }).then(function (j) {
      loadYear.busy = false;
      var review = j && j.ok && j.review;
      if (owner !== ledger() || !review || review.key !== moment.key) return;
      if (!fromBadge && (isHandled(moment.key) || !homeIdle())) return;
      renderStory("year", review, closeOverlay);
    }).catch(function () { loadYear.busy = false; });
  }
  function candidate() {
    if (valid(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return valid(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  /* ---------- «Yangi»: a new entry says so twice, then never again (owner, 2026-12-23) ---------- */
  /* The label slides out from beside the entry and goes back in, once each time the app is opened,
     and only while the entry itself can be seen. It never takes a tap and is not read aloud. */
  var FRESH = { times: 2, wait: 900, seen: 900, hold: 1700, tries: 40 }, told = {}, telling = false;
  function freshStore() { return "hsk_new_label_v1:" + (typeof root.localUserScope === "function" ? root.localUserScope() : "preview"); }
  function freshCounts() { try { return JSON.parse(root.localStorage.getItem(freshStore())) || {}; } catch (e) { return {}; } }
  function freshDay() { return new Date().toDateString(); }
  function freshHtml(key, side) {
    var word = typeof root.courseMessage === "function" ? root.courseMessage("newLabel", "") : "";
    if (!word || told[key] === freshDay() || Number(freshCounts()[key]) >= FRESH.times) return "";
    return '<i class="hsk-ntag' + (side ? " " + side : "") + '" data-ntag="' + esc(key) + '" aria-hidden="true"><b>' + esc(word) + "</b></i>";
  }
  function freshInSight(el) {
    var host = el.closest("button") || el.parentNode, box = host.getBoundingClientRect();
    var x = box.left + box.width / 2, y = box.top + box.height / 2, top = document.elementFromPoint(x, y);
    return document.visibilityState === "visible" && !!top && host.contains(top);
  }
  function freshWatch(el, tries) {
    setTimeout(function () {
      var key = el.dataset.ntag;
      if (!el.isConnected || !el.getClientRects().length || told[key] === freshDay()) return;
      if (telling || !freshInSight(el)) { if (tries < FRESH.tries) freshWatch(el, tries + 1); return; }
      telling = true;
      el.classList.add("on");
      setTimeout(function () {
        /* A screen drawn again at once has taken the label away unseen: the next one tells it. */
        if (!el.isConnected) { telling = false; return; }
        var counts = freshCounts();
        counts[key] = Math.min(FRESH.times, (Number(counts[key]) || 0) + 1);
        told[key] = freshDay();
        try { root.localStorage.setItem(freshStore(), JSON.stringify(counts)); } catch (e) {}
      }, FRESH.seen);
      setTimeout(function () { el.classList.remove("on"); }, FRESH.hold);
      setTimeout(function () { telling = false; if (el.isConnected) el.remove(); }, FRESH.hold + 500);
    }, FRESH.wait);
  }
  /* The label's own tiny animation starts whenever it comes on the screen, so no screen has to call. */
  if (root.document && root.document.addEventListener) root.document.addEventListener("animationstart", function (event) {
    if (event.animationName === "hskNtagHere") freshWatch(event.target, 0);
  });

  watchTop();
  root.HSKMoments = {
    fresh: freshHtml,
    top: top,
    /* Lesson completion response: remember the server's moment, if any. */
    capture: function (gamification) {
      var moment = gamification && gamification.moment;
      pending = valid(moment) || validMilestone(moment) || validFreeze(moment) || validWon(moment) ? moment : null;
      earned = gamification && Number(gamification.freeze_earned) === 1 ? 1 : 0;
      /* ALR-21: today's goal reached by this lesson. */
      if (gamification && validBeat(gamification.daily_goal_reached)) {
        goalBeat(gamification.daily_goal_reached, gamification.local_date);
      }
    },
    /* ALR-21: the lesson that finishes a level, when the next level is open. */
    levelUp: levelUp,
    /* Called by showStreakScreen. Draws the ignition in place of that day's
       flame screen and keeps its `next` path; false leaves the old screen. */
    takeOver: function (next, streak, then) {
      var moment = candidate();
      if (!moment || !streak || Number(streak.now) !== 1) return false;
      return render(moment, { source: streak, done: onward(next, then, streak) });
    },
    /* ALR-16b: every other day the streak grows uses the same layout, lit at
       once, with no swipe and nothing reported to the server. */
    daily: function (next, streak, then) {
      if (!streak || !(streak.extended || streak.journey) || !(Number(streak.now) > 0)) return false;
      /* The lesson that won the lost streak back, on a new day or later on the same one. */
      var won = journey() && wonBack();
      if (won && Number(won.streak) === Number(streak.now) && journey().regained(won, { source: streak, done: leave(next, then) })) return true;
      var reached = milestone();
      /* ALR-18: the day the goal is reached or a record is set replaces the day's line. */
      if (reached && Number(reached.streak) === Number(streak.now)) {
        return renderMilestone(reached, { source: streak, done: onward(next, then, streak) });
      }
      /* ALR-05: the day a freeze kept the streak replaces the day's line. */
      var kept = freezeMoment();
      if (kept && Number(kept.streak) === Number(streak.now)) {
        return renderFreeze(kept, { source: streak, done: onward(next, then, streak) });
      }
      if (streak.journey && journey() && journey().earn(ways(next, then), streak)) return true;
      return !!streak.extended && renderDaily(streak, leave(next, then));
    },
    /* Course home, idle only: a streak started elsewhere (voice, practice,
       the bot) is still marked once. Never during a lesson or a sheet. */
    home: function () {
      var owner = ledger();
      setTimeout(function () {
        if (owner.ready) owner.ready.then(offer);
        else offer();
      }, 900);
      function offer() {
        if (owner !== ledger() || !homeIdle()) return;
        var moment = candidate();
        if (moment) { render(moment, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }
        /* A streak won back elsewhere, then the learner's return after a long pause. */
        var J = journey(), won = J && wonBack();
        if (won && J.regained(won, { source: root.MAP.progress, done: closeOverlay })) return;
        if (J && J.welcome()) return;
        /* ALR-18: a goal reached or a record set elsewhere (voice, practice). */
        var reached = milestone();
        if (reached) { renderMilestone(reached, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }
        /* ALR-05: a freeze used by a lesson elsewhere, then the Pro repair offer. */
        var kept = freezeMoment();
        if (kept) { renderFreeze(kept, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }
        var offer = repairOffer();
        if (offer) { renderRepair(offer); return; }
        /* ALR-19/30: the year in review or the month's recap opens by itself
           once; afterwards the course map badge reopens it (openBadge). */
        var year = root.MAP && root.MAP.progress && root.MAP.progress.moment;
        if (validYear(year) && !isHandled(year.key)) loadYear(year);
        else if (validRecap(year) && !isHandled(year.key)) renderStory("month", year, closeOverlay);
      }
    },
    /* For course-streak.js: the stage and its small helpers. */
    kit: {
      el: el, calm: calm, cue: cue, haptic: haptic, later: later, report: report, handled: isHandled, handle: markHandled, copy: copy, fill: fill,
      hero: hero, flame: function (stage) { return flameSvg(FLAMES[stage] || stage); }, label: dayLabel, week: weekHtml, stage: stageFor,
      button: setCta, share: function (text) { if (text) { var was = active; active = { shareText: text }; share(); active = was; } else showShare(true); },
      goals: renderGoal, finish: finish, bonus: showEarned, open: function () { return active; }, goalList: GOALS
    },
    /* ALR-10: the path chest's freeze reward, in the learner's language. */
    freezeEarned: function () { return copy().freezeEarned; },
    /* ALR-29: the hybrid hero for the lesson end and the chest (course-v3.html). */
    hero: function (name) { return hero(name); },
    hybrid: function (on) { hybridOn(on); },
    _copy: COPY,
    /* Read-only, for tests: which server moments count as goal reached / record. */
    _milestone: { valid: validMilestone },
    /* Read-only, for tests: the freeze moment, the week's ice days, the repair offer. */
    _freeze: { valid: validFreeze, ice: iceDays, repair: validRepair },
    /* ALR-30: the course map badge (year in review or month's recap) and its tap. */
    badgeHtml: badgeHtml,
    openBadge: openBadge,
    /* Read-only, for tests: the story cards, their text and the share line. */
    _story: {
      cards: storyCards, line: lineText, share: function (kind, data, item) { return shareLine({ kind: kind, data: data }, item); },
      period: function (kind, data) { return storyPeriod({ kind: kind, data: data }); }, valid: { year: validYear, recap: validRecap }
    },
    /* Read-only, for tests: the daily goal beat's rule. */
    _beat: { valid: validBeat },
    /* Read-only, for tests: the day's line and label for a streak count. */
    _daily: { line: dailyLine, label: dayLabel }
  };
  /* A fast verified map can render before this optional script arrives.
     Use the same idle/owner/once check; if the map is still loading, its
     normal render will check the home moment when it settles. */
  if (root.MAP && root.MAP.authenticated === true) root.HSKMoments.home();
})(window);
