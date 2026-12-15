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

  var GOALS = [7, 14, 30, 50];
  var SWIPE_PX = 56;
  var TYPE_MS = 42;
  var KEY = /^ignite:(\d{4})-(\d{2})-(\d{2})$/;
  var STORE = "hsk_moments_handled_v2:";
  var YEAR_KEY = /^year:(\d{4})$/;
  /* ALR-20: the week's and the month's recap, offered by the server on the course home. */
  var RECAP_KEY = /^(week:\d{4}-\d{2}-\d{2}|month:\d{4}-\d{2})$/;
  /* ALR-18: goal reached and a new record, decided by the award like the ignition. */
  var MILESTONE_KEY = /^(goal-reached|record):\d{4}-\d{2}-\d{2}:\d{1,4}$/;
  /* ALR-05: a freeze kept the streak; decided by the award like the ignition. */
  var FREEZE_KEY = /^freeze-used:\d{4}-\d{2}-\d{2}$/;
  var ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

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
      year: {
        intro: "{year}-yil natijalaringizni ko'ring!", start: "Boshladik", next: "Davom etish", close: "Yopish",
        days: "Bu yil {n} kun o'qidingiz.", lessons: "{n} ta dars tugatdingiz.", xp: "{n} XP to'pladingiz.",
        words: "{n} ta yangi so'z o'rgandingiz.",
        streak: "{n} kun — bu yilgi eng uzun seriyangiz. Bundan ham uzoqroq bora olasizmi?",
        level: "Hozir siz {level} darajasidasiz.", reveal: "Moment keldi. Natijani ochamizmi?",
        share: "Natijalaringizni ulashing va yangi yilda ham o'qishda davom eting!",
        persona: { lessons: "Dars ustasi", practice: "Mashq chempioni", voice: "Nutq ustasi", streak: "Olov qo'riqchisi" },
        tile: { days: "kun", lessons: "dars", xp: "XP", words: "so'z", streak: "kunlik seriya" },
        shareText: "Xitoy tili, {year}: {line}"
      },
      recap: {
        streak: "{n} kun ketma-ket o'qidingiz.",
        week: { intro: "O'tgan haftangizga nazar tashlaymiz!", days: "O'tgan hafta {n} kun o'qidingiz.",
          closing: "Yangi haftada ham davom etamiz!", shareText: "Xitoy tili, o'tgan hafta: {line}" },
        month: { intro: "O'tgan oyingizga nazar tashlaymiz!", days: "O'tgan oy {n} kun o'qidingiz.",
          closing: "Yangi oyda ham davom etamiz!", shareText: "Xitoy tili, o'tgan oy: {line}" }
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
      year: {
        intro: "Оцените свой прогресс за год!", start: "Поехали", next: "Далее", close: "Закрыть",
        days: ["В этом году вы занимались {n} день.", "В этом году вы занимались {n} дня.", "В этом году вы занимались {n} дней."],
        lessons: ["Вы прошли {n} урок.", "Вы прошли {n} урока.", "Вы прошли {n} уроков."],
        xp: "Вы заработали {n} XP.",
        words: ["Вы выучили {n} новое слово.", "Вы выучили {n} новых слова.", "Вы выучили {n} новых слов."],
        streak: ["{n} день — ваш максимум ударного режима в этом году. Сможете продержаться ещё дольше?",
          "{n} дня — ваш максимум ударного режима в этом году. Сможете продержаться ещё дольше?",
          "{n} дней — ваш максимум ударного режима в этом году. Сможете продержаться ещё дольше?"],
        level: "Сейчас ваш уровень — {level}.", reveal: "Момент настал. Готовы к развязке?",
        share: "Поделитесь своими успехами и продолжайте учёбу в новом году!",
        persona: { lessons: "Мастер уроков", practice: "Чемпион практики", voice: "Мастер речи", streak: "Хранитель огня" },
        tile: { days: ["день", "дня", "дней"], lessons: ["урок", "урока", "уроков"], xp: "XP",
          words: ["слово", "слова", "слов"], streak: ["день подряд", "дня подряд", "дней подряд"] },
        shareText: "Китайский, {year}: {line}"
      },
      recap: {
        streak: ["{n} день подряд без пропусков.", "{n} дня подряд без пропусков.", "{n} дней подряд без пропусков."],
        week: { intro: "Посмотрим на вашу прошлую неделю!",
          days: ["На прошлой неделе вы занимались {n} день.", "На прошлой неделе вы занимались {n} дня.",
            "На прошлой неделе вы занимались {n} дней."],
          closing: "Продолжаем и на новой неделе!", shareText: "Китайский, прошлая неделя: {line}" },
        month: { intro: "Посмотрим на ваш прошлый месяц!",
          days: ["В прошлом месяце вы занимались {n} день.", "В прошлом месяце вы занимались {n} дня.",
            "В прошлом месяце вы занимались {n} дней."],
          closing: "Продолжаем и в новом месяце!", shareText: "Китайский, прошлый месяц: {line}" }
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
      year: {
        intro: "Натиҷаҳои соли {year}-ро бинед!", start: "Оғоз", next: "Идома", close: "Пӯшидан",
        days: "Имсол {n} рӯз хондед.", lessons: "{n} дарс анҷом додед.", xp: "{n} XP ҷамъ кардед.",
        words: "{n} калимаи нав омӯхтед.",
        streak: "{n} рӯз — дарозтарин силсилаи шумо имсол. Боз дуртар рафта метавонед?",
        level: "Ҳоло сатҳи шумо — {level}.", reveal: "Лаҳза расид. Натиҷаро мекушоем?",
        share: "Бо натиҷаҳоятон мубодила кунед ва дар соли нав ҳам хонданро идома диҳед!",
        persona: { lessons: "Устоди дарсҳо", practice: "Қаҳрамони машқ", voice: "Устоди нутқ", streak: "Посбони оташ" },
        tile: { days: "рӯз", lessons: "дарс", xp: "XP", words: "калима", streak: "рӯз пайдарпай" },
        shareText: "Забони чинӣ, {year}: {line}"
      },
      recap: {
        streak: "{n} рӯз пайдарпай хондед.",
        week: { intro: "Ба ҳафтаи гузаштаатон назар мекунем!", days: "Ҳафтаи гузашта {n} рӯз хондед.",
          closing: "Дар ҳафтаи нав ҳам идома медиҳем!", shareText: "Забони чинӣ, ҳафтаи гузашта: {line}" },
        month: { intro: "Ба моҳи гузаштаатон назар мекунем!", days: "Моҳи гузашта {n} рӯз хондед.",
          closing: "Дар моҳи нав ҳам идома медиҳем!", shareText: "Забони чинӣ, моҳи гузашта: {line}" }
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
    ".mo-goal{padding-top:10px;touch-action:pan-y;overflow-y:auto}",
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
    "@media (prefers-reduced-motion:reduce){.mo *,#mo-share,#mo-beat{animation:none!important;transition:none!important}}"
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
    50: ["#E0408A", "#FF4B4B", "#FFB4C2"]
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
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: false, goal: 0, saving: false };
    report(moment.key, "shown");
    var c = copy();
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    stage.innerHTML = igniteHtml(c, 0, 1, c.day, false);
    stage.scrollTop = 0;
    setCta(c.tomorrow, function () {}, true);
    ov.classList.add("on");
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
      play(box, line, c.tomorrow, moment.ask_goal ? renderGoal : function () { finish("close"); });
    }
    if (calm()) {
      light();
      return;
    }
    box.classList.add("firing");
    haptic("light");
    setTimeout(light, 360);
  }

  /* The lit sequence shared by the ignition and every later streak day:
     count roll, label, the panda arrives and types its line, the week, then
     share and the button. */
  function play(box, line, ctaLabel, onCta) {
    haptic("heavy");
    beep([392, 523, 659, 784]);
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
        if (dot) { dot.classList.add("on", "pop"); haptic("light"); beep([784, 1046]); }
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
    if (active && active.moment && active.moment.kind === "goal_reached") return "<span>" + esc(c.pick) + "</span>";
    /* Duolingo's headline shape, honest numbers: the goal is asked only on a
       streak's first day, so reaching n days makes the streak n times longer. */
    return "<span>" + (n ? fill(c.goalIs, { n: Number(n) }) : esc(c.pick)) + "</span>";
  }

  function renderGoal() {
    if (!active) return;
    var c = copy(), moment = active.moment, stage = el("lu-stage");
    var xp = (moment.goal && moment.goal.xp) || {};
    var offered = moment.goal && moment.goal.choices && moment.goal.choices.length
      ? GOALS.filter(function (n) { return moment.goal.choices.indexOf(n) >= 0; }) : GOALS;
    var current = moment.goal && offered.indexOf(moment.goal.current) >= 0 ? moment.goal.current : 0;
    showShare(false);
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
    mid.style.setProperty("--mo-scale", SCALE[n]);
    mid.style.transform = "scale(" + SCALE[n] + ")";
    el("levelup").style.setProperty("--mo-heat", HEAT[n]);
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
    if (ov) {
      ov.classList.remove("mo-mode", "mo-nocta", "mo-yr-on");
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

  /* ALR-16b: the streak label in the course's own plural forms. */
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

  function renderDaily(streak, next) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var n = Number(streak.now), c = copy(), App = root.App, label = dayLabel(n);
    ensureStyle();
    active = {
      moment: { kind: "daily", key: null }, source: streak, lit: true, goal: 0, saving: false,
      shareText: fill(c.shareDay, { n: n, label: label }),
      done: function () {
        if (next === "checkpoint" || next === "next") App.openCheckpointNext();
        else App.closeLevelUp();
      }
    };
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-nocta");
    stage.innerHTML = igniteHtml(c, Math.max(0, n - 1), n, label, true);
    showEarned(stage);
    stage.scrollTop = 0;
    var hero = stage.querySelector(".mo-hero");
    hero.removeAttribute("role");
    hero.removeAttribute("tabindex");
    hero.removeAttribute("aria-label");
    setCta(n > 1 ? c.back : c.tomorrow, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    play(stage.querySelector(".mo"), dailyLine(n), n > 1 ? c.back : c.tomorrow, function () { finish(null); });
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
    stage.innerHTML = igniteHtml(c, Math.max(0, n - 1), n, label, true);
    showEarned(stage);
    stage.scrollTop = 0;
    var hero = stage.querySelector(".mo-hero");
    hero.removeAttribute("role");
    hero.removeAttribute("tabindex");
    hero.removeAttribute("aria-label");
    setCta(c.back, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    play(stage.querySelector(".mo"), c.freezeUsed, c.back, function () { finish("close"); });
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
    stage.innerHTML = igniteHtml(c, n, n, label, false).replace('<div class="mo">', '<div class="mo mo-repair">');
    var box = stage.querySelector(".mo"), hero = stage.querySelector(".mo-hero");
    hero.removeAttribute("role");
    hero.removeAttribute("tabindex");
    hero.removeAttribute("aria-label");
    box.querySelector(".mo-hint").textContent = "";
    box.querySelector(".mo-count").classList.add("roll");
    box.querySelector(".mo-label").classList.add("in");
    box.insertAdjacentHTML("beforeend", '<div class="mo-err" role="status"></div>'
      + '<button type="button" class="mo-later">' + esc(c.later) + "</button>");
    box.querySelector(".mo-say").classList.add("in");
    typeLine(box.querySelector(".mo-bubble"), fill(c.repairLine, { n: n }));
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
        haptic("heavy");
        beep([392, 523, 659, 784]);
        typeLine(box.querySelector(".mo-bubble"), c.repaired);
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
    stage.innerHTML = igniteHtml(c, Math.max(0, n - 1), n, label, true);
    if (xp) {
      stage.querySelector(".mo-label").insertAdjacentHTML("afterend", '<div class="mo-xp">+' + xp + " XP</div>");
      later(function () { var b = stage.querySelector(".mo-xp"); if (b) b.classList.add("in"); }, 800);
    }
    showEarned(stage);
    stage.scrollTop = 0;
    var hero = stage.querySelector(".mo-hero");
    hero.removeAttribute("role");
    hero.removeAttribute("tabindex");
    hero.removeAttribute("aria-label");
    var ctaLabel = more ? c.nextGoal : c.back;
    setCta(ctaLabel, function () {}, true);
    ov.classList.add("on");
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    play(stage.querySelector(".mo"), reached ? c.reached : fill(c.record, { n: n }), ctaLabel,
      more ? renderGoal : function () { finish("close"); });
    return true;
  }
  function milestone() {
    if (validMilestone(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return validMilestone(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  /* ALR-19: the year in review as story cards. Every value comes from the
     server's review (app/services/course_year_review.py); a zero is left out. */
  var storySwipedAt = 0;
  var YEAR_FACTS = [["days", "days"], ["lessons", "lessons"], ["xp", "xp"], ["words", "words"], ["streak", "longest_streak"]];
  var YEAR_POSE = { intro: "happy", days: "talk", lessons: "celebrate", xp: "fly", words: "talk", streak: "roll",
    level: "land", reveal: "talk", persona: "celebrate", share: "happy" };
  var YEAR_BG = { intro: "#1453A3", days: "#0F7D8C", lessons: "#3C7A00", xp: "#B35C00", words: "#7B3FB5",
    streak: "#C2410C", level: "#1D4ED8", reveal: "#131F24", persona: "#7C2D92", share: "#131F24" };

  function validYear(moment) {
    return !!(moment && moment.kind === "year" && typeof moment.key === "string" && YEAR_KEY.test(moment.key));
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
  function yearCards(review) {
    var c = copy().year, cards = [], tiles = [];
    var year = count(review && review.year);
    if (!year) return [];
    cards.push({ card: "intro", big: String(year), line: fill(c.intro, { year: year }) });
    YEAR_FACTS.forEach(function (fact) {
      var n = count(review[fact[1]]);
      if (!n) return;
      cards.push({ card: fact[0], big: String(n), line: fill(form(c[fact[0]], n), { n: n }) });
      if (tiles.length < 4) tiles.push({ card: fact[0], n: n, label: form(c.tile[fact[0]], n) });
    });
    if (review.level) cards.push({ card: "level", big: String(review.level), word: true,
      line: fill(c.level, { level: review.level }) });
    cards.push({ card: "reveal", big: "", line: c.reveal });
    if (c.persona[review.persona]) cards.push({ card: "persona", big: c.persona[review.persona], word: true, line: "" });
    cards.push({ card: "share", big: "", line: c.share, tiles: tiles });
    return cards;
  }
  function yearShareText(review, item) {
    var c = copy().year, line = item.line;
    if (item.card === "share" || item.card === "reveal") {
      line = item.tiles && item.tiles.length ? item.tiles.map(function (t) { return t.n + " " + t.label; }).join(" · ") : "";
    }
    if (item.card === "persona") line = item.big;
    return fill(c.shareText, { year: review.year, line: line });
  }

  function yearHtml(cards, index) {
    var c = copy().year, item = cards[index];
    var bars = cards.map(function (_, i) { return "<i" + (i <= index ? ' class="on"' : "") + "></i>"; }).join("");
    var html = '<div class="mo mo-yr lit" data-card="' + esc(item.card) + '">'
      + '<div class="mo-yr-top"><div class="mo-yr-bars" aria-hidden="true">' + bars + "</div>"
      + '<span class="mo-yr-page">' + (index + 1) + " / " + cards.length + "</span>"
      + '<button type="button" class="mo-yr-x" aria-label="' + esc(c.close) + '">×</button></div>';
    if (item.big) html += '<div class="mo-yr-big' + (item.word ? " word" : "") + '">' + esc(item.big) + "</div>";
    if (item.line) html += '<div class="mo-say in"><div class="mo-bubble" aria-live="polite"></div></div>';
    html += '<div class="mo-yr-pd" aria-hidden="true">' + panda(YEAR_POSE[item.card] || "happy") + "</div>";
    if (item.card === "reveal") {
      html += '<div class="mo-hint">' + esc(copy().swipe) + "</div>"
        + '<svg class="mo-chev" width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg>';
    }
    if (item.tiles && item.tiles.length) {
      html += '<div class="mo-yr-tiles">' + item.tiles.map(function (t) {
        return '<div class="mo-yr-tile"><b>' + esc(t.n) + "</b><span>" + esc(t.label) + "</span></div>";
      }).join("") + "</div>";
    }
    return html + "</div>";
  }

  function yearShow(index) {
    if (!active || !active.cards) return;
    var cards = active.cards, item = cards[index], ov = el("levelup"), stage = el("lu-stage"), c = copy().year;
    if (!item) return;
    active.index = index;
    active.shareText = (active.shareFor || yearShareText)(active.review, item);
    active.onShare = function () { report(active.moment.key, "share", null, item.card); };
    ov.style.setProperty("--mo-yr-bg", YEAR_BG[item.card] || "#131F24");
    stage.innerHTML = yearHtml(cards, index);
    stage.scrollTop = 0;
    var box = stage.querySelector(".mo-yr");
    box.querySelector(".mo-yr-x").addEventListener("click", function (event) {
      event.stopPropagation();
      yearFinish("close");
    });
    box.addEventListener("click", function () { if (Date.now() - storySwipedAt > 450) yearStep(1); });
    bindStorySwipe(box);
    var bubble = box.querySelector(".mo-bubble");
    if (bubble) typeLine(bubble, item.line);
    showShare(true);
    if (item.card === "reveal") {
      ov.classList.add("mo-nocta");
      setCta(c.next, function () {}, true);
    } else {
      ov.classList.remove("mo-nocta");
      var last = index === cards.length - 1;
      setCta(index === 0 ? c.start : c.next, function () { if (last) yearFinish("done"); else yearStep(1); });
    }
    haptic("light");
  }
  function yearStep(delta) {
    if (!active || !active.cards) return;
    var next = active.index + delta;
    if (next < 0) return;
    if (next >= active.cards.length) { yearFinish("done"); return; }
    yearShow(next);
  }
  function bindStorySwipe(box) {
    var start = null;
    box.addEventListener("pointerdown", function (event) { start = { x: event.clientX, y: event.clientY }; });
    box.addEventListener("pointerup", function (event) {
      if (!start) return;
      var dx = event.clientX - start.x, dy = event.clientY - start.y;
      start = null;
      if (Math.abs(dx) < SWIPE_PX && Math.abs(dy) < SWIPE_PX) return;
      storySwipedAt = Date.now();
      if (dx >= SWIPE_PX && Math.abs(dx) > Math.abs(dy)) yearStep(-1);
      else yearStep(1);
    });
    box.addEventListener("pointercancel", function () { start = null; });
  }
  function yearFinish(action) {
    if (!active || !active.cards) return;
    var key = active.moment.key, item = active.cards[active.index], done = active.done;
    active = null;
    report(key, action, null, item && item.card);
    cleanup();
    done();
  }
  function renderYear(review, done) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var cards = yearCards(review);
    if (cards.length < 3) return false;
    ensureStyle();
    markHandled(review.key);
    active = { moment: { kind: "year", key: review.key }, review: review, cards: cards, index: 0,
      done: done, lit: true, goal: 0, saving: false };
    report(review.key, "shown", null, "intro");
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-yr-on");
    yearShow(0);
    ov.classList.add("on");
    try { el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }
  /* ALR-20: the week's or the month's recap; its facts come with the home's
     moment (app/services/course_recap.py), so nothing is fetched. */
  function validRecap(moment) {
    if (!moment || moment.kind !== "recap" || typeof moment.key !== "string" || !RECAP_KEY.test(moment.key)) return false;
    if ((moment.period !== "week" && moment.period !== "month") || moment.key.indexOf(moment.period + ":") !== 0) return false;
    return ISO_DAY.test(String(moment.start)) && ISO_DAY.test(String(moment.end));
  }
  function recapLabel(moment) {
    var a = String(moment.start).split("-"), b = String(moment.end).split("-");
    if (moment.period === "month") return a[1] + "." + a[0];
    return a[2] + "." + a[1] + "–" + b[2] + "." + b[1];
  }
  function recapCards(moment) {
    if (!validRecap(moment)) return [];
    var y = copy().year, r = copy().recap, c = r[moment.period], cards = [], tiles = [];
    cards.push({ card: "intro", big: recapLabel(moment), word: true, line: c.intro });
    YEAR_FACTS.forEach(function (fact) {
      var n = count(moment[fact[1]]);
      if (!n || (fact[0] === "streak" && n < 2)) return;
      var line = fact[0] === "days" ? c.days : fact[0] === "streak" ? r.streak : y[fact[0]];
      cards.push({ card: fact[0], big: String(n), line: fill(form(line, n), { n: n }) });
      if (tiles.length < 4) tiles.push({ card: fact[0], n: n, label: form(y.tile[fact[0]], n) });
    });
    cards.push({ card: "share", big: "", line: c.closing, tiles: tiles });
    return cards;
  }
  function recapShareText(moment, item) {
    var c = copy().recap[moment.period], line = item.line;
    if (item.card === "share") {
      line = item.tiles && item.tiles.length ? item.tiles.map(function (t) { return t.n + " " + t.label; }).join(" · ") : "";
    }
    if (item.card === "intro") line = item.big;
    return fill(c.shareText, { line: line });
  }
  function renderRecap(moment, done) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    var cards = recapCards(moment);
    if (cards.length < 3) return false;
    ensureStyle();
    markHandled(moment.key);
    active = { moment: { kind: "recap", key: moment.key }, review: moment, cards: cards, index: 0,
      shareFor: recapShareText, done: done, lit: true, goal: 0, saving: false };
    report(moment.key, "shown", null, "intro");
    ov.classList.remove("cine", "flying", "sales-bridge");
    ov.classList.add("mo-mode", "mo-yr-on");
    yearShow(0);
    ov.classList.add("on");
    try { el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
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
    ov.classList.add("mo-mode", "mo-yr-on", "mo-nocta");
    ov.style.setProperty("--mo-yr-bg", "#1D4ED8");
    stage.innerHTML = '<div class="mo mo-yr mo-lv lit" data-card="level-up">'
      + '<div class="mo-yr-big word" role="heading" aria-level="2">' + esc(fill(c.levelUp, { level: label })) + "</div>"
      + '<div class="mo-yr-pd" aria-hidden="true">' + panda("celebrate") + "</div></div>";
    stage.scrollTop = 0;
    ov.classList.remove("mo-nocta");
    setCta(c.levelCta, function () {
      active = null;
      cleanup();
      var App = root.App, streak = root._pendingStreak;
      if (streak && streak.extended && Number(streak.now) > 0 && App && App.showStreakScreen) App.showStreakScreen();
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
  /* The facts are fetched only when the server offers the moment. */
  function loadYear(moment) {
    if (typeof root._apiPost !== "function" || loadYear.busy) return;
    var owner = ledger();
    loadYear.busy = true;
    root._apiPost("/api/v3/year-review", {}).then(function (r) {
      return r && r.ok ? r.json() : null;
    }).then(function (j) {
      loadYear.busy = false;
      var review = j && j.ok && j.review;
      if (owner !== ledger() || !review || review.key !== moment.key || isHandled(moment.key) || !homeIdle()) return;
      renderYear(review, closeOverlay);
    }).catch(function () { loadYear.busy = false; });
  }

  function candidate() {
    if (valid(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return valid(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  root.HSKMoments = {
    /* Lesson completion response: remember the server's moment, if any. */
    capture: function (gamification) {
      var moment = gamification && gamification.moment;
      pending = valid(moment) || validMilestone(moment) || validFreeze(moment) ? moment : null;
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
    takeOver: function (next, streak) {
      var moment = candidate();
      if (!moment || !streak || Number(streak.now) !== 1) return false;
      var App = root.App;
      return render(moment, {
        source: streak,
        done: function () {
          if (next === "checkpoint" || next === "next") App.openCheckpointNext();
          else App.closeLevelUp();
        }
      });
    },
    /* ALR-16b: every other day the streak grows uses the same layout, lit at
       once, with no swipe and nothing reported to the server. */
    daily: function (next, streak) {
      if (!streak || !streak.extended || !(Number(streak.now) > 0)) return false;
      var App = root.App, reached = milestone();
      /* ALR-18: the day the goal is reached or a record is set replaces the day's line. */
      if (reached && Number(reached.streak) === Number(streak.now)) {
        return renderMilestone(reached, {
          source: streak,
          done: function () {
            if (next === "checkpoint" || next === "next") App.openCheckpointNext();
            else App.closeLevelUp();
          }
        });
      }
      /* ALR-05: the day a freeze kept the streak replaces the day's line. */
      var kept = freezeMoment();
      if (kept && Number(kept.streak) === Number(streak.now)) {
        return renderFreeze(kept, {
          source: streak,
          done: function () {
            if (next === "checkpoint" || next === "next") App.openCheckpointNext();
            else App.closeLevelUp();
          }
        });
      }
      return renderDaily(streak, next);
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
        /* ALR-18: a goal reached or a record set elsewhere (voice, practice). */
        var reached = milestone();
        if (reached) { renderMilestone(reached, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }
        /* ALR-05: a freeze used by a lesson elsewhere, then the Pro repair offer. */
        var kept = freezeMoment();
        if (kept) { renderFreeze(kept, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }
        var offer = repairOffer();
        if (offer) { renderRepair(offer); return; }
        /* ALR-19: the year in review, offered by the server on the course home only. */
        var year = root.MAP && root.MAP.progress && root.MAP.progress.moment;
        if (validYear(year) && !isHandled(year.key)) loadYear(year);
        /* ALR-20: otherwise the week's or the month's recap. */
        else if (validRecap(year) && !isHandled(year.key)) renderRecap(year, closeOverlay);
      }
    },
    /* ALR-10: the path chest's freeze reward, in the learner's language. */
    freezeEarned: function () { return copy().freezeEarned; },
    _copy: COPY,
    /* Read-only, for tests: which server moments count as goal reached / record. */
    _milestone: { valid: validMilestone },
    /* Read-only, for tests: the freeze moment, the week's ice days, the repair offer. */
    _freeze: { valid: validFreeze, ice: iceDays, repair: validRepair },
    /* Read-only, for tests: the story cards and share text for a review. */
    _year: { cards: yearCards, shareText: yearShareText },
    /* Read-only, for tests: the recap's story cards and share text. */
    _recap: { valid: validRecap, cards: recapCards, shareText: recapShareText },
    /* Read-only, for tests: the daily goal beat's rule. */
    _beat: { valid: validBeat },
    /* Read-only, for tests: the day's line and label for a streak count. */
    _daily: { line: dailyLine, label: dayLabel }
  };
})(window);
