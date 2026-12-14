(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search || "");
  var isDesktop =
    params.get("desktop") === "1" ||
    Boolean(window.__TAURI__ || window.__TAURI_INTERNALS__);
  var focusProfileDownload = params.get("desktop_download") === "1";
  var promoRoot = document.getElementById("pomp-desktop-promo-root");
  if (!promoRoot && document.body) {
    promoRoot = document.createElement("div");
    promoRoot.id = "pomp-desktop-promo-root";
    promoRoot.hidden = true;
    document.body.appendChild(promoRoot);
  }
  var destinationRoot = document.getElementById(
    "pomp-desktop-destination-root"
  );
  if (!destinationRoot && document.body) {
    destinationRoot = document.createElement("div");
    destinationRoot.id = "pomp-desktop-destination-root";
    destinationRoot.hidden = true;
    document.body.appendChild(destinationRoot);
  }
  var REQUEST_TIMEOUT_MS = 18000;
  var STATUS_ENDPOINT = "/api/v3/desktop-download/status";
  var REQUEST_ENDPOINT = "/api/v3/desktop-download/request";
  var STARTED_ENDPOINT = "/api/v3/desktop-download/started";
  var PROMO_SOURCES = ["home_prompt", "lesson_end_promo", "ad_promo"];
  var ENTRY_SOURCES = ["profile"].concat(PROMO_SOURCES);
  var DEFAULT_PROMO_COOLDOWN_DAYS = 14;
  var DEFAULT_HOME_PROMPT_DAILY_LIMIT = 3;
  /* Bitta sessiyada bitta promo — lekin dars yakuni ustun.
     "Mini App ochilganda" promosi har ochilishda, dars yakunidagisi esa
     odam darsni tugatgandan KEYIN chiqadi, ya'ni har doim kechroq. Bitta
     umumiy "ko'rildi" bayrog'i bilan birinchisi ikkinchisining navbatini
     doim yeb qo'yardi va dars yakunidagi promo amalda hech qachon
     ko'rinmasdi. Shuning uchun sessiya o'rni SHU joyga bo'shatiladi: u
     o'rinni bir marta egallay oladi, undan keyin sessiya yopiladi. */
  var PROMO_PRIORITY_SOURCE = "lesson_end_promo";
  /* iPhone has no native app: its target is the learner PWA, reached through
     a one-time sign-in link (docs/TELEGRAM_PWA_ANDROID_HANDOFF_CONTEXT.md). */
  var APP_PROMO_PLATFORMS = ["macos", "windows", "android", "ios"];
  var PWA_HANDOFF_ENDPOINT = "/api/v3/pwa-auth/handoff/start";
  var ANDROID_PLAY_PACKAGE = "com.pomp.hskai";

  var COPY = (window.HSKAILocaleMap||function(_,fallback){return fallback})("ui.desktop_download.COPY.copy1",{
    uz: {
      eyebrow: "HSK AI · ilovalar",
      cardTitle: "HSK AI ilovalari",
      appsPage: "Ilovalarni yuklab olish",
      previewTranslation: "o‘rganmoq",
      preparing:
        "Yuklash fayllari tayyorlanmoqda. Tez orada tugmalar faollashadi.",
      availabilityError:
        "Yuklash holatini tekshirib bo‘lmadi. Internetni tekshirib, qayta urining.",
      retryStatus: "Qayta tekshirish",
      checkingStatus: "Tekshirilmoqda…",
      promoTitle: "HSK AI ilovasini o‘rnating",
      promoBody:
        "Android, MacBook yoki Windows — qurilmangizni tanlang. Progress hamma joyda bir xil.",
      bigScreen: "Katta ekran",
      autoUpdate: "Auto update",
      sharedProgress: "Progress saqlanadi",
      mac: "MacBook",
      windows: "Windows",
      android: "Android",
      ios: "Apple",
      macUnavailable: "MacBook — tez orada",
      windowsUnavailable: "Windows — tez orada",
      androidUnavailable: "Android — tez orada",
      iosUnavailable: "Apple — tez orada",
      recommended: "Mos",
      dismiss: "Keyinroq",
      close: "Oynani yopish",
      adEntry: "HSK AI ilovasini olish",
      adEntrySub: "Android · Mac · Windows",
      sendingShort: "Tayyorlanmoqda…",
      sending: "Yuklash sayti tayyorlanmoqda…",
      sendingToChat: "Fayl chatga yuborilmoqda…",
      chatSendFailed: "Faylni chatga yuborib bo‘lmadi. Qayta urinib ko‘ring.",
      telegramRequired: "Mini Appni bot ichidan qayta oching.",
      releaseUnavailable: "Bu platforma uchun yuklash hozircha mavjud emas.",
      rateLimited: "Ko‘p urinish bo‘ldi. Birozdan keyin qayta urinib ko‘ring.",
      messageFailed: "Faylni ochib bo‘lmadi. Qayta urinib ko‘ring.",
      requestTimeout: "Server vaqtida javob bermadi. Qayta urinib ko‘ring.",
      networkError: "Server bilan aloqa bo‘lmadi. Internetni tekshirib, qayta urinib ko‘ring.",
      invalidDownload: "Server xavfsiz yuklash manzilini qaytarmadi.",
      destinationTitle: "{platform} faylini qayerda ochamiz?",
      destinationBody:
        "Installer linkini shu qurilmada oching yoki kompyuteringizga xavfsiz yuboring.",
      destinationMobileIntro:
        "Kompyuterda ochish uchun eng qulay usulni tanlang.",
      destinationMobileBody:
        "DMG/EXE’ni telefonda yuklasangiz, u Downloads yoki Fayllar ichiga tushadi. Kompyuterda ochish uchun ulashish yoki linkni tanlang.",
      directTitle: "Shu qurilmada ochish",
      directBody: "Yuklash sayti hozir ochiladi",
      directMobileTitle: "Telefonda yuklash sahifasini ochish",
      directMobileBody:
        "Saytda yuklasangiz, fayl telefonning Downloads yoki Fayllar papkasiga saqlanadi",
      shareTitle: "AirDrop yoki ulashish",
      shareBody: "Telefonning ulashish oynasini ochadi",
      shareRecommended: "Eng qulay",
      copyTitle: "Linkni nusxalash",
      copyBody: "Kompyuter brauzeriga qo‘yib oching",
      cancel: "Bekor qilish",
      shareCancelled: "Ulashish bekor qilindi. Boshqa usulni tanlashingiz mumkin.",
      copyFailed: "Avtomatik nusxalanmadi. Quyidagi linkni belgilang va nusxalang.",
      manualLinkLabel: "Kompyuterda ochiladigan xavfsiz link",
      successTitle: "Yuklash sayti ochildi",
      successBody:
        "Sayt operatsion tizimingizga mos DMG yoki EXE faylni va o‘rnatish qadamlarini ko‘rsatadi.",
      shareSuccessTitle: "Link ulashildi",
      shareSuccessBody:
        "Kompyuteringizda linkni oching va mos DMG yoki EXE faylni yuklang.",
      copySuccessTitle: "Link nusxalandi",
      copySuccessBody:
        "Linkni kompyuter brauzeriga qo‘ying. Yuklash sahifasi darhol ochiladi.",
      successAction: "Tushunarli"
    },
    ru: {
      eyebrow: "HSK AI · приложения",
      cardTitle: "Приложения HSK AI",
      appsPage: "Скачать приложения",
      previewTranslation: "учиться",
      preparing:
        "Файлы загрузки готовятся. Кнопки станут активны в ближайшее время.",
      availabilityError:
        "Не удалось проверить загрузку. Проверьте интернет и повторите.",
      retryStatus: "Проверить снова",
      checkingStatus: "Проверяем…",
      promoTitle: "Установите приложение HSK AI",
      promoBody:
        "Android, MacBook или Windows — выберите устройство. Прогресс везде один.",
      bigScreen: "Большой экран",
      autoUpdate: "Автообновление",
      sharedProgress: "Общий прогресс",
      mac: "MacBook",
      windows: "Windows",
      android: "Android",
      ios: "Apple",
      macUnavailable: "MacBook — скоро",
      windowsUnavailable: "Windows — скоро",
      androidUnavailable: "Android — скоро",
      iosUnavailable: "Apple — скоро",
      recommended: "Подходит",
      dismiss: "Позже",
      close: "Закрыть окно",
      adEntry: "Скачать приложение HSK AI",
      adEntrySub: "Android · Mac · Windows",
      sendingShort: "Готовим…",
      sending: "Готовим страницу загрузки…",
      sendingToChat: "Отправляем файл в чат…",
      chatSendFailed: "Не удалось отправить файл в чат. Попробуйте ещё раз.",
      telegramRequired: "Откройте Mini App заново из бота.",
      releaseUnavailable: "Загрузка для этой платформы пока недоступна.",
      rateLimited: "Слишком много попыток. Попробуйте немного позже.",
      messageFailed: "Не удалось открыть файл. Попробуйте ещё раз.",
      requestTimeout: "Сервер не ответил вовремя. Попробуйте ещё раз.",
      networkError: "Нет связи с сервером. Проверьте интернет и попробуйте снова.",
      invalidDownload: "Сервер не вернул безопасный адрес загрузки.",
      destinationTitle: "Где открыть файл для {platform}?",
      destinationBody:
        "Откройте установщик на этом устройстве или безопасно отправьте ссылку на компьютер.",
      destinationMobileIntro:
        "Выберите удобный способ открыть установщик на компьютере.",
      destinationMobileBody:
        "Если скачать DMG/EXE на телефоне, файл попадёт в Загрузки или Файлы. Для компьютера выберите отправку или копирование ссылки.",
      directTitle: "Открыть на этом устройстве",
      directBody: "Страница загрузки откроется сейчас",
      directMobileTitle: "Открыть загрузку на телефоне",
      directMobileBody:
        "После загрузки файл сохранится в папке Загрузки или Файлы телефона",
      shareTitle: "AirDrop или поделиться",
      shareBody: "Откроется системное меню отправки",
      shareRecommended: "Удобнее всего",
      copyTitle: "Скопировать ссылку",
      copyBody: "Вставьте её в браузере компьютера",
      cancel: "Отмена",
      shareCancelled: "Отправка отменена. Можно выбрать другой способ.",
      copyFailed: "Не удалось скопировать автоматически. Выделите ссылку ниже и скопируйте.",
      manualLinkLabel: "Безопасная ссылка для компьютера",
      successTitle: "Страница загрузки открыта",
      successBody:
        "На странице показан подходящий DMG или EXE и точные шаги установки.",
      shareSuccessTitle: "Ссылка отправлена",
      shareSuccessBody:
        "Откройте ссылку на компьютере и скачайте подходящий DMG или EXE.",
      copySuccessTitle: "Ссылка скопирована",
      copySuccessBody:
        "Вставьте ссылку в браузер компьютера — страница загрузки откроется сразу.",
      successAction: "Понятно"
    },
    tj: {
      eyebrow: "HSK AI · барномаҳо",
      cardTitle: "Барномаҳои HSK AI",
      appsPage: "Боргирии барномаҳо",
      previewTranslation: "омӯхтан",
      preparing:
        "Файлҳои боргирӣ омода мешаванд. Тугмаҳо ба наздикӣ фаъол мешаванд.",
      availabilityError:
        "Ҳолати боргирӣ санҷида нашуд. Интернетро санҷида, боз кӯшиш кунед.",
      retryStatus: "Боз санҷидан",
      checkingStatus: "Санҷида мешавад…",
      promoTitle: "Барномаи HSK AI-ро насб кунед",
      promoBody:
        "Android, MacBook ё Windows — дастгоҳи худро интихоб кунед. Пешрафт ҳама ҷо як аст.",
      bigScreen: "Экрани калон",
      autoUpdate: "Навсозии автоматӣ",
      sharedProgress: "Пешрафти умумӣ",
      mac: "MacBook",
      windows: "Windows",
      android: "Android",
      ios: "Apple",
      macUnavailable: "MacBook — ба наздикӣ",
      windowsUnavailable: "Windows — ба наздикӣ",
      androidUnavailable: "Android — ба наздикӣ",
      iosUnavailable: "Apple — ба наздикӣ",
      recommended: "Мувофиқ",
      dismiss: "Баъдтар",
      close: "Пӯшидани равзана",
      adEntry: "Гирифтани барномаи HSK AI",
      adEntrySub: "Android · Mac · Windows",
      sendingShort: "Омода мешавад…",
      sending: "Саҳифаи боргирӣ омода мешавад…",
      sendingToChat: "Файл ба чат фиристода мешавад…",
      chatSendFailed: "Файл ба чат фиристода нашуд. Боз кӯшиш кунед.",
      telegramRequired: "Mini App-ро аз дохили бот аз нав кушоед.",
      releaseUnavailable: "Боргирӣ барои ин платформа ҳоло дастрас нест.",
      rateLimited: "Кӯшишҳо зиёд шуданд. Каме баъд боз санҷед.",
      messageFailed: "Файл кушода нашуд. Боз кӯшиш кунед.",
      requestTimeout: "Сервер сари вақт ҷавоб надод. Боз кӯшиш кунед.",
      networkError: "Бо сервер алоқа нест. Интернетро санҷида, боз кӯшиш кунед.",
      invalidDownload: "Сервер суроғаи бехатари боргириро барнагардонд.",
      destinationTitle: "Файли {platform}-ро дар куҷо мекушоем?",
      destinationBody:
        "Насбкунандаро дар ҳамин дастгоҳ кушоед ё пайвандро бехатар ба компютер фиристед.",
      destinationMobileIntro:
        "Роҳи қулайи кушодан дар компютерро интихоб кунед.",
      destinationMobileBody:
        "Агар DMG/EXE-ро дар телефон бор кунед, файл ба Downloads ё Files меафтад. Барои компютер фиристодан ё нусхаи пайвандро интихоб кунед.",
      directTitle: "Дар ҳамин дастгоҳ кушодан",
      directBody: "Саҳифаи боргирӣ ҳозир кушода мешавад",
      directMobileTitle: "Боргириро дар телефон кушодан",
      directMobileBody:
        "Баъди боргирӣ файл дар Downloads ё Files-и телефон мемонад",
      shareTitle: "AirDrop ё фиристодан",
      shareBody: "Равзанаи системавии фиристодан кушода мешавад",
      shareRecommended: "Қулайтарин",
      copyTitle: "Нусхаи пайванд",
      copyBody: "Дар браузери компютер гузошта кушоед",
      cancel: "Бекор кардан",
      shareCancelled: "Фиристодан бекор шуд. Роҳи дигарро интихоб карда метавонед.",
      copyFailed: "Худкор нусха нашуд. Пайванди поёнро интихоб карда нусха гиред.",
      manualLinkLabel: "Пайванди бехатар барои компютер",
      successTitle: "Саҳифаи боргирӣ кушода шуд",
      successBody:
        "Саҳифа DMG ё EXE-и мувофиқ ва қадамҳои дақиқи насбро нишон медиҳад.",
      shareSuccessTitle: "Пайванд фиристода шуд",
      shareSuccessBody:
        "Пайвандро дар компютер кушоед ва DMG ё EXE-и мувофиқро бор кунед.",
      copySuccessTitle: "Пайванд нусха шуд",
      copySuccessBody:
        "Пайвандро дар браузери компютер гузоред. Саҳифаи боргирӣ кушода мешавад.",
      successAction: "Фаҳмо"
    }
  });

  var ANDROID_PROMO_COPY = (window.HSKAILocaleMap||function(_,fallback){return fallback})("ui.desktop_download.ANDROID_PROMO_COPY.copy1",{
    uz: {
      course: {
        eyebrow: "HSK AI · Android",
        title: "HSK AI’ni bir bosishda oching",
        body: "Har safar Telegram → bot → Mini App orqali kirish shart emas. Android ilovasini to‘g‘ridan-to‘g‘ri oching. Ayrim funksiyalar internetsiz ham ishlaydi.",
        benefits: [["device-mobile", "Alohida ilova"], ["wifi-off", "Ayrim funksiyalar offline"], ["arrows-exchange", "Progress saqlanadi"]]
      },
      mashq: {
        eyebrow: "HSK AI · Android",
        title: "Mashq ichida AI yordamchi",
        body: "Android ilovada mashqdan chiqmasdan AI’dan savol so‘rang va aynan shu mashq bo‘yicha tushuntirish oling.",
        benefits: [["sparkles", "AI mashq ichida"], ["message-circle", "Darhol savol bering"], ["arrows-exchange", "Progress saqlanadi"]]
      },
      voice: {
        eyebrow: "HSK AI · Android",
        title: "AI Voice’ni to‘g‘ridan-to‘g‘ri oching",
        body: "Telegram va Mini App’ni alohida ochib yurmasdan Android ilovadan AI Voice mashqiga kiring.",
        benefits: [["microphone-2", "AI Voice"], ["device-mobile", "Alohida ilova"], ["arrows-exchange", "Progress saqlanadi"]]
      },
      dictionary: {
        eyebrow: "HSK AI · Android",
        title: "Lug‘at Android’da qulayroq",
        body: "Ieroglifni barmoq bilan yozib mashq qiling va lug‘atdan internet bo‘lmasa ham foydalaning.",
        benefits: [["pencil", "Qo‘lda yozish"], ["wifi-off", "To‘liq offline lug‘at"], ["book-2", "Misollar va yozish tartibi"]]
      },
      lesson_end: {
        eyebrow: "HSK AI · Android",
        title: "Xatoni shu zahoti tushuning",
        body: "Android ilovada xato qilgan zahoti AI’dan «Xatoyim nimada?» deb so‘rang — u xatoni real misollar bilan tushuntiradi.",
        benefits: [["message-circle", "AI xatoni tahlil qiladi"], ["bulb", "Real misollar"], ["arrows-exchange", "Progress saqlanadi"]]
      }
    },
    ru: {
      course: {
        eyebrow: "HSK AI · Android",
        title: "Открывайте HSK AI одним нажатием",
        body: "Не нужно каждый раз открывать Telegram → бот → Mini App. Запускайте Android-приложение напрямую. Часть функций работает без интернета.",
        benefits: [["device-mobile", "Отдельное приложение"], ["wifi-off", "Часть функций офлайн"], ["arrows-exchange", "Прогресс сохраняется"]]
      },
      mashq: {
        eyebrow: "HSK AI · Android",
        title: "AI-помощник прямо в упражнении",
        body: "В Android-приложении можно не выходить из упражнения: спросите AI и получите объяснение именно по текущему заданию.",
        benefits: [["sparkles", "AI внутри упражнения"], ["message-circle", "Спросить сразу"], ["arrows-exchange", "Прогресс сохраняется"]]
      },
      voice: {
        eyebrow: "HSK AI · Android",
        title: "Открывайте AI Voice напрямую",
        body: "Переходите к AI Voice прямо из Android-приложения, без отдельного открытия Telegram и Mini App.",
        benefits: [["microphone-2", "AI Voice"], ["device-mobile", "Отдельное приложение"], ["arrows-exchange", "Прогресс сохраняется"]]
      },
      dictionary: {
        eyebrow: "HSK AI · Android",
        title: "Словарь удобнее в Android-приложении",
        body: "Тренируйте написание иероглифов пальцем и пользуйтесь словарём даже без интернета.",
        benefits: [["pencil", "Письмо от руки"], ["wifi-off", "Словарь полностью офлайн"], ["book-2", "Примеры и порядок черт"]]
      },
      lesson_end: {
        eyebrow: "HSK AI · Android",
        title: "Разберите ошибку сразу",
        body: "Сразу после ошибки спросите AI «В чём моя ошибка?» — Android-приложение объяснит её на реальных примерах.",
        benefits: [["message-circle", "AI разбирает ошибку"], ["bulb", "Реальные примеры"], ["arrows-exchange", "Прогресс сохраняется"]]
      }
    },
    tj: {
      course: {
        eyebrow: "HSK AI · Android",
        title: "HSK AI-ро бо як пахш кушоед",
        body: "Ҳар дафъа Telegram → бот → Mini App кушодан шарт нест. Барномаи Android-ро мустақим кушоед. Баъзе имкониятҳо бе интернет ҳам кор мекунанд.",
        benefits: [["device-mobile", "Барномаи алоҳида"], ["wifi-off", "Баъзе имкониятҳо офлайн"], ["arrows-exchange", "Пешрафт нигоҳ дошта мешавад"]]
      },
      mashq: {
        eyebrow: "HSK AI · Android",
        title: "AI дар дохили худи машқ",
        body: "Дар барномаи Android аз машқ набаромада ба AI савол диҳед ва шарҳи айнан ҳамин машқро гиред.",
        benefits: [["sparkles", "AI дар дохили машқ"], ["message-circle", "Дарҳол савол диҳед"], ["arrows-exchange", "Пешрафт нигоҳ дошта мешавад"]]
      },
      voice: {
        eyebrow: "HSK AI · Android",
        title: "AI Voice-ро мустақим кушоед",
        body: "Бе кушодани алоҳидаи Telegram ва Mini App, ба AI Voice мустақим аз барномаи Android гузаред.",
        benefits: [["microphone-2", "AI Voice"], ["device-mobile", "Барномаи алоҳида"], ["arrows-exchange", "Пешрафт нигоҳ дошта мешавад"]]
      },
      dictionary: {
        eyebrow: "HSK AI · Android",
        title: "Луғат дар Android қулайтар аст",
        body: "Иероглифро бо ангушт навишта машқ кунед ва аз луғат ҳатто бе интернет истифода баред.",
        benefits: [["pencil", "Навиштан бо даст"], ["wifi-off", "Луғати пурра офлайн"], ["book-2", "Мисолҳо ва тартиби хатҳо"]]
      },
      lesson_end: {
        eyebrow: "HSK AI · Android",
        title: "Хаторо ҳамон лаҳза фаҳмед",
        body: "Ҳамин ки хато кардед, аз AI «Хатоям дар чист?» пурсед — барномаи Android онро бо мисолҳои воқеӣ мефаҳмонад.",
        benefits: [["message-circle", "AI хаторо таҳлил мекунад"], ["bulb", "Мисолҳои воқеӣ"], ["arrows-exchange", "Пешрафт нигоҳ дошта мешавад"]]
      }
    }
  });

  var state = {
    availabilityLoaded: false,
    availabilityLoading: false,
    availabilityError: false,
    enabled: false,
    platforms: { macos: false, windows: false, android: false, ios: false },
    platformTargets: { macos: true, windows: true, android: true, ios: false },
    transferUrls: { macos: "", windows: "" },
    androidPlayUrl: "",
    iphoneHandoff: { url: "", expiresAt: 0 },
    runtimeUnavailable: { macos: false, windows: false, android: false, ios: true },
    promoEligible: false,
    promoReason: "",
    autoTargetPlatform: "",
    promoCooldownDays: null,
    homePromptDailyLimit: DEFAULT_HOME_PROMPT_DAILY_LIMIT,
    promoPlacements: {
      home_prompt: false,
      lesson_end_promo: false,
      ad_promo: false
    },
    promoMedia: { url: "", type: "" },
    pendingPlatform: "",
    pendingEventIds: {},
    errorCode: "",
    promoOpen: false,
    sessionPromoSource: "",
    promoTimer: 0,
    queuedPromo: null,
    queuedPromoTimer: 0,
    activePromoSource: "",
    activePromoMeta: {},
    previousFocus: null,
    profileFocusDone: false,
    lastPlatform: "",
    destinationOpen: false,
    destinationPlatform: "",
    destinationSource: "",
    destinationPreviousFocus: null,
    pendingDestination: "",
    destinationMessage: "",
    destinationMessageKind: "",
    manualTransferUrl: "",
    adPromoMounts: [],
    entrySeen: {}
  };

  function language() {
    var value =
      (typeof window.LANG === "string" && window.LANG) ||
      params.get("lang") ||
      "ru";
    return COPY[value] ? value : "ru";
  }

  function text() {
    return COPY[language()];
  }

  function promoContext(source, meta) {
    var data = meta && typeof meta === "object" ? meta : {};
    var explicit = String(data.context || data.promo_context || "").toLowerCase();
    if (["course", "mashq", "voice", "dictionary", "lesson_end"].indexOf(explicit) >= 0) {
      return explicit;
    }
    if (
      source === "lesson_end_promo" ||
      String(data.placement || "").toLowerCase() === "lesson_end_ad"
    ) {
      return "lesson_end";
    }
    var screen = "";
    try {
      screen = String(window.SCREEN || "").toLowerCase();
    } catch (error) {}
    if (screen === "mashq") return "mashq";
    if (screen === "voice") return "voice";
    if (screen === "dictionary" || screen === "lugat") return "dictionary";
    return "course";
  }

  /* Canonical UZ/RU/TJ strings: localization/ui/<locale>/miniapp.json. */
  function miniappText(key) {
    var all = window.HSKAI_MINIAPP_I18N || {};
    var id = "ui.desktop_download." + key;
    return (all[language()] || {})[id] || (all.ru || {})[id] || "";
  }

  function iphonePromoCopy() {
    if (detectPlatform() !== "ios" || state.autoTargetPlatform !== "ios") {
      return null;
    }
    var title = miniappText("iphone.title");
    if (!title) return null;
    return { title: title, body: miniappText("iphone.body") };
  }

  function promoCopyFor(source, meta) {
    return iphonePromoCopy() || androidPromoCopy(source, meta);
  }

  function androidPromoCopy(source, meta) {
    if (
      detectPlatform() !== "android" ||
      state.autoTargetPlatform !== "android"
    ) {
      return null;
    }
    var localized = ANDROID_PROMO_COPY[language()] || ANDROID_PROMO_COPY.uz;
    return localized[promoContext(source, meta)] || localized.course;
  }

  function telegramInitData() {
    if (typeof window.INIT_DATA === "string" && window.INIT_DATA) {
      return window.INIT_DATA;
    }
    var app = telegramWebApp();
    return app && typeof app.initData === "string" ? app.initData : "";
  }

  function telegramWebApp() {
    return (
      window.tg ||
      (window.Telegram && window.Telegram.WebApp) ||
      null
    );
  }

  function element(tag, className, value) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (typeof value === "string") node.textContent = value;
    return node;
  }

  function safePromoMediaUrl(value) {
    var raw = String(value || "").trim();
    if (!/^\/uploads\/app_promo\/[A-Za-z0-9._+-]+$/.test(raw)) {
      return "";
    }
    return raw;
  }

  function promoMediaType(value) {
    var mediaType = String(value || "").trim().toLowerCase();
    return mediaType === "video" || mediaType === "photo" ? mediaType : "";
  }

  function promoMedia() {
    if (!state.promoMedia.url || !state.promoMedia.type) return null;
    return state.promoMedia;
  }

  function icon(name) {
    return element("i", "ti ti-" + name);
  }

  function eventId(kind) {
    return (
      "pdd." +
      String(kind || "event").replace(/[^A-Za-z0-9._:-]/g, "-") +
      "." +
      Date.now() +
      "." +
      Math.random().toString(36).slice(2, 10)
    ).slice(0, 80);
  }

  function validEventId(value) {
    return (
      typeof value === "string" &&
      value.length >= 16 &&
      value.length <= 80 &&
      /^[A-Za-z0-9._:-]+$/.test(value)
    );
  }

  function pendingEventStorageKey(platform, source) {
    return "hsk_pdd_pending_v1:" + platform + ":" + source;
  }

  function pendingEventId(platform, source) {
    var key = pendingEventStorageKey(platform, source);
    var value = state.pendingEventIds[key] || "";
    try {
      value = sessionStorage.getItem(key) || value;
    } catch (error) {}
    if (!validEventId(value)) {
      value = eventId("download-request");
      try {
        sessionStorage.setItem(key, value);
      } catch (error) {}
    }
    state.pendingEventIds[key] = value;
    return value;
  }

  function clearPendingEventId(platform, source) {
    var key = pendingEventStorageKey(platform, source);
    delete state.pendingEventIds[key];
    try {
      sessionStorage.removeItem(key);
    } catch (error) {}
  }

  function userStorageSuffix() {
    try {
      var app = telegramWebApp();
      var user = app && app.initDataUnsafe && app.initDataUnsafe.user;
      if (user && user.id) return String(user.id);
    } catch (error) {}
    return "current";
  }

  function storageKey(name) {
    return "hsk_pdd_" + name + "_v1:" + userStorageSuffix();
  }

  function readStoredNumber(name) {
    try {
      return Number(localStorage.getItem(storageKey(name)) || 0);
    } catch (error) {
      return 0;
    }
  }

  function storeNumber(name, value) {
    try {
      localStorage.setItem(storageKey(name), String(value));
    } catch (error) {}
  }

  function todayKey() {
    var now = new Date();
    return [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, "0"),
      String(now.getDate()).padStart(2, "0")
    ].join("-");
  }

  function homePromptDailyRecord() {
    var fallback = { day: todayKey(), count: 0 };
    try {
      var parsed = JSON.parse(
        localStorage.getItem(storageKey("home_prompt_daily")) || "{}"
      );
      if (!parsed || parsed.day !== fallback.day) return fallback;
      return {
        day: fallback.day,
        count: Math.max(0, Number(parsed.count) || 0)
      };
    } catch (error) {
      return fallback;
    }
  }

  function homePromptDailyLimitReached() {
    return homePromptDailyRecord().count >= state.homePromptDailyLimit;
  }

  function incrementHomePromptDailyCount() {
    var record = homePromptDailyRecord();
    record.count += 1;
    try {
      localStorage.setItem(
        storageKey("home_prompt_daily"),
        JSON.stringify(record)
      );
    } catch (error) {}
  }

  function track(event, payload) {
    var data = Object.assign({}, payload || {});
    var id = data.event_id || eventId(event);
    data.event_id = id;
    data.dedupe_key = id;
    if (typeof window.trackCourseEvent === "function") {
      window.trackCourseEvent(event, data);
      return;
    }
    if (!telegramInitData()) return;
    data.event = event;
    data.source = data.source || "desktop_promo";
    fetch("/api/miniapp/event", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": telegramInitData()
      },
      body: JSON.stringify(data),
      keepalive: true
    }).catch(function () {});
  }

  function trackEntrySeen(source, meta) {
    if (
      ENTRY_SOURCES.indexOf(source) < 0 ||
      state.entrySeen[source] ||
      !telegramInitData()
    ) {
      return;
    }
    state.entrySeen[source] = true;
    track(
      "desktop_download_entry_seen",
      Object.assign(promoMeta(meta), { source: source })
    );
  }

  function isMobileDevice() {
    var app = telegramWebApp();
    var telegramPlatform = String((app && app.platform) || "").toLowerCase();
    if (telegramPlatform === "android" || telegramPlatform === "ios") {
      return true;
    }
    var userAgent = "";
    try {
      userAgent = String(navigator.userAgent || "");
    } catch (error) {}
    return Boolean(
      /Android|iPhone|iPod/i.test(userAgent) ||
        (/iPad|Macintosh/i.test(userAgent) &&
          Number(navigator.maxTouchPoints || 0) > 1)
    );
  }

  function detectPlatform() {
    var app = telegramWebApp();
    var telegramPlatform = String((app && app.platform) || "").toLowerCase();
    if (telegramPlatform === "android") return "android";
    if (telegramPlatform === "ios") return "ios";
    if (telegramPlatform === "macos") return "macos";

    var value = "";
    try {
      value =
        (navigator.userAgentData && navigator.userAgentData.platform) ||
        navigator.platform ||
        navigator.userAgent ||
        "";
    } catch (error) {}
    value = String(value).toLowerCase();
    if (/android/.test(value)) return "android";
    if (/iphone|ipad|ipod/.test(value)) return "ios";
    if (value.indexOf("mac") >= 0) {
      try {
        if (Number(navigator.maxTouchPoints || 0) > 1) return "ios";
      } catch (error) {}
      return "macos";
    }
    if (value.indexOf("win") >= 0) return "windows";
    return "web";
  }

  function isPlatformAvailable(platform) {
    // Android does not depend on `state.enabled`: that flag gates the desktop
    // installers, and the APK is published by its own pipeline.
    if (platform === "android") {
      // No transfer URL is required any more: the APK is not opened from
      // here, it is asked for and arrives in the chat. A release the bot can
      // send is a release this button can offer.
      return Boolean(state.platforms.android);
    }
    if (platform === "ios") {
      // The server already combines the admin iPhone PWA switch with the
      // learner PWA being able to sign people in.
      return Boolean(state.platforms.ios);
    }
    return Boolean(
      state.enabled &&
        state.platforms[platform] &&
        (platform === "macos" || platform === "windows") &&
        !state.runtimeUnavailable[platform]
    );
  }

  function hasAvailablePlatform() {
    return (
      isPlatformAvailable("macos") ||
      isPlatformAvailable("windows") ||
      isPlatformAvailable("android") ||
      isPlatformAvailable("ios")
    );
  }

  function automaticTargetMatchesCurrentClient() {
    var target = String(state.autoTargetPlatform || "");
    return Boolean(
      APP_PROMO_PLATFORMS.indexOf(target) >= 0 &&
        target === detectPlatform() &&
        isPlatformTargeted(target) &&
        isPlatformAvailable(target)
    );
  }

  function isPlatformTargeted(platform) {
    return state.platformTargets[platform] !== false;
  }

  function platformIcon(platform) {
    if (platform === "windows") return "brand-windows";
    if (platform === "android") return "brand-android";
    return "brand-apple";
  }

  function errorText(code) {
    var copy = text();
    return {
      invalid_telegram_init_data: copy.telegramRequired,
      desktop_release_unavailable: copy.releaseUnavailable,
      desktop_download_rate_limited: copy.rateLimited,
      desktop_download_delivery_pending: copy.requestTimeout,
      desktop_download_message_failed: copy.messageFailed,
      desktop_download_timeout: copy.requestTimeout,
      invalid_success_response: copy.invalidDownload,
      desktop_download_open_failed: copy.messageFailed,
      android_release_unavailable: copy.releaseUnavailable,
      android_apk_send_failed: copy.chatSendFailed,
      pwa_handoff_rate_limited: miniappText("iphone.rateLimited"),
      pwa_handoff_failed: miniappText("iphone.failed"),
      network_error: copy.networkError
    }[code] || copy.networkError;
  }

  function buildProfileDeviceVisual() {
    var visual = element("div", "pdd-profile-device-visual");
    visual.setAttribute("aria-hidden", "true");
    var image = element("img", "pdd-profile-device-image");
    image.alt = "";
    image.loading = "eager";
    image.decoding = "async";
    image.fetchPriority = "high";
    var source = "/assets/hsk-ai-devices.jpg";
    var failedLoads = 0;
    image.addEventListener("error", function () {
      failedLoads += 1;
      if (failedLoads === 1) {
        image.src = source + "?retry=" + Date.now();
        return;
      }
      if (failedLoads === 2) {
        visual.classList.add("is-fallback");
        image.src = "/assets/hsk-ai-logo-256.png";
        return;
      }
      image.hidden = true;
      visual.classList.add("is-missing");
    });
    image.addEventListener("load", function () {
      image.hidden = false;
      visual.classList.remove("is-missing");
      if (failedLoads < 2) visual.classList.remove("is-fallback");
    });
    image.src = source;
    visual.appendChild(image);
    return visual;
  }

  function buildProductPreview(mode) {
    var copy = text();
    var preview = element("div", "pdd-product-preview");
    preview.dataset.mode = mode || "card";
    preview.setAttribute("aria-hidden", "true");

    var chrome = element("div", "pdd-preview-chrome");
    var dots = element("span", "pdd-preview-dots");
    dots.appendChild(element("i"));
    dots.appendChild(element("i"));
    dots.appendChild(element("i"));
    chrome.appendChild(dots);
    chrome.appendChild(element("strong", "", "HSK AI"));
    chrome.appendChild(element("small", "", "HSK 2"));
    preview.appendChild(chrome);

    var workspace = element("div", "pdd-preview-workspace");
    var rail = element("div", "pdd-preview-rail");
    var logo = element("img", "pdd-preview-logo");
    logo.src = "/assets/hsk-ai-avatar.webp";
    logo.alt = "";
    rail.appendChild(logo);
    ["layout-dashboard", "book-2", "message-circle"].forEach(function (name) {
      rail.appendChild(icon(name));
    });
    workspace.appendChild(rail);

    var lesson = element("div", "pdd-preview-lesson");
    var toolbar = element("div", "pdd-preview-toolbar");
    toolbar.appendChild(element("span", "", "今日 · Today"));
    toolbar.appendChild(element("b", "", "7 天"));
    lesson.appendChild(toolbar);
    var lessonCard = element("div", "pdd-preview-lesson-card");
    var word = element("div", "pdd-preview-word");
    word.appendChild(element("small", "", "今日课程 · jīnrì kèchéng"));
    word.appendChild(element("strong", "", "学习"));
    word.appendChild(
      element("span", "", "xuéxí · " + copy.previewTranslation)
    );
    lessonCard.appendChild(word);
    var progress = element("span", "pdd-preview-progress");
    progress.appendChild(element("b", "", "68%"));
    progress.appendChild(element("small", "", "HSK"));
    lessonCard.appendChild(progress);
    lesson.appendChild(lessonCard);
    workspace.appendChild(lesson);
    preview.appendChild(workspace);
    return preview;
  }

  function platformButtonLabel(platform) {
    var copy = text();
    if (isPlatformAvailable(platform)) {
      if (platform === "macos") return copy.mac;
      if (platform === "windows") return copy.windows;
      if (platform === "android") {
        return state.androidPlayUrl ? miniappText("android.play") || copy.android : copy.android;
      }
      return iphoneHandoffReady()
        ? miniappText("iphone.openAgain") || copy.ios
        : miniappText("iphone.action") || copy.ios;
    }
    if (platform === "macos") return copy.macUnavailable;
    if (platform === "windows") return copy.windowsUnavailable;
    if (platform === "android") return copy.androidUnavailable;
    return copy.iosUnavailable;
  }

  function buildOsButton(platform, source) {
    var copy = text();
    var button = element("button", "pdd-os-button");
    var recommended =
      detectPlatform() === platform && isPlatformAvailable(platform);
    button.type = "button";
    button.dataset.pddPlatform = platform;
    button.dataset.pddSource = source;
    button.dataset.recommended = recommended ? "true" : "false";
    button.dataset.recommendedLabel = copy.recommended;
    button.appendChild(icon(platformIcon(platform)));
    button.appendChild(element("span", "", platformButtonLabel(platform)));
    button.addEventListener("click", function () {
      requestDownload(platform, source);
    });
    return button;
  }

  function buildActions(source) {
    var actions = element("div", "pdd-actions");
    var shown = 0;
    var automatic = PROMO_SOURCES.indexOf(source) >= 0;
    APP_PROMO_PLATFORMS.forEach(function (platform) {
      if (
        isPlatformTargeted(platform) &&
        (!automatic || state.autoTargetPlatform === platform)
      ) {
        actions.appendChild(buildOsButton(platform, source));
        shown += 1;
      }
    });
    actions.dataset.pddColumns = String(shown || 1);
    return actions;
  }

  function appsPageUrl() {
    // No platform is pinned: this Mini App runs on a phone, the page reads the
    // device it was opened on, and answering for it would send an iPhone to a
    // tab built for something else.
    var url = new URL("/desktop-download", window.location.origin);
    url.searchParams.set("lang", language());
    return url.toString();
  }

  function buildAppsPageButton() {
    var button = element("button", "pdd-os-button pdd-apps-button");
    button.type = "button";
    button.dataset.pddApps = "true";
    button.appendChild(icon("download"));
    button.appendChild(element("span", "", text().appsPage));
    button.addEventListener("click", function () {
      openTrackedLink(appsPageUrl());
    });
    return button;
  }

  function buildInlineStatus() {
    var status = element("div", "pdd-inline-status");
    status.dataset.pddStatus = "true";
    status.dataset.visible = "false";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    status.appendChild(icon("alert-circle"));
    status.appendChild(element("span", "", ""));
    return status;
  }

  /* The old full-height apps card is replaced by the compact profile carousel.
     Automatic app promos and download requests still use this module. */
  function renderProfile() {
    var host = document.getElementById("pomp-desktop-profile-root");
    if (host && host.childElementCount) host.replaceChildren();
    noteProfileAppsVisible();
    if (!focusProfileDownload || !window.HskProfileCarousel) return;
    var screen = document.getElementById("s-profile");
    if (!screen || !screen.classList.contains("on")) return;
    if (state.profileFocusDone) {
      // Profile details can replace the focused carousel after its first
      // paint. Restore that explicit deep-link focus only while focus is
      // unclaimed, so subsequent user navigation keeps ownership.
      if (state.profileFocusCard && !state.profileFocusCard.isConnected &&
          document.activeElement === document.body) {
        var replacement = document.getElementById("hsk-profile-promo-root");
        if (replacement) {
          HskProfileCarousel.select("apps");
          replacement.focus({preventScroll:true});
          state.profileFocusCard = replacement;
        }
      }
      return;
    }
    state.profileFocusDone = true;
    HskProfileCarousel.select("apps");
    var card = document.getElementById("hsk-profile-promo-root");
    if (card) {
      state.profileFocusCard = card;
      card.classList.add("pdd-card-focus");
      card.focus({preventScroll:true});
      card.scrollIntoView({behavior:"smooth",block:"center"});
      setTimeout(function(){card.classList.remove("pdd-card-focus")},1800);
    }
  }
  function showProfileAppsError(code) {
    var node=document.getElementById("hp-app-download-status");
    if (node) node.textContent=String(code||"");
  }
  function noteProfileAppsVisible() {
    var screen = document.getElementById("s-profile");
    var card = document.getElementById("hsk-profile-promo-root");
    // An event is a real carousel impression, not a hidden profile render.
    if (!screen || !screen.classList.contains("on") || document.hidden ||
        !card || !card.isConnected || !card.classList.contains("hp-promo-apps")) return;
    trackEntrySeen("profile", { placement: "profile_carousel" });
  }
  function openProfileAppsSite() { openTrackedLink(appsPageUrl()); }
  function openProfileApps() {
    trackEntrySeen("profile",{placement:"profile_carousel"});
    // Only the Telegram Mini App can hand over the Android app or the iPhone
    // PWA sign-in. The native apps and Mac/Windows go straight to the website.
    var device = detectPlatform();
    var iphone = device === "ios" && isPlatformAvailable("ios");
    if (!telegramInitData() || (device !== "android" && !iphone)) {
      openProfileAppsSite();
      return;
    }
    var copy = (window.HSKAILocaleMap||function(_,fallback){return fallback})("ui.desktop_download.copy.copy1",{
      ru:{title:"Приложения HSK AI",apk:"Получить APK в Telegram",site:"Открыть сайт загрузки",close:"Отмена",missing:"Сейчас APK недоступен"},
      uz:{title:"HSK AI ilovalari",apk:"APK ni Telegram chatga olish",site:"Yuklash saytini ochish",close:"Bekor qilish",missing:"APK hozircha mavjud emas"},
      tj:{title:"Барномаҳои HSK AI",apk:"Гирифтани APK дар Telegram",site:"Кушодани сомонаи боргирӣ",close:"Бекор кардан",missing:"APK ҳоло дастрас нест"}
    })[language()] || {};
    if(!window.App || !App.openSheet){openProfileAppsSite();return}
    var first=iphone?platformButtonLabel("ios"):(state.androidPlayUrl&&miniappText("android.play"))||copy.apk;
    App.openSheet('<h2 class="hp-confirm-title">'+copy.title+'</h2>'
      +'<div class="hp-confirm-buttons"><button type="button" id="hp-app-apk"></button>'
      +'<button type="button" id="hp-app-site">'+copy.site+'</button>'
      +'<button type="button" class="hp-confirm-cancel" id="hp-app-cancel">'+copy.close+'</button></div>'
      +'<p role="status" aria-live="polite" id="hp-app-download-status" class="hp-confirm-body"></p>');
    document.getElementById("sheet").classList.add("profile-apps-choice");
    var apk=document.getElementById("hp-app-apk");
    apk.textContent=first;
    if(iphone){
      apk.onclick=function(){openIphonePwa("profile")};
    }else{
    apk.disabled=state.availabilityLoaded && !isPlatformAvailable("android");
    if(apk.disabled)showProfileAppsError(copy.missing);
    apk.onclick=function(){
      if(state.pendingPlatform)return;
      if(state.androidPlayUrl){App.closeSheet();openAndroidPlay("profile");return}
      apk.disabled=true;
      showProfileAppsError("…");
      sendAndroidToChat("profile");
    };
    }
    document.getElementById("hp-app-site").onclick=function(){App.closeSheet();openProfileAppsSite()};
    document.getElementById("hp-app-cancel").onclick=function(){App.closeSheet()};
  }

  function platformLabel(platform) {
    return platform === "macos" ? "Mac" : "Windows";
  }

  function buildDestinationAction(
    destination,
    iconName,
    title,
    body,
    recommended
  ) {
    var button = element("button", "pdd-destination-action");
    button.type = "button";
    button.dataset.pddDestinationAction = destination;
    button.dataset.recommended = recommended ? "true" : "false";
    if (recommended) {
      button.dataset.recommendedLabel = text().shareRecommended;
    }
    button.appendChild(icon(iconName));
    var copyBox = element("span", "pdd-destination-action-copy");
    copyBox.appendChild(element("strong", "", title));
    copyBox.appendChild(element("small", "", body));
    button.appendChild(copyBox);
    button.appendChild(icon("chevron-right"));
    button.addEventListener("click", function () {
      if (!state.pendingPlatform) {
        track("desktop_download_destination_selected", {
          source: state.destinationSource,
          platform: state.destinationPlatform,
          destination: destination,
          mobile: isMobileDevice()
        });
        performDownloadRequest(
          state.destinationPlatform,
          state.destinationSource,
          destination
        );
      }
    });
    return button;
  }

  function showDestinationChooser(platform, source, trigger) {
    if (!destinationRoot || state.destinationOpen || state.pendingPlatform) return;
    var copy = text();
    var mobile = isMobileDevice();
    state.destinationOpen = true;
    state.destinationPlatform = platform;
    state.destinationSource = source;
    state.destinationPreviousFocus = trigger || document.activeElement;
    state.destinationMessage = "";
    state.destinationMessageKind = "";
    state.manualTransferUrl = "";
    state.errorCode = "";

    destinationRoot.replaceChildren();
    destinationRoot.hidden = false;
    var backdrop = element("button", "pdd-destination-backdrop");
    backdrop.type = "button";
    backdrop.tabIndex = -1;
    backdrop.setAttribute("aria-label", copy.cancel);
    backdrop.addEventListener("click", function () {
      closeDestinationChooser(true);
    });
    destinationRoot.appendChild(backdrop);

    var shell = element("section", "pdd-destination-shell");
    shell.setAttribute("role", "dialog");
    shell.setAttribute("aria-modal", "true");
    shell.setAttribute("aria-labelledby", "pdd-destination-title");
    shell.setAttribute("aria-describedby", "pdd-destination-description");

    var close = element("button", "pdd-destination-close");
    close.type = "button";
    close.setAttribute("aria-label", copy.cancel);
    close.appendChild(icon("x"));
    close.addEventListener("click", function () {
      closeDestinationChooser(true);
    });
    shell.appendChild(close);

    var heading = element("div", "pdd-destination-heading");
    var platformIcon = element("span", "pdd-destination-platform");
    platformIcon.setAttribute("aria-hidden", "true");
    platformIcon.appendChild(
      icon(platform === "macos" ? "brand-apple" : "brand-windows")
    );
    heading.appendChild(platformIcon);
    var title = element(
      "h2",
      "",
      copy.destinationTitle.replace("{platform}", platformLabel(platform))
    );
    title.id = "pdd-destination-title";
    heading.appendChild(title);
    var description = element(
      "p",
      "",
      mobile ? copy.destinationMobileIntro : copy.destinationBody
    );
    description.id = "pdd-destination-description";
    heading.appendChild(description);
    shell.appendChild(heading);

    if (mobile) {
      var handoff = element("div", "pdd-mobile-handoff");
      var handoffIcons = element("span", "pdd-mobile-handoff-icons");
      handoffIcons.appendChild(icon("device-mobile"));
      handoffIcons.appendChild(icon("arrow-right"));
      handoffIcons.appendChild(icon("device-laptop"));
      handoff.appendChild(handoffIcons);
      handoff.appendChild(element("span", "", copy.destinationMobileBody));
      shell.appendChild(handoff);
    }

    var actions = element("div", "pdd-destination-actions");
    var destinationActions = mobile
      ? [
          ["share", "share-3", copy.shareTitle, copy.shareBody, true],
          ["copy", "copy", copy.copyTitle, copy.copyBody, false],
          [
            "direct",
            "download",
            copy.directMobileTitle,
            copy.directMobileBody,
            false
          ]
        ]
      : [
          ["direct", "external-link", copy.directTitle, copy.directBody, true],
          ["share", "share-3", copy.shareTitle, copy.shareBody, false],
          ["copy", "copy", copy.copyTitle, copy.copyBody, false]
        ];
    destinationActions.forEach(function (definition) {
      actions.appendChild(
        buildDestinationAction(
          definition[0],
          definition[1],
          definition[2],
          definition[3],
          definition[4]
        )
      );
    });
    shell.appendChild(actions);

    var manual = element("label", "pdd-destination-manual");
    manual.hidden = true;
    manual.dataset.pddManualTransfer = "true";
    manual.appendChild(element("span", "", copy.manualLinkLabel));
    var manualInput = element("input", "");
    manualInput.type = "text";
    manualInput.readOnly = true;
    manualInput.dataset.pddManualTransferInput = "true";
    manual.appendChild(manualInput);
    shell.appendChild(manual);

    var status = element("p", "pdd-destination-status");
    status.dataset.pddDestinationStatus = "true";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    shell.appendChild(status);

    var cancel = element("button", "pdd-destination-cancel", copy.cancel);
    cancel.type = "button";
    cancel.addEventListener("click", function () {
      closeDestinationChooser(true);
    });
    shell.appendChild(cancel);
    destinationRoot.appendChild(shell);

    if (promoRoot && state.promoOpen) {
      promoRoot.inert = true;
      promoRoot.setAttribute("aria-hidden", "true");
    }
    track("desktop_download_chooser_opened", {
      source: source,
      platform: platform,
      mobile: mobile
    });
    syncControls();
    var firstAction = shell.querySelector("[data-pdd-destination-action]");
    if (firstAction) firstAction.focus();
  }

  function closeDestinationChooser(restoreFocus) {
    if (!destinationRoot || !state.destinationOpen || state.pendingPlatform) return;
    var previousFocus = state.destinationPreviousFocus;
    state.destinationOpen = false;
    state.destinationPlatform = "";
    state.destinationSource = "";
    state.destinationPreviousFocus = null;
    state.pendingDestination = "";
    state.destinationMessage = "";
    state.destinationMessageKind = "";
    state.manualTransferUrl = "";
    destinationRoot.hidden = true;
    destinationRoot.replaceChildren();
    if (promoRoot) {
      promoRoot.inert = false;
      promoRoot.removeAttribute("aria-hidden");
    }
    syncControls();
    if (
      restoreFocus &&
      previousFocus &&
      previousFocus.isConnected &&
      typeof previousFocus.focus === "function"
    ) {
      try {
        previousFocus.focus();
      } catch (error) {}
    }
  }

  function syncControls() {
    var copy = text();
    document.querySelectorAll("[data-pdd-platform]").forEach(function (button) {
      var platform = button.dataset.pddPlatform;
      var pending = state.pendingPlatform === platform;
      var anyPending = Boolean(state.pendingPlatform);
      button.disabled = anyPending || !isPlatformAvailable(platform);
      button.dataset.pending = pending ? "true" : "false";
      button.dataset.recommended =
        detectPlatform() === platform && isPlatformAvailable(platform)
          ? "true"
          : "false";
      button.setAttribute("aria-busy", pending ? "true" : "false");
      button.dataset.recommendedLabel = copy.recommended;
      var iconNode = button.querySelector("i");
      if (iconNode) {
        iconNode.className =
          "ti ti-" +
          (pending ? "loader-2" : platformIcon(platform));
      }
      var label = button.querySelector("span");
      if (label) {
        label.textContent = pending
          ? platform === "ios"
            ? miniappText("iphone.preparing") || copy.sendingShort
            : copy.sendingShort
          : platformButtonLabel(platform);
      }
    });

    document.querySelectorAll("[data-pdd-status]").forEach(function (status) {
      var visible = Boolean(state.pendingPlatform || state.errorCode);
      status.dataset.visible = visible ? "true" : "false";
      status.dataset.pending = state.pendingPlatform ? "true" : "false";
      var iconNode = status.querySelector("i");
      var label = status.querySelector("span");
      if (iconNode) {
        iconNode.className =
          "ti ti-" + (state.pendingPlatform ? "loader-2" : "alert-circle");
      }
      if (label) {
        label.textContent = state.pendingPlatform
          ? state.pendingPlatform === "android"
            ? copy.sendingToChat
            : state.pendingPlatform === "ios"
              ? miniappText("iphone.preparing") || copy.sending
              : copy.sending
          : errorText(state.errorCode);
      }
    });

    if (destinationRoot && state.destinationOpen) {
      destinationRoot
        .querySelectorAll("[data-pdd-destination-action]")
        .forEach(function (button) {
          var pending =
            Boolean(state.pendingPlatform) &&
            button.dataset.pddDestinationAction === state.pendingDestination;
          button.disabled = Boolean(state.pendingPlatform);
          button.dataset.pending = pending ? "true" : "false";
          button.setAttribute("aria-busy", pending ? "true" : "false");
        });
      var closeButton = destinationRoot.querySelector(".pdd-destination-close");
      var cancelButton = destinationRoot.querySelector(".pdd-destination-cancel");
      if (closeButton) closeButton.disabled = Boolean(state.pendingPlatform);
      if (cancelButton) cancelButton.disabled = Boolean(state.pendingPlatform);

      var destinationStatus = destinationRoot.querySelector(
        "[data-pdd-destination-status]"
      );
      if (destinationStatus) {
        destinationStatus.dataset.visible =
          state.pendingPlatform || state.destinationMessage || state.errorCode
            ? "true"
            : "false";
        destinationStatus.dataset.kind = state.pendingPlatform
          ? "pending"
          : state.destinationMessageKind || (state.errorCode ? "error" : "");
        destinationStatus.textContent = state.pendingPlatform
          ? copy.sending
          : state.destinationMessage || errorText(state.errorCode);
      }
      var manual = destinationRoot.querySelector("[data-pdd-manual-transfer]");
      var manualInput = destinationRoot.querySelector(
        "[data-pdd-manual-transfer-input]"
      );
      if (manual) manual.hidden = !state.manualTransferUrl;
      if (manualInput) manualInput.value = state.manualTransferUrl;
    }
  }

  function responseErrorCode(response, data) {
    if (data && typeof data.error === "string") return data.error;
    if (
      data &&
      data.detail &&
      typeof data.detail === "object" &&
      typeof data.detail.error === "string"
    ) {
      return data.detail.error;
    }
    if (response.status === 401) return "invalid_telegram_init_data";
    if (response.status === 429) return "desktop_download_rate_limited";
    if (response.status === 502) return "desktop_download_message_failed";
    if (response.status === 503) return "desktop_release_unavailable";
    return "network_error";
  }

  function requestDownload(platform, source) {
    if (
      state.pendingPlatform ||
      state.destinationOpen ||
      !isPlatformAvailable(platform) ||
      ["profile", "home_prompt", "lesson_end_promo", "ad_promo"].indexOf(
        source
      ) < 0
    ) {
      return;
    }

    // Android takes its own path deliberately. Everything below — the request
    // token, the "where shall we open this?" sheet, the transfer to another
    // device — exists because a DMG or an EXE cannot run on the phone reading
    // this. An APK can, and it is not served from here at all: the bot holds
    // the file, so the Mini App asks for it, closes, and the learner finds it
    // in the chat they came from.
    if (platform === "android") {
      // An admin-set Play listing replaces the Direct APK; without one the
      // APK still arrives in the chat exactly as before.
      if (state.androidPlayUrl) openAndroidPlay(source);
      else sendAndroidToChat(source);
      return;
    }
    if (platform === "ios") {
      openIphonePwa(source);
      return;
    }
    if (!telegramInitData()) {
      state.errorCode = "invalid_telegram_init_data";
      syncControls();
      return;
    }
    showDestinationChooser(platform, source, document.activeElement);
  }

  function closeMiniApp() {
    var app = telegramWebApp();
    try {
      if (app && typeof app.close === "function") app.close();
    } catch (error) {}
  }

  function sendAndroidToChat(source) {
    if (!telegramInitData()) {
      state.errorCode = "invalid_telegram_init_data";
      syncControls();
      return;
    }
    state.pendingPlatform = "android";
    state.errorCode = "";
    syncControls();
    fetch("/api/miniapp/event", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": telegramInitData()
      },
      body: JSON.stringify({
        event: "android_apk_to_chat",
        source: "miniapp_" + source
      })
    })
      .then(function (response) {
        return response.json().catch(function () {
          return null;
        });
      })
      .then(function (data) {
        state.pendingPlatform = "";
        if (data && data.ok === true) {
          // The file is in the chat now, and this Mini App is sitting on top
          // of it. Staying open would hide the thing that was just sent.
          closeMiniApp();
          return;
        }
        state.errorCode =
          data && typeof data.error === "string"
            ? data.error
            : "android_apk_send_failed";
        syncControls();
        showProfileAppsError(state.errorCode);
        var retry=document.getElementById("hp-app-apk");if(retry)retry.disabled=false;
      })
      .catch(function () {
        state.pendingPlatform = "";
        state.errorCode = "network_error";
        syncControls();
        showProfileAppsError(state.errorCode);
        var retry=document.getElementById("hp-app-apk");if(retry)retry.disabled=false;
      });
  }

  function cleanPlayUrl(value) {
    // Same rule as the server: only HSK AI's own Play listing is ever opened.
    if (typeof value !== "string" || !value) return "";
    try {
      var url = new URL(value);
      if (
        url.protocol !== "https:" ||
        url.hostname !== "play.google.com" ||
        url.username || url.password || url.port || url.hash ||
        url.pathname !== "/store/apps/details" ||
        url.searchParams.getAll("id").length !== 1 ||
        url.searchParams.get("id") !== ANDROID_PLAY_PACKAGE
      ) {
        return "";
      }
      return url.toString();
    } catch (error) {
      return "";
    }
  }

  function openAndroidPlay(source) {
    var url = state.androidPlayUrl;
    if (!url) return;
    storeNumber("download_requested", Date.now());
    track("android_play_opened", { source: source, target_platform: "android" });
    openTrackedLink(url);
  }

  function cleanHandoffUrl(value) {
    // The one-time secret lives only in the fragment of the PWA landing page.
    if (typeof value !== "string") return "";
    try {
      var url = new URL(value);
      if (
        url.protocol !== "https:" || url.username || url.password ||
        url.pathname !== "/iphone-pwa/handoff" || url.search ||
        !/^t=[A-Za-z0-9_-]{32,200}&lang=(uz|ru|tj)$/.test(url.hash.slice(1))
      ) {
        return "";
      }
      return url.toString();
    } catch (error) {
      return "";
    }
  }

  function iphoneHandoffReady() {
    return Boolean(
      state.iphoneHandoff.url && Date.now() < state.iphoneHandoff.expiresAt
    );
  }

  function openInSafari(url) {
    var app = telegramWebApp();
    try {
      if (app && typeof app.openLink === "function") {
        // Add to Home Screen needs Safari itself, not an in-app browser.
        app.openLink(url, { try_browser: "safari" });
        return true;
      }
    } catch (error) {}
    return openTrackedLink(url);
  }

  function syncProfileIphoneButton(errorCode) {
    var button = document.getElementById("hp-app-apk");
    if (!button) return;
    button.disabled = false;
    button.textContent = platformButtonLabel("ios");
    showProfileAppsError(errorCode ? errorText(errorCode) : "");
  }

  // Only an intentional tap on an official subscription link in the signed
  // Mini App can request a transfer. Never forward a public query or user ID.
  document.addEventListener("click", function (event) {
    if (!event.isTrusted || event.defaultPrevented || isDesktop || !telegramInitData()) return;
    var link = event.target.closest && event.target.closest("a[href]");
    if (!link) return;
    var target = new URL(link.href, location.href);
    if (target.origin !== "https://hskai.app" || target.pathname !== "/iphone-pwa") return;
    var intents = target.searchParams.getAll("intent");
    if (intents.length !== 1 || (intents[0] !== "trial" && intents[0] !== "pro")) return;
    event.preventDefault();
    openIphonePwa("profile", intents[0]);
  });

  function openIphonePwa(source, intent) {
    // A link issued moments ago is reopened inside this same tap, so a
    // browser that ignored the first open still gets a user gesture.
    if (!intent && iphoneHandoffReady()) {
      openInSafari(state.iphoneHandoff.url);
      return;
    }
    if (state.pendingPlatform) return;
    if (!telegramInitData()) {
      state.errorCode = "invalid_telegram_init_data";
      syncControls();
      return;
    }
    state.pendingPlatform = "ios";
    state.errorCode = "";
    syncControls();
    var profileButton = document.getElementById("hp-app-apk");
    if (profileButton) {
      profileButton.disabled = true;
      profileButton.textContent = miniappText("iphone.preparing");
    }
    var request = { language: language(), source: source };
    if (intent) {
      request.intent = intent;
      state.iphoneHandoff.url = "";
    }
    fetch(PWA_HANDOFF_ENDPOINT, {
      method: "POST",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": telegramInitData()
      },
      body: JSON.stringify(request)
    })
      .then(function (response) {
        return response.json().catch(function () {
          return null;
        }).then(function (data) {
          var url = data && data.ok === true ? cleanHandoffUrl(data.url) : "";
          if (!url) {
            var error = new Error("pwa_handoff_failed");
            error.code = response.status === 429
              ? "pwa_handoff_rate_limited"
              : "pwa_handoff_failed";
            throw error;
          }
          var seconds = Math.max(0, Math.min(120, Number(data.expires_in) || 0) - 10);
          if (!intent) {
            state.iphoneHandoff.url = url;
            state.iphoneHandoff.expiresAt = Date.now() + seconds * 1000;
            storeNumber("download_requested", Date.now());
          }
          state.pendingPlatform = "";
          syncControls();
          syncProfileIphoneButton("");
          if (intent) openTrackedLink(url);
          else openInSafari(url);
        });
      })
      .catch(function (error) {
        state.pendingPlatform = "";
        state.iphoneHandoff.url = "";
        state.errorCode = (error && error.code) || "pwa_handoff_failed";
        syncControls();
        syncProfileIphoneButton(state.errorCode);
      });
  }

  function cleanTransferUrl(value, platform) {
    if (typeof value !== "string") return "";
    try {
      var url = new URL(value, window.location.href);
      if (
        url.protocol !== "https:" ||
        url.username ||
        url.password ||
        url.pathname !== "/downloads/" + platform
      ) {
        return "";
      }
      url.search = "";
      url.hash = "";
      return url.toString();
    } catch (error) {
      return "";
    }
  }

  function validDownloadResponse(data, platform) {
    if (
      !data ||
      data.ok !== true ||
      data.platform !== platform ||
      typeof data.download_url !== "string" ||
      typeof data.transfer_url !== "string" ||
      typeof data.file_name !== "string"
    ) {
      return false;
    }
    try {
      var url = new URL(data.download_url, window.location.href);
      var pageUrl = new URL(
        data.download_page_url || data.download_url,
        window.location.href
      );
      var expectedSuffix = platform === "macos" ? ".dmg" : ".exe";
      return (
        url.protocol === "https:" &&
        !url.username &&
        !url.password &&
        pageUrl.protocol === "https:" &&
        !pageUrl.username &&
        !pageUrl.password &&
        Boolean(cleanTransferUrl(data.transfer_url, platform)) &&
        /^[A-Za-z0-9][A-Za-z0-9._+-]{0,119}$/.test(data.file_name) &&
        data.file_name.toLowerCase().slice(-expectedSuffix.length) ===
          expectedSuffix
      );
    } catch (error) {
      return false;
    }
  }

  function openTrackedLink(url) {
    var app = telegramWebApp();
    try {
      if (app && typeof app.openLink === "function") {
        app.openLink(url);
        return true;
      }
    } catch (error) {}
    try {
      var opened = window.open(url, "_blank", "noopener,noreferrer");
      if (opened) return true;
    } catch (error) {}
    try {
      window.location.assign(url);
      return true;
    } catch (error) {
      return false;
    }
  }

  function launchTrackedDownload(data) {
    return new Promise(function (resolve, reject) {
      var pageUrl = data.download_page_url || data.download_url;
      if (openTrackedLink(pageUrl)) {
        resolve("open_link");
      } else {
        var error = new Error("desktop_download_open_failed");
        error.code = "desktop_download_open_failed";
        reject(error);
      }
    });
  }

  function showManualTransferUrl(url) {
    state.manualTransferUrl = url;
    state.destinationMessage = text().copyFailed;
    state.destinationMessageKind = "error";
    syncControls();
    var input = destinationRoot && destinationRoot.querySelector(
      "[data-pdd-manual-transfer-input]"
    );
    if (input) {
      try {
        input.focus();
        input.select();
      } catch (error) {}
    }
  }

  function legacyCopyText(value) {
    return new Promise(function (resolve, reject) {
      var input = element("textarea", "pdd-copy-helper");
      input.value = value;
      input.readOnly = true;
      input.setAttribute("aria-hidden", "true");
      document.body.appendChild(input);
      input.select();
      var copied = false;
      try {
        copied = Boolean(
          document.execCommand && document.execCommand("copy")
        );
      } catch (error) {}
      input.remove();
      if (copied) {
        resolve();
      } else {
        reject(new Error("clipboard_unavailable"));
      }
    });
  }

  function copyTransferUrl(url) {
    var operation = null;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        operation = navigator.clipboard.writeText(url);
      }
    } catch (error) {}
    var copyOperation = operation
      ? Promise.resolve(operation).catch(function () {
          return legacyCopyText(url);
        })
      : legacyCopyText(url);
    return copyOperation
      .then(function () {
        return "copy_link";
      })
      .catch(function () {
        showManualTransferUrl(url);
        var error = new Error("desktop_download_manual_copy_required");
        error.code = "desktop_download_manual_copy_required";
        throw error;
      });
  }

  function shareTransferUrl(url, platform) {
    if (!navigator.share) return copyTransferUrl(url);
    var payload = {
      title: "HSK AI · " + platformLabel(platform),
      text: text().destinationBody,
      url: url
    };
    try {
      if (navigator.canShare && !navigator.canShare(payload)) {
        return copyTransferUrl(url);
      }
    } catch (error) {}
    var shareOperation = null;
    try {
      shareOperation = navigator.share(payload);
    } catch (error) {
      return copyTransferUrl(url);
    }
    return Promise.resolve(shareOperation)
      .then(function () {
        return "web_share";
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") {
          var cancelled = new Error("desktop_download_share_cancelled");
          cancelled.code = "desktop_download_share_cancelled";
          throw cancelled;
        }
        return copyTransferUrl(url);
      });
  }

  function prepareTransfer(destination, platform, transferUrl) {
    if (destination === "direct") return Promise.resolve("");
    var url = cleanTransferUrl(transferUrl, platform);
    if (!url) {
      var error = new Error("invalid_success_response");
      error.code = "invalid_success_response";
      return Promise.reject(error);
    }
    return destination === "share"
      ? shareTransferUrl(url, platform)
      : copyTransferUrl(url);
  }

  function markDownloadStarted(platform, source, id, transport) {
    if (!telegramInitData()) return;
    fetch(STARTED_ENDPOINT, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": telegramInitData()
      },
      body: JSON.stringify({
        platform: platform,
        source: source,
        event_id: id,
        transport: transport
      }),
      keepalive: true
    }).catch(function () {});
  }

  function completeDownload(platform, source, id, transport, trackStarted) {
    state.pendingPlatform = "";
    state.pendingDestination = "";
    state.errorCode = "";
    clearPendingEventId(platform, source);
    storeNumber("download_requested", Date.now());
    if (trackStarted) {
      markDownloadStarted(platform, source, id, transport);
    }
    closeDestinationChooser(false);
    syncMountedAdPromos();
    showSuccess(platform, transport, source);
    try {
      var app = telegramWebApp();
      if (app && app.HapticFeedback) {
        app.HapticFeedback.notificationOccurred("success");
      }
    } catch (error) {}
  }

  function performDownloadRequest(
    platform,
    source,
    destination,
    retriedExpiredLink
  ) {
    var id = pendingEventId(platform, source);
    state.pendingPlatform = platform;
    state.pendingDestination = destination;
    state.errorCode = "";
    state.destinationMessage = "";
    state.destinationMessageKind = "";
    state.manualTransferUrl = "";
    state.lastPlatform = platform;
    syncControls();

    var controller = null;
    var timeoutId = 0;
    controller =
      typeof window.AbortController === "function"
        ? new window.AbortController()
        : null;
    var requestOptions = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": telegramInitData()
      },
      body: JSON.stringify({
        platform: platform,
        source: source,
        event_id: id,
        language: language()
      })
    };
    if (controller) requestOptions.signal = controller.signal;
    var timeoutPromise = new Promise(function (_, reject) {
      timeoutId = window.setTimeout(function () {
        if (controller) controller.abort();
        var timeoutError = new Error("desktop_download_timeout");
        timeoutError.code = "desktop_download_timeout";
        reject(timeoutError);
      }, REQUEST_TIMEOUT_MS);
    });

    Promise.race([fetch(REQUEST_ENDPOINT, requestOptions), timeoutPromise])
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            if (!response.ok) {
              var requestError = new Error("desktop_download_failed");
              requestError.code = responseErrorCode(response, data);
              throw requestError;
            }
            if (!validDownloadResponse(data, platform)) {
              var invalidError = new Error("invalid_success_response");
              invalidError.code = "invalid_success_response";
              throw invalidError;
            }
            return data;
          });
      })
      .then(function (data) {
        window.clearTimeout(timeoutId);
        return destination === "direct"
          ? launchTrackedDownload(data)
          : prepareTransfer(destination, platform, data.transfer_url);
      })
      .then(function (transport) {
        completeDownload(platform, source, id, transport, true);
      })
      .catch(function (error) {
        window.clearTimeout(timeoutId);
        state.pendingPlatform = "";
        state.pendingDestination = "";
        if (error && error.code === "desktop_download_link_expired") {
          clearPendingEventId(platform, source);
          if (!retriedExpiredLink) {
            performDownloadRequest(platform, source, destination, true);
            return;
          }
        }
        if (error && error.code === "desktop_download_share_cancelled") {
          state.destinationMessage = text().shareCancelled;
          state.destinationMessageKind = "neutral";
          syncControls();
          return;
        }
        if (error && error.code === "desktop_download_manual_copy_required") {
          syncControls();
          return;
        }
        state.errorCode =
          error && (error.code || error.name === "AbortError")
            ? error.code || "desktop_download_timeout"
            : "network_error";
        if (state.errorCode === "desktop_release_unavailable") {
          state.runtimeUnavailable[platform] = true;
        }
        syncControls();
      });
  }

  function showSuccess(platform, transport, source) {
    if (!promoRoot) return;
    var copy = text();
    state.promoOpen = true;
    promoRoot.replaceChildren();
    promoRoot.dataset.source = source || "";
    promoRoot.hidden = false;

    var backdrop = element("button", "pdd-promo-backdrop");
    backdrop.type = "button";
    backdrop.setAttribute("aria-label", copy.close);
    backdrop.addEventListener("click", closePromo);
    promoRoot.appendChild(backdrop);

    var shell = element("section", "pdd-promo-shell");
    shell.dataset.mode = "success";
    shell.setAttribute("role", "dialog");
    shell.setAttribute("aria-modal", "true");
    shell.setAttribute("aria-labelledby", "pdd-success-title");
    var close = element("button", "pdd-promo-close");
    close.type = "button";
    close.setAttribute("aria-label", copy.close);
    close.appendChild(icon("x"));
    close.addEventListener("click", closePromo);
    shell.appendChild(close);

    var body = element("div", "pdd-promo-body");
    var successVisual = element("span", "pdd-success-visual");
    var successIcon =
      transport === "web_share"
        ? "share-3"
        : transport === "copy_link"
          ? "copy"
          : "download";
    successVisual.appendChild(icon(successIcon));
    body.appendChild(successVisual);
    var successTitle =
      transport === "web_share"
        ? copy.shareSuccessTitle
        : transport === "copy_link"
          ? copy.copySuccessTitle
          : copy.successTitle;
    var successBody =
      transport === "web_share"
        ? copy.shareSuccessBody
        : transport === "copy_link"
          ? copy.copySuccessBody
          : copy.successBody;
    var title = element("h2", "", successTitle);
    title.id = "pdd-success-title";
    body.appendChild(title);
    body.appendChild(element("p", "", successBody));
    var button = element("button", "pdd-return-button");
    button.type = "button";
    button.appendChild(icon("check"));
    button.appendChild(document.createTextNode(" " + copy.successAction));
    button.addEventListener("click", closePromo);
    body.appendChild(button);
    shell.appendChild(body);
    promoRoot.appendChild(shell);
    close.focus();
  }

  function promoMeta(meta) {
    var source = meta && typeof meta === "object" ? meta : {};
    var result = {};
    Object.keys(source).forEach(function (key) {
      var value = source[key];
      if (
        key !== "source" &&
        key !== "event_id" &&
        key !== "dedupe_key" &&
        (typeof value === "string" ||
          typeof value === "number" ||
          typeof value === "boolean")
      ) {
        result[key] = value;
      }
    });
    return result;
  }

  function promoPayload(source, meta) {
    return Object.assign(promoMeta(meta), {
      source: source,
      target_platform: state.autoTargetPlatform || detectPlatform()
    });
  }

  /* 0 from the server means no rest between offers; only a missing or
     invalid value falls back to the default. */
  function cooldownDays(value) {
    var days = Number(value);
    if (value === null || value === undefined || value === "" || !isFinite(days)) {
      days = DEFAULT_PROMO_COOLDOWN_DAYS;
    }
    return Math.max(0, Math.min(90, days));
  }

  function promoCooldownMs() {
    return cooldownDays(state.promoCooldownDays) * 24 * 60 * 60 * 1000;
  }

  /* Sovish muddati HAR JOY UCHUN ALOHIDA sanaladi.
     Ilgari bitta `promo_seen` kaliti bor edi va uni HAR QANDAY promo
     yozardi. "Mini App ochilganda" promosi kuniga 3 martagacha chiqadi,
     ya'ni u shu kalitni doim yangilab turardi va dars yakunidagi promo
     14 kunlik sovishdan hech qachon chiqa olmasdi — admin uni yoqib
     qo'ysa ham amalda hech qachon ko'rinmasdi.

     `download_requested` esa UMUMIY qoladi: odam yuklab olishni allaqachon
     so'ragan bo'lsa, uni hech qayerda qayta bezovta qilmaymiz. */
  function hasLocalPromoCooldown(source) {
    var cutoff = promoCooldownMs();
    var now = Date.now();
    var keys = ["download_requested"];
    if (PROMO_SOURCES.indexOf(source) >= 0) keys.push("promo_seen:" + source);
    return keys.some(function (name) {
      var timestamp = readStoredNumber(name);
      return timestamp > 0 && now - timestamp < cutoff;
    });
  }

  function hasLocalDownloadCooldown() {
    var timestamp = readStoredNumber("download_requested");
    return timestamp > 0 && Date.now() - timestamp < promoCooldownMs();
  }

  function promoPlacementAllowed(source) {
    return Boolean(
      PROMO_SOURCES.indexOf(source) >= 0 &&
        state.promoEligible &&
        state.promoPlacements[source]
    );
  }

  /* Sessiyada bitta promo. Yagona istisno — dars yakuni: o'rin band
     bo'lsa ham u bir marta o'z navbatini oladi. O'zi chiqqandan keyin
     sessiyada boshqa promo chiqmaydi. */
  function sessionSlotAllows(source) {
    return !state.sessionPromoSource;
  }

  function shouldShowPromo(source) {
    if (
      isDesktop ||
      !telegramInitData() ||
      !state.availabilityLoaded ||
      !hasAvailablePlatform() ||
      !automaticTargetMatchesCurrentClient() ||
      !promoPlacementAllowed(source) ||
      !sessionSlotAllows(source) ||
      state.promoOpen
    ) {
      return false;
    }
    return true;
  }

  function shouldShowAdPromoEntry() {
    if (
      isDesktop ||
      !telegramInitData() ||
      !state.availabilityLoaded ||
      !hasAvailablePlatform() ||
      !state.promoEligible ||
      !automaticTargetMatchesCurrentClient() ||
      state.promoOpen ||
      state.destinationOpen ||
      state.sessionPromoSource ||
      !state.promoPlacements.ad_promo ||
      state.promoReason === "already_installed" ||
      state.promoReason === "disabled"
    ) {
      return false;
    }
    return true;
  }

  function safeForPromo() {
    if (document.visibilityState !== "visible") return false;
    if (
      typeof window.SCREEN === "string" &&
      window.SCREEN !== "course"
    ) {
      return false;
    }
    if (!document.querySelector("#s-course.on")) return false;
    if (
      document.querySelector(
        "#flow.on, #sheet.on, #paywall.on, .caa-ov.on, .caa-app.on, #writeov.on, #levelup.on, #tour.on, #upov.on, #onboarding.on, .onboarding.on, [data-onboarding].on"
      )
    ) {
      return false;
    }
    if (document.querySelector('#pomp-ai-root[data-open="true"]')) {
      return false;
    }
    return true;
  }

  function schedulePromo() {
    var source = "home_prompt";
    if (state.promoTimer || state.queuedPromo || !shouldShowPromo(source)) return;
    var attempts = 0;
    function tryOpen() {
      state.promoTimer = 0;
      attempts += 1;
      if (state.queuedPromo || !shouldShowPromo(source)) return;
      if (safeForPromo()) {
        showPromo(source, {}, false);
        return;
      }
      if (attempts < 120) {
        state.promoTimer = window.setTimeout(tryOpen, 2500);
      }
    }
    state.promoTimer = window.setTimeout(tryOpen, 1200);
  }

  function drainQueuedPromo() {
    var queued = state.queuedPromo;
    if (!queued || !state.availabilityLoaded) return false;
    if (!shouldShowPromo(queued.source)) {
      state.queuedPromo = null;
      return false;
    }
    if (!safeForPromo()) {
      if (!state.queuedPromoTimer) {
        state.queuedPromoTimer = window.setTimeout(function () {
          state.queuedPromoTimer = 0;
          drainQueuedPromo();
        }, 350);
      }
      return false;
    }
    state.queuedPromo = null;
    return showPromo(queued.source, queued.meta, false);
  }

  function queuePromo(source, meta) {
    if (
      PROMO_SOURCES.indexOf(source) < 0 ||
      isDesktop ||
      !telegramInitData()
    ) {
      return false;
    }
    state.queuedPromo = { source: source, meta: promoMeta(meta) };
    if (state.promoTimer) {
      window.clearTimeout(state.promoTimer);
      state.promoTimer = 0;
    }
    if (!state.availabilityLoaded) return true;
    return drainQueuedPromo();
  }

  function buildPromoMedia(className) {
    var media = promoMedia();
    if (!media) return null;
    var node = element(
      media.type === "video" ? "video" : "img",
      className || "pdd-promo-media"
    );
    node.src = media.url;
    if (media.type === "video") {
      node.muted = true;
      node.autoplay = true;
      node.loop = true;
      node.playsInline = true;
      node.setAttribute("playsinline", "true");
    } else {
      node.alt = "";
    }
    node.setAttribute("aria-hidden", "true");
    return node;
  }

  function buildPromoVisual() {
    var visual = element("div", "pdd-promo-visual");
    var media = buildPromoMedia("pdd-promo-media");
    if (media) {
      visual.dataset.media = "true";
      visual.appendChild(media);
    } else {
      visual.appendChild(buildProductPreview("modal"));
    }
    return visual;
  }

  function showPromo(source, meta, allowUnsafe) {
    if (
      !promoRoot ||
      !shouldShowPromo(source) ||
      (!allowUnsafe && !safeForPromo())
    ) {
      return false;
    }
    var copy = text();
    var contextualCopy = promoCopyFor(source, meta);
    if (state.promoTimer) window.clearTimeout(state.promoTimer);
    if (state.queuedPromoTimer) window.clearTimeout(state.queuedPromoTimer);
    state.promoTimer = 0;
    state.queuedPromoTimer = 0;
    state.queuedPromo = null;
    state.promoOpen = true;
    state.sessionPromoSource = source;
    state.activePromoSource = source;
    state.activePromoMeta = promoMeta(meta);
    state.previousFocus = document.activeElement;
    if (source === "home_prompt") incrementHomePromptDailyCount();
    /* Umumiy kalit eski o'rnatishlar bilan moslik uchun qoladi, lekin
       sovish endi joyning O'Z kalitidan hisoblanadi. */
    storeNumber("promo_seen", Date.now());
    storeNumber("promo_seen:" + source, Date.now());
    trackEntrySeen(source, state.activePromoMeta);
    track("desktop_promo_seen", promoPayload(source, state.activePromoMeta));

    promoRoot.replaceChildren();
    promoRoot.dataset.source = source;
    promoRoot.hidden = false;
    var backdrop = element("button", "pdd-promo-backdrop");
    backdrop.type = "button";
    backdrop.setAttribute("aria-label", copy.dismiss);
    backdrop.addEventListener("click", dismissPromo);
    promoRoot.appendChild(backdrop);

    var shell = element("section", "pdd-promo-shell");
    shell.setAttribute("role", "dialog");
    shell.setAttribute("aria-modal", "true");
    shell.setAttribute("aria-labelledby", "pdd-promo-title");
    var close = element("button", "pdd-promo-close");
    close.type = "button";
    close.setAttribute("aria-label", copy.close);
    close.appendChild(icon("x"));
    close.addEventListener("click", dismissPromo);
    shell.appendChild(close);
    shell.appendChild(buildPromoVisual());

    /* Owner review 2026-11-10: picture, title, one short line and one
       action. No eyebrow, benefit chips or second "later" button; the
       close button and the backdrop still dismiss it. */
    var body = element("div", "pdd-promo-body");
    var title = element(
      "h2",
      "",
      contextualCopy ? contextualCopy.title : copy.promoTitle
    );
    title.id = "pdd-promo-title";
    body.appendChild(title);
    body.appendChild(
      element("p", "", contextualCopy ? contextualCopy.body : copy.promoBody)
    );
    body.appendChild(buildActions(source));
    body.appendChild(buildInlineStatus());
    shell.appendChild(body);
    promoRoot.appendChild(shell);
    syncControls();
    // Focus moves into the dialog itself, not onto the close button, so a
    // touch screen does not show a stuck focus ring around the X.
    shell.tabIndex = -1;
    try {
      shell.focus({ preventScroll: true });
    } catch (error) {
      shell.focus();
    }
    return true;
  }

  function closePromo() {
    if (!promoRoot) return;
    var previousFocus = state.previousFocus;
    state.promoOpen = false;
    state.errorCode = "";
    state.activePromoSource = "";
    state.activePromoMeta = {};
    promoRoot.hidden = true;
    delete promoRoot.dataset.source;
    promoRoot.replaceChildren();
    syncControls();
    if (!previousFocus || !previousFocus.isConnected || previousFocus.hidden) {
      // `#ad-sub-cont` bu yerdan olib tashlandi: u eski `#adov` overlayining
      // tugmasi edi, o'sha overlay bilan birga yo'q bo'ldi.
      previousFocus = document.querySelector(
        "#nav button.on, #pomp-ai-launcher"
      );
    }
    if (previousFocus && typeof previousFocus.focus === "function") {
      try {
        previousFocus.focus();
      } catch (error) {}
    }
    state.previousFocus = null;
  }

  function dismissPromo() {
    if (!state.promoOpen) return;
    track(
      "desktop_promo_dismissed",
      promoPayload(state.activePromoSource, state.activePromoMeta)
    );
    closePromo();
  }

  function buildAdDownloadBlock(meta) {
    var copy = text();
    var contextualCopy = promoCopyFor("ad_promo", meta);
    var block = element("section", "pdd-ad-download");
    block.dataset.pddAdDownload = "true";

    var heading = element("div", "pdd-ad-download-head");
    var badge = element("span", "pdd-ad-download-badge");
    var avatar = element("img", "");
    avatar.src = "/assets/hsk-ai-avatar.webp";
    avatar.alt = "";
    avatar.setAttribute("aria-hidden", "true");
    badge.appendChild(avatar);
    heading.appendChild(badge);
    var labels = element("span", "pdd-ad-download-copy");
    labels.appendChild(
      element("strong", "", contextualCopy ? contextualCopy.title : copy.adEntry)
    );
    labels.appendChild(
      element("small", "", contextualCopy ? contextualCopy.body : copy.adEntrySub)
    );
    heading.appendChild(labels);
    block.appendChild(heading);

    var media = buildPromoMedia("pdd-ad-download-media");
    if (media) block.appendChild(media);

    var actions = buildActions("ad_promo");
    actions.classList.add("pdd-ad-download-actions");
    block.appendChild(actions);
    block.appendChild(buildInlineStatus());
    return block;
  }

  function renderAdActions(host, meta) {
    if (!host) return;
    var firstImpression = !state.entrySeen.ad_promo;
    if (!host.querySelector("[data-pdd-ad-download]")) {
      host.replaceChildren(buildAdDownloadBlock(meta));
    }
    host.classList.add("pdd-ad-actions-host");
    host.hidden = false;
    trackEntrySeen("ad_promo", meta);
    if (firstImpression) {
      state.sessionPromoSource = "ad_promo";
      track("desktop_promo_seen", promoPayload("ad_promo", meta));
    }
    syncControls();
  }

  function hideAdActions(host) {
    if (!host) return;
    host.hidden = true;
    host.replaceChildren();
  }

  function syncMountedAdPromos() {
    state.adPromoMounts = state.adPromoMounts.filter(function (mount) {
      if (!mount.host || !mount.host.isConnected) return false;
      var visible = shouldShowAdPromoEntry();
      if (visible) {
        renderAdActions(mount.host, mount.meta);
      } else {
        hideAdActions(mount.host);
      }
      return true;
    });
  }

  function mountAdPromoTrigger(host, meta) {
    if (!host) return;
    var mount = null;
    state.adPromoMounts.forEach(function (candidate) {
      if (candidate.host === host) mount = candidate;
    });
    if (!mount) {
      mount = { host: host, meta: {} };
      state.adPromoMounts.push(mount);
    }
    mount.meta = promoMeta(meta);
    if (shouldShowAdPromoEntry()) {
      renderAdActions(host, mount.meta);
    } else {
      hideAdActions(host);
    }
  }

  function loadAvailability() {
    if (state.availabilityLoading) return;
    if (isDesktop || !telegramInitData()) {
      state.availabilityLoaded = true;
      renderProfile();
      return;
    }
    state.availabilityLoading = true;
    renderProfile();
    var statusUrl =
      STATUS_ENDPOINT +
      "?client_platform=" +
      encodeURIComponent(detectPlatform());
    fetch(statusUrl, {
      headers: { "X-Telegram-Init-Data": telegramInitData() }
    })
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            if (!response.ok || !data || data.ok !== true) {
              throw new Error("desktop_status_failed");
            }
            state.availabilityLoaded = true;
            state.availabilityError = false;
            state.enabled = data.enabled === true;
            state.platforms.macos = Boolean(
              data.platforms && data.platforms.macos
            );
            state.platforms.windows = Boolean(
              data.platforms && data.platforms.windows
            );
            state.platforms.android = Boolean(
              data.platforms && data.platforms.android
            );
            state.platforms.ios = Boolean(
              data.platforms && data.platforms.ios
            );
            state.androidPlayUrl = cleanPlayUrl(
              data.downloads && data.downloads.android_play
            );
            state.transferUrls.macos = cleanTransferUrl(
              data.downloads && data.downloads.macos,
              "macos"
            );
            state.transferUrls.windows = cleanTransferUrl(
              data.downloads && data.downloads.windows,
              "windows"
            );
            var promo =
              data.promo && typeof data.promo === "object" ? data.promo : {};
            var placements =
              promo.placements && typeof promo.placements === "object"
                ? promo.placements
                : {};
            state.promoEligible = promo.eligible === true;
            state.promoReason =
              typeof promo.reason === "string" ? promo.reason : "";
            state.autoTargetPlatform =
              typeof promo.target_platform === "string" &&
              APP_PROMO_PLATFORMS.indexOf(promo.target_platform) >= 0
                ? promo.target_platform
                : "";
            state.promoCooldownDays = cooldownDays(promo.cooldown_days);
            state.homePromptDailyLimit = Math.max(
              1,
              Math.min(
                3,
                Number(promo.daily_limit) || DEFAULT_HOME_PROMPT_DAILY_LIMIT
              )
            );
            var targets =
              promo.platform_targets && typeof promo.platform_targets === "object"
                ? promo.platform_targets
                : {};
            APP_PROMO_PLATFORMS.forEach(function (platform) {
              state.platformTargets[platform] = targets[platform] !== false;
            });
            state.promoMedia.url = safePromoMediaUrl(promo.media_url);
            state.promoMedia.type = state.promoMedia.url
              ? promoMediaType(promo.media_type)
              : "";
            if (!state.promoMedia.type) state.promoMedia.url = "";
            PROMO_SOURCES.forEach(function (source) {
              state.promoPlacements[source] = placements[source] === true;
            });
          });
      })
      .catch(function () {
        state.availabilityLoaded = true;
        state.availabilityError = true;
        state.enabled = false;
        state.platforms.macos = false;
        state.platforms.windows = false;
        state.platforms.ios = false;
        state.androidPlayUrl = "";
        state.transferUrls.macos = "";
        state.transferUrls.windows = "";
        state.homePromptDailyLimit = DEFAULT_HOME_PROMPT_DAILY_LIMIT;
        APP_PROMO_PLATFORMS.forEach(function (platform) {
          state.platformTargets[platform] = true;
        });
        state.promoMedia.url = "";
        state.promoMedia.type = "";
        state.promoEligible = false;
        state.promoReason = "";
        PROMO_SOURCES.forEach(function (source) {
          state.promoPlacements[source] = false;
        });
      })
      .then(function () {
        state.availabilityLoading = false;
        renderProfile();
        syncMountedAdPromos();
        if (!drainQueuedPromo()) schedulePromo();
      });
  }

  function trapDialogFocus(event, root) {
    if (event.key !== "Tab" || !root) return;
    var focusable = Array.prototype.slice.call(
      root.querySelectorAll(
        'button:not(:disabled), input:not(:disabled), [href], [tabindex]:not([tabindex="-1"])'
      )
    ).filter(function (node) {
      return !node.hidden && node.getClientRects().length > 0;
    });
    if (!focusable.length) return;
    var first = focusable[0];
    var last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  document.addEventListener("keydown", function (event) {
    if (state.destinationOpen) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeDestinationChooser(true);
      } else {
        trapDialogFocus(event, destinationRoot);
      }
      return;
    }
    if (event.key === "Escape" && state.promoOpen) {
      event.preventDefault();
      if (promoRoot && promoRoot.querySelector('[data-mode="success"]')) {
        closePromo();
      } else {
        dismissPromo();
      }
    }
  });

  window.PompDesktopDownload = {
    queuePromo: queuePromo,
    renderProfile: renderProfile,
    openProfileApps: openProfileApps,
    openProfileAppsSite: openProfileAppsSite,
    noteProfileAppsVisible: noteProfileAppsVisible,
    refreshAvailability: loadAvailability,
    mountAdPromoTrigger: mountAdPromoTrigger
  };

  renderProfile();
  loadAvailability();
})();
