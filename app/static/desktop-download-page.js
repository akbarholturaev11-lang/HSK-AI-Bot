(function () {
  "use strict";

  var STATUS_ENDPOINT = "/api/v3/apps/public-status";
  var params = new URLSearchParams(window.location.search || "");
  var supportedPlatforms = ["ios", "macos", "android", "windows"];
  // The iPhone choice opens the existing PWA, never the Telegram bot.
  var PWA_URL = "/iphone-pwa";
  var BOT_URL = "https://t.me/darsi_chini_bot";
  var socialApkFallbackArmed = false;
  var iosVideoUnavailable = false;

  function isAndroidSocialBrowser() {
    var agent = String(navigator.userAgent || "");
    return /Android/i.test(agent) &&
      /Instagram|FBAN|FBAV|FB_IAB|FB4A|TikTok|musical_ly|Bytedance|Aweme/i.test(agent);
  }

  function externalAndroidBrowserIntent() {
    var target = new URL(window.location.href);
    target.searchParams.set("platform", "android");
    target.hash = "";
    return "intent://" + target.host + target.pathname + target.search +
      "#Intent;scheme=" + target.protocol.slice(0, -1) +
      ";action=android.intent.action.VIEW;category=android.intent.category.BROWSABLE;" +
      "S.browser_fallback_url=" + encodeURIComponent(websiteApkBotLink()) + ";end";
  }
  var referralCode = /^[0-9a-f]{8}$/.test(String(params.get("ref") || ""))
    ? String(params.get("ref")) : "";
  var referralMode = params.get("mode") === "trial" ? "trial" : "discount";
  // Set by /i/<code> only while Friends is open: this visitor may already
  // study here, and then the code adds a friend instead of a new account.
  var friendCode = params.get("friend") === "1" ? referralCode : "";
  // The copy keys are prefixed per platform; `macos` is historically "mac".
  var COPY_KEY = { ios: "ios", macos: "mac", android: "android", windows: "windows" };
  // The quick guide keeps one step list per platform in the DOM; the prefix
  // says which slots to fill, the badge says whose instructions these are.
  var QUICK_PREFIX = { macos: "m", windows: "w", android: "a" };
  var QUICK_BADGE = { macos: "macOS", windows: "Windows", android: "Android" };

  function forPlatform(localized, suffix) {
    return localized[COPY_KEY[state.platform] + suffix];
  }
  var supportedLanguages = ["uz", "ru", "tj"];

  var COPY = {
    uz: {
      friendTitle: "HSK AI sizda bormi?",
      friendApp: "Ilovada ochish",
      friendSite: "Saytda ochish",
      friendTelegram: "Telegramda ochish",
      friendCode: "Ilovadagi kod",
      referralAndroidTitle: "Taklif bilan hisob ochish",
      referralAndroidBody: "APK’ni o‘rnating. Yangi hisob ochishdan oldin taklif kodini kiriting, so‘ng Google, Apple yoki Telegram bilan kiring. Taklif ilovadagi kirish va qurilma tekshiruvidan keyin hisoblanadi.",
      referralAndroidButton: "Telegram orqali davom etish",
      referralAndroidStatus: "Botda Start ni bosing — APK fayli chatga yuboriladi.",
      referralIosTitle: "Taklif qanday hisoblanadi?",
      referralIosBody: "Asosiy tugma HSK AI PWA’ni Safari’da ochadi. Taklif bonusi uchun quyidagi alohida Telegram havolasini bosing va botda 2 ta AI savoliga javob oling. PWA’ga kirishning o‘zi taklifni tasdiqlamaydi.",
      referralOtherTitle: "Chegirma taklifini telefonda oching",
      referralOtherBody: "Bu chegirma taklifining shartlari Android ilovasida yoki iPhone’dagi Telegram botida bajariladi. Taklif havolasini o‘sha qurilmada oching.",
      referralTrialTitle: "Do‘st taklifi bilan boshlang",
      referralTrialBody: "Yangi hisob ochishdan oldin ilovadagi taklif kodi maydoniga quyidagi kodni kiriting. Google, Apple yoki Telegram orqali kiring va 2 ta AI savoliga javob oling. Mavjud hisobga kirish yangi taklif sifatida hisoblanmaydi.",
      referralCodeLabel: "Taklif kodi",
      referralCopy: "Kodni nusxalash",
      referralOpen: "O‘rnatilgan ilovada ochish",
      referralManual: "Kodni belgilang va qo‘lda nusxalang.",
      iosSecurityTitle: "Bosh ekranga o‘rnatish",
      androidSecurityTitle: "O‘rnatishda ogohlantirish chiqishi mumkin",
      macSecurityTitle: "Birinchi ochishda ogohlantirish chiqishi mumkin",
      windowsSecurityTitle: "Birinchi ochishda ogohlantirish chiqishi mumkin",
      iosTitle: "iPhone va iPad uchun",
      iosDownload: "HSK AI PWA’ni ochish",
      iosStatus: "iPhone va iPad uchun HSK AI PWA mavjud. Uni Safari’da ochib, bosh ekranga qo‘shing.",
      iosSecurity: "PWA Safari orqali App Store’siz qo‘shiladi. Kurs, progress va Pro uchun avvalgi HSK AI hisobingizga kiring.",
      iosSteps: [
        ["PWA’ni Safari’da oching", "Yuqoridagi tugmani bosing. Ichki brauzerda bo‘lsangiz, hskai.app/iphone-pwa manzilini Safari’da oching."],
        ["Bosh ekranga qo‘shing", "Safari’da «Ulashish» → «Bosh ekranga qo‘shish» → «Qo‘shish» ni tanlang."],
        ["HSK AI’ga kiring", "Bosh ekrandagi ikonka orqali ilovani oching va oldingi hisobingizga bog‘langan Google yoki Telegram orqali kiring."],
      ],
      androidTitle: "Android uchun HSK AI",
      androidDownload: "APK yuklab olish",
      androidSecurity: "Android «noma’lum manbalar» haqida ogohlantirishi mumkin: ruxsat bering va davom eting. Bu — bizning rasmiy faylimiz.",
      androidSteps: [
        ["APK faylni yuklang", "Yuqoridagi tugma faylni telefoningizga saqlaydi."],
        ["Faylni oching va o‘rnating", "Yuklangan faylni bosing → «O‘rnatish»."],
        ["HSK AI hisobingizga kiring", "Ilovada mavjud Google, Apple yoki Telegram bilan kiring. Oldingi obuna va progress uchun o‘sha HSK AI hisobiga bog‘langan kirish usulidan foydalaning."],
      ],
      allTitle: "Barcha yuklamalar",
      allLead: "Har bir qurilma uchun oxirgi versiya.",
      allUnavailable: "hali chiqarilmagan",
      skip: "Yuklashga o‘tish",
      brandNote: "Ilovalar",
      eyebrow: "Kurs · progress · AI yordamchi",
      title: "Yuklab olish",
      lead: "Qurilmangizni tanlang",
      featureCourse: "Bir xil kurs va progress",
      featureAi: "Yon paneldagi AI yordamchi",
      featureUpdate: "Avtomatik yangilanish",
      readyLabel: "Tayyor installer",
      freeDownload: "Bepul yuklash",
      selectTitle: "Qurilmangizni tanlang",
      selectBody: "Qurilmangizni tanlang — mos fayl yoki havola ko‘rsatiladi.",
      selectDownload: "Avval qurilmangizni tanlang",
      loading: "Tayyorlanmoqda…",
      checking: "Mos versiya tekshirilmoqda.",
      unavailable: "Bu platforma uchun installer hali chiqarilmagan.",
      ready: "Fayl HSK AI rasmiy download serveridan yuklanadi.",
      opening: "Yuklash ochilmoqda…",
      downloadAgain: "Qayta yuklash",
      macTitle: "Mac uchun HSK AI",
      windowsTitle: "Windows uchun HSK AI",
      macDownload: "Mac uchun DMG yuklash",
      windowsDownload: "Windows uchun EXE yuklash",
      version: "Versiya {version}",
      guideEyebrow: "O‘rnatish",
      guideTitle: "Uch qadamda tayyor",
      macSteps: [
        ["DMG faylni yuklang", "Yuqoridagi tugma universal Mac installerini kompyuteringizga saqlaydi."],
        ["Applications ichiga tashlang", "DMG’ni oching va HSK AI ikonkasini Applications ustiga suring."],
        ["HSK AI hisobingizga kiring", "Ilovada mavjud Google, Apple yoki Telegram bilan kiring. Oldingi obuna va progress uchun o‘sha HSK AI hisobiga bog‘langan kirish usulidan foydalaning."]
      ],
      windowsSteps: [
        ["EXE setup’ni yuklang", "Yuqoridagi tugma Windows x64 installerini kompyuteringizga saqlaydi."],
        ["Install tugmasini bosing", "Setup’ni oching. Ilova joriy foydalanuvchi uchun o‘rnatiladi."],
        ["HSK AI hisobingizga kiring", "Ilovada mavjud Google, Apple yoki Telegram bilan kiring. Oldingi obuna va progress uchun o‘sha HSK AI hisobiga bog‘langan kirish usulidan foydalaning."]
      ],
      securityTitle: "Birinchi ochishda ogohlantirish chiqishi mumkin",
      macSecurity: "macOS bloklasa: Applications ichida HSK AI ustida o‘ng tugma → Open → Open. Hali ham bloklansa, System Settings → Privacy & Security → Open Anyway’ni bosing.",
      windowsSecurity: "Windows SmartScreen chiqsa: More info → Run anyway → Yes’ni bosing. Fayl nomi HSK AI ekanini tekshiring.",
      quickGuideEyebrow: "Yuklash boshlandi",
      quickGuideTitle: "Yuklab bo‘lgach, shunday oching",
      quickGuideLead: "Brauzerning yuqori o‘ngidagi yuklash belgisi tugashini kuting. Bu oynani hozircha yopmang.",
      quickGuideProgress: "Fayl yuklanmoqda",
      quickGuideClose: "Tushundim",
      quickGuideCloseAria: "Qo‘llanmani yopish",
      quickGuideFooter: "Google, Apple yoki Telegram bilan kiring. Boshqa kirish usulini mavjud hisobingiz profilidan ulang.",
      visualRightClick: "O‘ng tugma",
      visualMacOpen: "Open",
      visualOr: "yoki",
      visualSettings: "Privacy & Security",
      visualOpenAnyway: "Open Anyway",
      visualWindowsBlocked: "Windows kompyuteringizni himoya qildi",
      visualMoreInfo: "More info",
      visualRunAnyway: "Run anyway",
      visualInstall: "Install",
      visualOpenApp: "Ilovani ochish",
      macQuickSteps: [
        ["DMG’ni oching", "Downloads (↓) ichidan yuklangan .dmg faylini bosing."],
        ["Applications’ga torting", "Ochilgan oynada HSK AI ikonkasini Applications papkasiga suring."],
        ["Birinchi ochishda ogohlantirish chiqadi", "«Файл «HSK AI» не был открыт» oynasida «Готово» ni bosing. «Переместить в Корзину» ni bosmang."],
        ["System Settings’dan ruxsat bering", "Konfidensiallik va xavfsizlik bo‘limini oching, pastga tushing va «Все равно открыть» ni bosing."],
        ["Tasdiqlang", "Chiqqan oynada yana «Все равно открыть», so‘ng Touch ID yoki admin parolini kiriting."],
        ["Keychain’ga «Разрешать всегда» deng", "Ilova ochilganda parol so‘raladi. «Разрешать всегда» ni tanlang — shunda keyingi safar so‘ramaydi."]
      ],
      quickShotAlts: {
        m2: "DMG oynasi: HSK AI ikonkasi va Applications papkasi",
        m3: "macOS ogohlantirishi: «Файл «HSK AI» не был открыт»",
        m4: "System Settings, xavfsizlik bo‘limi: «Все равно открыть» tugmasi",
        m5: "Tasdiqlash oynasi: «Все равно открыть»",
        m5b: "Touch ID yoki admin paroli so‘rovi",
        m6: "Keychain so‘rovi, «Разрешать всегда» tugmasi ajratilgan"
      },
      windowsQuickSteps: [
        ["EXE’ni oching", "Downloads (↓) ichidan yuklangan .exe faylini bosing."],
        ["SmartScreen bloklasa", "Rasmdagi More info, keyin Run anyway va Yes’ni bosing."],
        ["O‘rnating va oching", "Install tugmasini bosing, so‘ng Start menyusidan ilovani oching."]
      ],
      androidQuickLead:
        "Yuklab olish tugashini kuting. Fayl bildirishnomada yoki «Yuklamalar» papkasida paydo bo‘ladi.",
      androidQuickSteps: [
        ["Yuklangan APK’ni oching", "Bildirishnomadagi faylni bosing yoki «Yuklamalar» papkasidan HSK AI faylini toping."],
        ["Shu manbadan o‘rnatishga ruxsat bering", "Android so‘rasa: «Sozlamalar» → «Shu manbadan o‘rnatishga ruxsat berish» ni yoqing va orqaga qayting."],
        ["«O‘rnatish» ni bosing", "Play Protect tekshiruvi chiqsa «Baribir o‘rnatish» ni tanlang. Bu — HSK AI rasmiy fayli."],
        ["HSK AI hisobingizga kiring", "Ilovada mavjud Google, Apple yoki Telegram bilan kiring. Oldingi obuna va progress uchun o‘sha HSK AI hisobiga bog‘langan kirish usulidan foydalaning."]
      ],
      mobileEyebrow: "Telefon orqali ochdingiz",
      mobileTitle: "Linkni kompyuteringizga yuboring",
      mobileBody:
        "Avval kompyuteringiz turini tanlang. Telefonda yuklangan DMG/EXE Downloads yoki Fayllarga tushadi, lekin faqat Mac yoki Windows’da ochiladi.",
      shareLink: "AirDrop yoki ulashish",
      copyLink: "Linkni nusxalash",
      copied: "Nusxalandi",
      shared: "Ulashish oynasi ochildi",
      copyFailed: "Avtomatik nusxalanmadi. Quyidagi linkni qo‘lda nusxalang.",
      manualLinkLabel: "Kompyuterda ochiladigan xavfsiz link",
      footer: "Kurs markazda. AI yordamchi sifatida."
    },
    ru: {
      friendTitle: "Уже есть HSK AI?",
      friendApp: "Открыть в приложении",
      friendSite: "Открыть на сайте",
      friendTelegram: "Открыть в Telegram",
      friendCode: "Код для приложения",
      referralAndroidTitle: "Создайте аккаунт по приглашению",
      referralAndroidBody: "Установите APK. Перед созданием аккаунта введите код приглашения, затем войдите через Google, Apple или Telegram. Приглашение засчитается после входа и проверки устройства в приложении.",
      referralAndroidButton: "Продолжить в Telegram",
      referralAndroidStatus: "Нажмите Start в боте — APK файл придёт в чат.",
      referralIosTitle: "Как засчитывается приглашение",
      referralIosBody: "Основная кнопка открывает HSK AI PWA в Safari. Чтобы приглашение засчиталось, отдельно откройте Telegram по ссылке ниже и получите в боте ответы на 2 вопроса к AI. Сам вход в PWA не подтверждает приглашение.",
      referralOtherTitle: "Откройте приглашение на телефоне",
      referralOtherBody: "Условия этого приглашения на скидку выполняются в Android-приложении или в Telegram-боте на iPhone. Откройте ссылку на соответствующем устройстве.",
      referralTrialTitle: "Начните по приглашению друга",
      referralTrialBody: "Перед созданием аккаунта введите указанный ниже код в поле приглашения. Войдите через Google, Apple или Telegram и получите ответы на 2 вопроса к AI. Вход в существующий аккаунт не считается новым приглашением.",
      referralCodeLabel: "Код приглашения",
      referralCopy: "Скопировать код",
      referralOpen: "Открыть установленное приложение",
      referralManual: "Выделите и скопируйте код вручную.",
      iosSecurityTitle: "Установка на экран «Домой»",
      androidSecurityTitle: "При установке может появиться предупреждение",
      macSecurityTitle: "При первом запуске может появиться предупреждение",
      windowsSecurityTitle: "При первом запуске может появиться предупреждение",
      iosTitle: "Для iPhone и iPad",
      iosDownload: "Открыть HSK AI PWA",
      iosStatus: "Для iPhone и iPad доступна HSK AI PWA. Откройте её в Safari и добавьте на экран «Домой».",
      iosSecurity: "Добавьте PWA через Safari без App Store. Для прежнего курса, прогресса и Pro войдите в тот же аккаунт HSK AI.",
      iosSteps: [
        ["Откройте PWA в Safari", "Нажмите кнопку выше. Если вы во встроенном браузере, откройте hskai.app/iphone-pwa в Safari."],
        ["Добавьте на экран «Домой»", "В Safari нажмите «Поделиться» → «На экран «Домой»» → «Добавить»."],
        ["Войдите в HSK AI", "Откройте иконку на экране «Домой» и войдите через Google или привязанный Telegram прежнего аккаунта."],
      ],
      androidTitle: "HSK AI для Android",
      androidDownload: "Скачать APK",
      androidSecurity: "Android может предупредить о «неизвестных источниках»: разрешите и продолжите. Это наш официальный файл.",
      androidSteps: [
        ["Скачайте APK", "Кнопка выше сохранит файл на телефон."],
        ["Откройте файл и установите", "Нажмите на скачанный файл → «Установить»."],
        ["Войдите в HSK AI", "Войдите через доступный Google, Apple или Telegram. Для прежней подписки и прогресса используйте способ входа, связанный с тем же аккаунтом HSK AI."],
      ],
      allTitle: "Все загрузки",
      allLead: "Последняя версия для каждого устройства.",
      allUnavailable: "ещё не выпущено",
      skip: "Перейти к загрузке",
      brandNote: "Приложения",
      eyebrow: "Курс · прогресс · AI-помощник",
      title: "Загрузка",
      lead: "Выберите устройство",
      featureCourse: "Единый курс и прогресс",
      featureAi: "AI-помощник в боковой панели",
      featureUpdate: "Автоматические обновления",
      readyLabel: "Установщик готов",
      freeDownload: "Бесплатная загрузка",
      selectTitle: "Выберите устройство",
      selectBody: "Выберите устройство — покажем подходящий файл или ссылку.",
      selectDownload: "Сначала выберите устройство",
      loading: "Подготавливаем…",
      checking: "Проверяем подходящую версию.",
      unavailable: "Установщик для этой платформы ещё не опубликован.",
      ready: "Файл загружается с официального сервера HSK AI.",
      opening: "Открываем загрузку…",
      downloadAgain: "Скачать ещё раз",
      macTitle: "HSK AI для Mac",
      windowsTitle: "HSK AI для Windows",
      macDownload: "Скачать DMG для Mac",
      windowsDownload: "Скачать EXE для Windows",
      version: "Версия {version}",
      guideEyebrow: "Установка",
      guideTitle: "Готово за три шага",
      macSteps: [
        ["Скачайте DMG", "Кнопка выше сохранит универсальный установщик для Mac."],
        ["Перетащите в Applications", "Откройте DMG и перетащите HSK AI в папку Applications."],
        ["Войдите в HSK AI", "Войдите через доступный Google, Apple или Telegram. Для прежней подписки и прогресса используйте способ входа, связанный с тем же аккаунтом HSK AI."]
      ],
      windowsSteps: [
        ["Скачайте EXE", "Кнопка выше сохранит установщик Windows x64."],
        ["Нажмите Install", "Откройте setup. Приложение установится для текущего пользователя."],
        ["Войдите в HSK AI", "Войдите через доступный Google, Apple или Telegram. Для прежней подписки и прогресса используйте способ входа, связанный с тем же аккаунтом HSK AI."]
      ],
      securityTitle: "При первом запуске может появиться предупреждение",
      macSecurity: "Если macOS блокирует запуск: в Applications нажмите правой кнопкой на HSK AI → Open → Open. Если не помогло: System Settings → Privacy & Security → Open Anyway.",
      windowsSecurity: "Если появился SmartScreen: нажмите Подробнее → Выполнить в любом случае → Да. Проверьте, что файл называется HSK AI.",
      quickGuideEyebrow: "Загрузка началась",
      quickGuideTitle: "После загрузки откройте так",
      quickGuideLead: "Дождитесь завершения загрузки у значка в правом верхнем углу браузера. Пока не закрывайте это окно.",
      quickGuideProgress: "Файл загружается",
      quickGuideClose: "Понятно",
      quickGuideCloseAria: "Закрыть инструкцию",
      quickGuideFooter: "Войдите через Google, Apple или Telegram. Другой способ входа добавляйте из профиля существующего аккаунта.",
      visualRightClick: "Правый клик",
      visualMacOpen: "Открыть",
      visualOr: "или",
      visualSettings: "Конфиденциальность и безопасность",
      visualOpenAnyway: "Всё равно открыть",
      visualWindowsBlocked: "Windows защитила ваш компьютер",
      visualMoreInfo: "Подробнее",
      visualRunAnyway: "Выполнить в любом случае",
      visualInstall: "Установить",
      visualOpenApp: "Открыть приложение",
      macQuickSteps: [
        ["Откройте DMG", "Нажмите загруженный файл .dmg в Downloads (↓)."],
        ["Перетащите в Applications", "В открывшемся окне перетащите иконку HSK AI в папку Applications."],
        ["При первом запуске появится предупреждение", "В окне «Файл «HSK AI» не был открыт» нажмите «Готово». Не нажимайте «Переместить в Корзину»."],
        ["Разрешите в System Settings", "Откройте «Конфиденциальность и безопасность», прокрутите вниз и нажмите «Все равно открыть»."],
        ["Подтвердите", "В следующем окне снова нажмите «Все равно открыть», затем подтвердите через Touch ID или пароль администратора."],
        ["В Keychain выберите «Разрешать всегда»", "При запуске приложение попросит пароль связки ключей. Нажмите «Разрешать всегда» — тогда больше спрашивать не будет."]
      ],
      quickShotAlts: {
        m2: "Окно DMG: иконка HSK AI и папка Applications",
        m3: "Предупреждение macOS: «Файл «HSK AI» не был открыт»",
        m4: "System Settings, раздел безопасности: кнопка «Все равно открыть»",
        m5: "Окно подтверждения: «Все равно открыть»",
        m5b: "Запрос Touch ID или пароля администратора",
        m6: "Запрос Keychain, кнопка «Разрешать всегда» выделена"
      },
      windowsQuickSteps: [
        ["Откройте EXE", "Нажмите загруженный файл .exe в Downloads (↓)."],
        ["Если появился SmartScreen", "Нажмите показанные ниже кнопки: «Подробнее», затем «Выполнить в любом случае»."],
        ["Установите и откройте", "Нажмите «Установить», затем откройте HSK AI через меню Пуск."]
      ],
      androidQuickLead:
        "Дождитесь окончания загрузки. Файл появится в уведомлении или в папке «Загрузки».",
      androidQuickSteps: [
        ["Откройте скачанный APK", "Нажмите файл в уведомлении или найдите HSK AI в папке «Загрузки»."],
        ["Разрешите установку из этого источника", "Если Android спросит: «Настройки» → «Разрешить установку из этого источника», затем вернитесь назад."],
        ["Нажмите «Установить»", "Если появится проверка Play Protect, выберите «Всё равно установить». Это наш официальный файл."],
        ["Войдите в HSK AI", "Войдите через доступный Google, Apple или Telegram. Для прежней подписки и прогресса используйте способ входа, связанный с тем же аккаунтом HSK AI."]
      ],
      mobileEyebrow: "Страница открыта на телефоне",
      mobileTitle: "Отправьте ссылку на компьютер",
      mobileBody:
        "Сначала выберите систему компьютера. Скачанный на телефон DMG/EXE попадёт в Загрузки или Файлы, но откроется только на Mac или Windows.",
      shareLink: "AirDrop или поделиться",
      copyLink: "Скопировать ссылку",
      copied: "Скопировано",
      shared: "Меню отправки открыто",
      copyFailed: "Не удалось скопировать автоматически. Скопируйте ссылку ниже вручную.",
      manualLinkLabel: "Безопасная ссылка для компьютера",
      footer: "Курс — в центре. AI — помощник."
    },
    tj: {
      friendTitle: "HSK AI доред?",
      friendApp: "Кушодан дар барнома",
      friendSite: "Кушодан дар сайт",
      friendTelegram: "Кушодан дар Telegram",
      friendCode: "Рамз барои барнома",
      referralAndroidTitle: "Ҳисобро бо даъват созед",
      referralAndroidBody: "APK-ро насб кунед. Пеш аз сохтани ҳисоб рамзи даъватро ворид карда, бо Google, Apple ё Telegram ворид шавед. Даъват пас аз воридшавӣ ва санҷиши дастгоҳ дар барнома ҳисоб мешавад.",
      referralAndroidButton: "Идома дар Telegram",
      referralAndroidStatus: "Дар бот Start-ро пахш кунед — файли APK ба чат меояд.",
      referralIosTitle: "Даъват чӣ гуна ҳисоб мешавад?",
      referralIosBody: "Тугмаи асосӣ HSK AI PWA-ро дар Safari мекушояд. Барои ҳисоб шудани даъват пайванди алоҳидаи Telegram-ро зер кунед ва дар бот ба 2 саволи AI ҷавоб гиред. Танҳо ворид шудан ба PWA даъватро тасдиқ намекунад.",
      referralOtherTitle: "Даъватро дар телефон кушоед",
      referralOtherBody: "Шартҳои ин даъвати тахфиф дар барномаи Android ё боти Telegram дар iPhone иҷро мешаванд. Пайвандро дар ҳамон дастгоҳ кушоед.",
      referralTrialTitle: "Бо даъвати дӯст оғоз кунед",
      referralTrialBody: "Пеш аз сохтани ҳисоб рамзи поёнро ба майдони даъват ворид кунед. Бо Google, Apple ё Telegram ворид шуда, ба 2 савол аз AI ҷавоб гиред. Воридшавӣ ба ҳисоби мавҷуда даъвати нав ҳисоб намешавад.",
      referralCodeLabel: "Рамзи даъват",
      referralCopy: "Нусхаи рамз",
      referralOpen: "Дар барномаи насбшуда кушодан",
      referralManual: "Рамзро интихоб карда дастӣ нусха гиред.",
      iosSecurityTitle: "Насб ба экрани асосӣ",
      androidSecurityTitle: "Ҳангоми насб огоҳӣ пайдо шуда метавонад",
      macSecurityTitle: "Ҳангоми кушодани аввал огоҳӣ пайдо шуда метавонад",
      windowsSecurityTitle: "Ҳангоми кушодани аввал огоҳӣ пайдо шуда метавонад",
      iosTitle: "Барои iPhone ва iPad",
      iosDownload: "Кушодани HSK AI PWA",
      iosStatus: "Барои iPhone ва iPad барномаи HSK AI PWA дастрас аст. Онро дар Safari кушоед ва ба экрани асосӣ илова кунед.",
      iosSecurity: "PWA-ро тавассути Safari бе App Store илова кунед. Барои курс, пешрафт ва Pro ба ҳамон ҳисоби HSK AI ворид шавед.",
      iosSteps: [
        ["PWA-ро дар Safari кушоед", "Тугмаи болоро пахш кунед. Агар дар браузери дохилӣ бошед, hskai.app/iphone-pwa-ро дар Safari кушоед."],
        ["Ба экрани асосӣ илова кунед", "Дар Safari «Мубодила» → «Ба экрани асосӣ» → «Илова кардан»-ро интихоб кунед."],
        ["Ба HSK AI ворид шавед", "Аз нишонаи экрани асосӣ барномаро кушоед ва бо Google ё Telegram-и пайвастшудаи ҳисоби пешина ворид шавед."],
      ],
      androidTitle: "HSK AI барои Android",
      androidDownload: "APK-ро боргирӣ кунед",
      androidSecurity: "Android метавонад дар бораи «манбаъҳои номаълум» огоҳӣ диҳад: иҷозат диҳед ва идома диҳед. Ин файли расмии мост.",
      androidSteps: [
        ["APK-ро боргирӣ кунед", "Тугмаи боло файлро ба телефони шумо мегузорад."],
        ["Файлро кушоед ва насб кунед", "Файли боргиришударо пахш кунед → «Насб кардан»."],
        ["Ба HSK AI ворид шавед", "Бо Google, Apple ё Telegram-и дастрас ворид шавед. Барои обуна ва пешрафти пешина роҳи ба ҳамон ҳисоби HSK AI пайвастшударо истифода баред."],
      ],
      allTitle: "Ҳамаи боргириҳо",
      allLead: "Версияи охирин барои ҳар дастгоҳ.",
      allUnavailable: "ҳанӯз нашр нашудааст",
      skip: "Гузаштан ба боргирӣ",
      brandNote: "Барномаҳо",
      eyebrow: "Курс · пешрафт · ёвари AI",
      title: "Боргирӣ",
      lead: "Дастгоҳи худро интихоб кунед",
      featureCourse: "Курс ва пешрафти умумӣ",
      featureAi: "Ёвари AI дар панели паҳлӯӣ",
      featureUpdate: "Навсозии автоматӣ",
      readyLabel: "Насбкунанда омода",
      freeDownload: "Боргирии ройгон",
      selectTitle: "Дастгоҳи худро интихоб кунед",
      selectBody: "Дастгоҳи худро интихоб кунед — файл ё пайванди мувофиқ нишон дода мешавад.",
      selectDownload: "Аввал дастгоҳро интихоб кунед",
      loading: "Омода мешавад…",
      checking: "Версияи мувофиқ санҷида мешавад.",
      unavailable: "Насбкунандаи ин платформа ҳоло нашр нашудааст.",
      ready: "Файл аз сервери расмии HSK AI бор мешавад.",
      opening: "Боргирӣ кушода мешавад…",
      downloadAgain: "Аз нав бор кардан",
      macTitle: "HSK AI барои Mac",
      windowsTitle: "HSK AI барои Windows",
      macDownload: "DMG барои Mac",
      windowsDownload: "EXE барои Windows",
      version: "Версияи {version}",
      guideEyebrow: "Насб",
      guideTitle: "Дар се қадам омода",
      macSteps: [
        ["DMG-ро бор кунед", "Тугмаи боло насбкунандаи универсалии Mac-ро нигоҳ медорад."],
        ["Ба Applications гузаронед", "DMG-ро кушоед ва HSK AI-ро ба Applications кашед."],
        ["Ба HSK AI ворид шавед", "Бо Google, Apple ё Telegram-и дастрас ворид шавед. Барои обуна ва пешрафти пешина роҳи ба ҳамон ҳисоби HSK AI пайвастшударо истифода баред."]
      ],
      windowsSteps: [
        ["EXE-ро бор кунед", "Тугмаи боло насбкунандаи Windows x64-ро нигоҳ медорад."],
        ["Install-ро пахш кунед", "Setup-ро кушоед. Барнома барои корбари ҷорӣ насб мешавад."],
        ["Ба HSK AI ворид шавед", "Бо Google, Apple ё Telegram-и дастрас ворид шавед. Барои обуна ва пешрафти пешина роҳи ба ҳамон ҳисоби HSK AI пайвастшударо истифода баред."]
      ],
      securityTitle: "Ҳангоми кушодани аввал огоҳӣ баромада метавонад",
      macSecurity: "Агар macOS роҳ надиҳад: дар Applications рӯи HSK AI тугмаи рост → Open → Open. Агар ҳанӯз баста бошад: System Settings → Privacy & Security → Open Anyway.",
      windowsSecurity: "Агар SmartScreen барояд: More info → Run anyway → Yes-ро пахш кунед. Номи файли HSK AI-ро санҷед.",
      quickGuideEyebrow: "Боргирӣ оғоз шуд",
      quickGuideTitle: "Пас аз боргирӣ ҳамин тавр кушоед",
      quickGuideLead: "То анҷоми боргирӣ дар нишонаи болои рости браузер интизор шавед. Ҳоло ин равзанаро напӯшед.",
      quickGuideProgress: "Файл бор шуда истодааст",
      quickGuideClose: "Фаҳмо",
      quickGuideCloseAria: "Пӯшидани дастур",
      quickGuideFooter: "Бо Google, Apple ё Telegram ворид шавед. Роҳи дигари воридшавиро аз профили ҳисоби мавҷуда пайваст кунед.",
      visualRightClick: "Тугмаи рост",
      visualMacOpen: "Кушодан",
      visualOr: "ё",
      visualSettings: "Махфият ва амният",
      visualOpenAnyway: "Ба ҳар ҳол кушодан",
      visualWindowsBlocked: "Windows компютери шуморо ҳифз кард",
      visualMoreInfo: "Маълумоти бештар",
      visualRunAnyway: "Ба ҳар ҳол иҷро кардан",
      visualInstall: "Насб кардан",
      visualOpenApp: "Кушодани барнома",
      macQuickSteps: [
        ["DMG-ро кушоед", "Дар Downloads (↓) файли .dmg-и боршударо пахш кунед."],
        ["Ба Applications кашед", "Дар тирезаи кушодашуда нишонаи HSK AI-ро ба папкаи Applications кашед."],
        ["Ҳангоми кушодани аввал огоҳӣ мебарояд", "Дар тирезаи «Файл «HSK AI» не был открыт» «Готово»-ро пахш кунед. «Переместить в Корзину»-ро пахш накунед."],
        ["Дар System Settings иҷозат диҳед", "«Конфиденциальность и безопасность»-ро кушоед, поён равед ва «Все равно открыть»-ро пахш кунед."],
        ["Тасдиқ кунед", "Дар тирезаи навбатӣ боз «Все равно открыть», сипас Touch ID ё пароли администраторро ворид кунед."],
        ["Дар Keychain «Разрешать всегда»-ро интихоб кунед", "Ҳангоми оғоз барнома пароли Keychain мепурсад. «Разрешать всегда»-ро пахш кунед — дигар намепурсад."]
      ],
      quickShotAlts: {
        m2: "Тирезаи DMG: нишонаи HSK AI ва папкаи Applications",
        m3: "Огоҳии macOS: «Файл «HSK AI» не был открыт»",
        m4: "System Settings, бахши амният: тугмаи «Все равно открыть»",
        m5: "Тирезаи тасдиқ: «Все равно открыть»",
        m5b: "Дархости Touch ID ё пароли администратор",
        m6: "Дархости Keychain, тугмаи «Разрешать всегда» ҷудо шудааст"
      },
      windowsQuickSteps: [
        ["EXE-ро кушоед", "Дар Downloads (↓) файли .exe-и боршударо пахш кунед."],
        ["Агар SmartScreen роҳ надиҳад", "Тугмаҳои расмро пахш кунед: «Маълумоти бештар», баъд «Ба ҳар ҳол иҷро кардан»."],
        ["Насб ва кушоед", "«Насб кардан»-ро пахш кунед ва баъд HSK AI-ро аз Start кушоед."]
      ],
      androidQuickLead:
        "То анҷоми боргирӣ интизор шавед. Файл дар огоҳинома ё дар ҷузвдони «Боргириҳо» пайдо мешавад.",
      androidQuickSteps: [
        ["APK-и боршударо кушоед", "Файлро дар огоҳинома пахш кунед ё дар ҷузвдони «Боргириҳо» HSK AI-ро ёбед."],
        ["Ба насб аз ин манбаъ иҷозат диҳед", "Агар Android пурсад: «Танзимот» → «Иҷозати насб аз ин манбаъ»-ро фаъол кунед ва баргардед."],
        ["«Насб кардан»-ро пахш кунед", "Агар санҷиши Play Protect барояд, «Ба ҳар ҳол насб кардан»-ро интихоб кунед. Ин файли расмии мост."],
        ["Ба HSK AI ворид шавед", "Бо Google, Apple ё Telegram-и дастрас ворид шавед. Барои обуна ва пешрафти пешина роҳи ба ҳамон ҳисоби HSK AI пайвастшударо истифода баред."]
      ],
      mobileEyebrow: "Саҳифа дар телефон кушода шуд",
      mobileTitle: "Пайвандро ба компютер фиристед",
      mobileBody:
        "Аввал системаи компютерро интихоб кунед. DMG/EXE-и дар телефон боршуда ба Downloads ё Files меафтад, вале танҳо дар Mac ё Windows кушода мешавад.",
      shareLink: "AirDrop ё фиристодан",
      copyLink: "Нусхаи пайванд",
      copied: "Нусха шуд",
      shared: "Равзанаи фиристодан кушода шуд",
      copyFailed: "Худкор нусха нашуд. Пайванди поёнро дастӣ нусха гиред.",
      manualLinkLabel: "Пайванди бехатар барои компютер",
      footer: "Курс дар марказ. AI ҳамчун ёрдамчӣ."
    }
  };

  /* Synchronously hydrated from a local static asset. Original copy is fallback. */
  var DOWNLOAD_UI=window.HSKAI_COURSE_I18N||{};
  supportedLanguages.forEach(function(language){
    var localized=DOWNLOAD_UI[language]||{};
    Object.keys(COPY[language]).forEach(function(key){
      if(typeof COPY[language][key]!=="string")return;
      var value=localized["downloadPage."+key];
      if(typeof value==="string"&&value)COPY[language][key]=value;
    });
  });

  var state = {
    language: initialLanguage(),
    platform: initialPlatform(),
    release: null
  };

  function initialLanguage() {
    // /uz/download/ and /tj/download/ arrive already in their language.
    var page = /^\/(uz|tj)\//.exec(window.location.pathname);
    if (page) return page[1];
    var requested = String(params.get("lang") || "").toLowerCase();
    if (supportedLanguages.indexOf(requested) >= 0) return requested;
    var remembered = window.HSKSiteLanguage && window.HSKSiteLanguage.get();
    if (remembered === "tg") remembered = "tj";
    if (supportedLanguages.indexOf(remembered) >= 0) return remembered;
    // A first visit has a stable Russian default, not an inferred browser locale.
    return "ru";
  }

  function detectedPlatform() {
    var agent = String(navigator.userAgent || "");
    // A phone is no longer a dead end: it gets the platform it is.
    if (/Android/i.test(agent)) return "android";
    if (/iPhone|iPod/i.test(agent)) return "ios";
    if (/iPad/i.test(agent)) return "ios";
    if (isMobile()) return "";
    var source = String(
      (navigator.userAgentData && navigator.userAgentData.platform) ||
        navigator.platform ||
        navigator.userAgent ||
        ""
    ).toLowerCase();
    if (source.indexOf("win") >= 0) return "windows";
    if (source.indexOf("mac") >= 0) return "macos";
    return "";
  }

  function initialPlatform() {
    if (referralCode && ["android", "ios"].indexOf(detectedPlatform()) >= 0)
      return detectedPlatform();
    var requested = String(params.get("platform") || "").toLowerCase();
    return supportedPlatforms.indexOf(requested) >= 0
      ? requested
      : detectedPlatform();
  }

  function copy() {
    return COPY[state.language];
  }

  function isMobile() {
    var userAgent = String(navigator.userAgent || "");
    return (
      /Android|iPhone|iPod/i.test(userAgent) ||
      (/iPad|Macintosh/i.test(userAgent) &&
        Number(navigator.maxTouchPoints || 0) > 1)
    );
  }

  function validRequestToken() {
    var token = String(params.get("request") || "");
    return /^[0-9a-f]{32}$/.test(token) ? token : "";
  }

  function setText(selector, value) {
    var node = document.querySelector(selector);
    if (node) node.textContent = value;
  }

  function applyLanguage() {
    var localized = copy();
    var htmlLanguage = state.language === "tj" ? "tg" : state.language;
    if (document.documentElement.lang !== htmlLanguage) {
      // /download, opened by someone who chose another language earlier.
      document.documentElement.lang = htmlLanguage;
      document.title = localized.title + " — HSK AI";
      setText("#page-title", localized.title);
    }
    var navigationCopy = (window.HSKAILocaleMap||function(_,fallback){return fallback})("ui.desktop_download_page.navigationCopy.copy1",{
      uz: { courses: "HSK kurslari", features: "Imkoniyatlar", guide: "Qo‘llanma", download: "Yuklab olish", language: "O‘zbekcha" },
      ru: { courses: "Курсы HSK", features: "Возможности", guide: "Руководство", download: "Скачать", language: "Русский" },
      tj: { courses: "Курсҳои HSK", features: "Имкониятҳо", guide: "Роҳнамо", download: "Боргирӣ", language: "Тоҷикӣ" }
    })[state.language];
    document.querySelectorAll("[data-nav-i18n]").forEach(function (node) {
      var value = navigationCopy[node.dataset.navI18n];
      if (value) node.textContent = value;
    });
    setText("[data-site-selected-lang]", navigationCopy.language);
    setText(".site-header .start-link", {
      uz: "Bepul boshlash", ru: "Начать бесплатно", tj: "Ройгон оғоз кардан"
    }[state.language]);
    var mobileMenu = document.querySelector(".site-header .mobile-nav summary");
    if (mobileMenu) {
      var menuLabel = {uz: "Menyu", ru: "Меню", tj: "Меню"}[state.language];
      mobileMenu.setAttribute("aria-label", menuLabel);
      mobileMenu.setAttribute("title", menuLabel);
    }
    if (window.HSKSiteLanguage) window.HSKSiteLanguage.set(state.language);
    document.querySelectorAll("[data-i18n]").forEach(function (node) {
      var value = localized[node.dataset.i18n];
      if (typeof value === "string") node.textContent = value;
    });
    document.querySelectorAll("[data-language]").forEach(function (link) {
      if (link.dataset.language === state.language) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    renderPlatform();
  }

  function platformEntry(platform) {
    return (
      (state.release && state.release.platforms && state.release.platforms[platform]) || null
    );
  }

  function releaseAvailable(platform) {
    var entry = platformEntry(platform);
    return Boolean(entry && entry.available && entry.download);
  }

  function transferUrl(platform) {
    if (!releaseAvailable(platform)) return "";
    var entry = platformEntry(platform);
    try {
      return new URL(String(entry.download), window.location.origin).toString();
    } catch (error) {
      return "";
    }
  }

  function shareDownloadUrl(platform) {
    if (!referralCode) return transferUrl(platform);
    if (!releaseAvailable(platform)) return "";
    var url = new URL("/apps", window.location.origin);
    url.searchParams.set("platform", platform);
    url.searchParams.set("lang", state.language);
    url.searchParams.set("ref", referralCode);
    if (referralMode === "trial") url.searchParams.set("mode", "trial");
    return url.toString();
  }

  function downloadUrl(platform) {
    var base = transferUrl(platform);
    // A learner who arrived from the Mini App carries a request token, and
    // the download is attributed by it. Losing it does not break the
    // download — it silently empties the funnel it feeds.
    var token = validRequestToken();
    if (!base || !token) return base;
    try {
      var url = new URL(base, window.location.origin);
      url.searchParams.set("request", token);
      return url.toString();
    } catch (error) {
      return base;
    }
  }

  function renderSteps() {
    if (supportedPlatforms.indexOf(state.platform) < 0) return;
    var steps = forPlatform(copy(), "Steps");
    if (!steps) return;
    ["one", "two", "three"].forEach(function (key, index) {
      var step = steps[index] || ["", ""];
      setText('[data-step-title="' + key + '"]', step[0]);
      setText('[data-step-body="' + key + '"]', step[1]);
    });
  }

  function renderQuickGuide() {
    var localized = copy();
    var steps = forPlatform(localized, "QuickSteps");
    if (!steps) {
      // iOS installs via Safari Home Screen instead of a binary installer; the
      // guide is closed rather than left holding another platform's steps.
      closeQuickGuide();
      return;
    }
    var guide = document.querySelector("[data-quick-guide]");
    var platform = document.querySelector("[data-quick-guide-platform]");
    var progress = document.querySelector("[data-quick-guide-progress]");
    var lead = document.querySelector("#quick-guide-lead");
    if (guide) guide.dataset.platform = state.platform;
    if (platform) platform.textContent = QUICK_BADGE[state.platform] || "";
    if (progress) progress.setAttribute("aria-label", localized.quickGuideProgress);
    // A phone has no download icon in a browser toolbar, so Android gets its
    // own opening line instead of the desktop one.
    if (lead) {
      lead.textContent =
        forPlatform(localized, "QuickLead") || localized.quickGuideLead;
    }
    document.querySelectorAll("[data-quick-guide-close-aria]").forEach(function (button) {
      button.setAttribute("aria-label", localized.quickGuideCloseAria);
    });
    var prefix = QUICK_PREFIX[state.platform];
    steps.forEach(function (step, index) {
      var key = prefix + (index + 1);
      setText('[data-quick-step-title="' + key + '"]', step[0]);
      setText('[data-quick-step-body="' + key + '"]', step[1]);
    });
    var alts = localized.quickShotAlts || {};
    document.querySelectorAll("[data-quick-shot-alt]").forEach(function (image) {
      image.setAttribute("alt", alts[image.dataset.quickShotAlt] || "");
    });
  }

  function openQuickGuide() {
    var guide = document.querySelector("[data-quick-guide]");
    if (!guide) return;
    // Without steps there is no guide to open — iOS just opens Telegram.
    if (!forPlatform(copy(), "QuickSteps")) return;
    renderQuickGuide();
    document.body.classList.add("quick-guide-open");
    if (typeof guide.showModal === "function") {
      if (!guide.open) guide.showModal();
    } else {
      guide.setAttribute("open", "");
    }
    try {
      guide.focus();
    } catch (error) {}
  }

  function closeQuickGuide() {
    var guide = document.querySelector("[data-quick-guide]");
    if (!guide) return;
    if (typeof guide.close === "function" && guide.open) guide.close();
    else guide.removeAttribute("open");
    document.body.classList.remove("quick-guide-open");
  }

  function renderInstallerStage() {
    var stage = document.querySelector("[data-installer-stage]");
    if (!stage) return;
    if (supportedPlatforms.indexOf(state.platform) < 0) {
      stage.hidden = true;
      stage.dataset.installerStage = "unselected";
      return;
    }
    stage.hidden = false;
    stage.dataset.installerStage = state.platform;
    if (state.platform === "windows") {
      stage.querySelector(".drag-arrow").textContent = "✓";
      stage.querySelector(".applications-folder span").textContent = "⊞";
      stage.querySelector(".applications-folder small").textContent = "Install";
    } else {
      stage.querySelector(".drag-arrow").textContent = "→";
      stage.querySelector(".applications-folder span").textContent = "A";
      stage.querySelector(".applications-folder small").textContent =
        "Applications";
    }
  }

  function renderPlatform() {
    var localized = copy();
    var selected = supportedPlatforms.indexOf(state.platform) >= 0;
    document.documentElement.dataset.platformSelected = selected
      ? "true"
      : "false";
    document.querySelectorAll("[data-platform]").forEach(function (button) {
      button.setAttribute(
        "aria-pressed",
        button.dataset.platform === state.platform ? "true" : "false"
      );
    });

    var prompt = document.querySelector("[data-platform-prompt]");
    var guide = document.querySelector("[data-platform-guide]");
    var security = document.querySelector("[data-platform-security]");
    if (prompt) prompt.hidden = selected;
    if (guide) guide.hidden = !selected;
    if (security) security.hidden = !selected;
    var iosInstall = document.querySelector("[data-ios-install]");
    if (iosInstall) iosInstall.hidden = state.platform !== "ios" || iosVideoUnavailable;
    if (iosInstall && state.platform === "ios") setText("[data-ios-video-title]", localized.iosSecurityTitle);
    var iosVideo = document.querySelector("[data-ios-video]");
    if (iosVideo) {
      iosVideo.preload = state.platform === "ios" ? "metadata" : "none";
      if (state.platform !== "ios") iosVideo.pause();
    }

    if (!selected) {
      setText("[data-download-title]", localized.selectTitle);
      setText("[data-download-label]", localized.selectDownload);
      renderInstallerStage();
      renderRelease();
      return;
    }

    setText("[data-download-title]", forPlatform(localized, "Title"));
    setText("[data-download-label]", forPlatform(localized, "Download"));
    setText("[data-security-copy]", forPlatform(localized, "Security"));
    // The heading is per platform too: on iOS nothing is installed, so
    // "a warning may appear on first open" would simply be untrue.
    setText("#security-title", forPlatform(localized, "SecurityTitle"));
    renderSteps();
    renderInstallerStage();
    renderQuickGuide();
    renderRelease();
  }

  function renderTransfer() {
    // Only the desktop installers are unusable on the phone that opened this
    // page. An APK is not, and iOS has nothing to transfer at all.
    var block = document.querySelector("[data-mobile-transfer]");
    if (block) {
      var desktopChoice =
        state.platform === "macos" || state.platform === "windows";
      block.hidden = !(isMobile() && desktopChoice);
    }
    var url = shareDownloadUrl(state.platform);
    var shareButton = document.querySelector("[data-share-link]");
    var copyButton = document.querySelector("[data-copy-link]");
    var input = document.querySelector("[data-transfer-link]");
    [shareButton, copyButton].forEach(function (button) {
      if (button) button.disabled = !url;
    });
    if (input) {
      input.value = url;
      input.setAttribute("aria-label", copy().manualLinkLabel);
    }
  }

  function referralPayload() {
    if (!referralCode) return "";
    if (referralMode === "trial") return referralCode;
    if (detectedPlatform() === "android") return "ra_" + referralCode;
    if (detectedPlatform() === "ios") return "ri_" + referralCode;
    return "";
  }

  function referralLinkFor(platform) {
    var prefix = referralMode === "trial" ? "" : platform === "android" ? "ra_" : "ri_";
    return BOT_URL + "?start=" + prefix + referralCode;
  }

  function websiteApkBotLink() {
    if (!referralCode) return BOT_URL + "?start=apk_web";
    return BOT_URL + "?start=apk_web_" +
      (referralMode === "trial" ? "rt_" : "ra_") + referralCode;
  }

  function renderSocialApkFallback(button, status, localized) {
    if (!socialApkFallbackArmed || state.platform !== "android" ||
        !isAndroidSocialBrowser()) return false;
    button.href = websiteApkBotLink();
    button.removeAttribute("aria-disabled");
    button.dataset.action = "open";
    setText("[data-download-label]", localized.referralAndroidButton);
    status.dataset.state = "ready";
    status.lastElementChild.textContent = localized.referralAndroidStatus;
    return true;
  }

  function renderReferral() {
    var block = document.querySelector("[data-referral-guide]");
    if (!block) return;
    block.hidden = !referralCode;
    if (!referralCode) return;
    var localized = copy();
    var platform = detectedPlatform();
    var kind = platform === "ios" ? "Ios" : referralMode === "trial" ? "Trial" : platform === "android" ? "Android" : "Other";
    setText("[data-referral-title]", localized["referral" + kind + "Title"]);
    setText("[data-referral-body]", localized["referral" + kind + "Body"]);
    setText("[data-referral-code-label]", localized.referralCodeLabel);
    setText("[data-referral-copy]", localized.referralCopy);
    setText("[data-referral-copy-status]", "");
    var payload = referralPayload();
    var field = document.querySelector("[data-referral-code]");
    var codeBlock = document.querySelector("[data-referral-code-block]");
    if (field) field.value = payload;
    if (codeBlock) codeBlock.hidden = !payload;
    var link = document.querySelector("[data-referral-link]");
    if (!link) return;
    link.hidden = platform !== "android" || !payload;
    link.removeAttribute("href");
    link.textContent = localized.referralOpen;
    if (!link.hidden) link.href = "pomp-hsk-ai://referral/" + payload;
    var iosReferralLink = document.querySelector("[data-referral-ios-link]");
    if (iosReferralLink) {
      iosReferralLink.hidden = platform !== "ios";
      if (platform === "ios") {
        iosReferralLink.href = referralLinkFor("ios");
        iosReferralLink.textContent = localized.referralAndroidButton;
      } else iosReferralLink.removeAttribute("href");
    }
  }

  /* Two ways that work on this device, and the code to type in the app. */
  function renderFriend() {
    var block = document.querySelector("[data-friend-guide]");
    if (!block) return;
    block.hidden = !friendCode;
    if (!friendCode) return;
    var localized = copy();
    var android = detectedPlatform() === "android";
    setText("[data-friend-title]", localized.friendTitle);
    setText("[data-friend-open]", android ? localized.friendApp : localized.friendSite);
    setText("[data-friend-telegram]", localized.friendTelegram);
    setText("[data-friend-code-label]", localized.friendCode);
    setText("[data-friend-copy]", localized.referralCopy);
    document.querySelector("[data-friend-code]").value = friendCode.toUpperCase();
    document.querySelector("[data-friend-open]").href = android ? friendAppUrl() : pwaLaunchUrl();
    document.querySelector("[data-friend-telegram]").href = friendBotUrl();
  }

  function friendBotUrl() {
    return BOT_URL + "?start=fr_" + friendCode;
  }

  /* The browser itself checks whether the Android app is installed: it opens
     the app, or goes on to the bot when there is none. */
  function friendAppUrl() {
    return "intent://friend/" + friendCode + "#Intent;scheme=pomp-hsk-ai;package=com.pomp.hskai;" +
      "S.browser_fallback_url=" + encodeURIComponent(friendBotUrl()) + ";end";
  }

  /* Where a friend link goes on by itself; empty: the learner chooses here.
     First what opened it, then only the apps that can exist there. The learner
     signed in to this browser never gets here: `/i/<code>` opened the course. */
  function friendRoute() {
    var agent = String(navigator.userAgent || "");
    if (/Telegram/i.test(agent) || window.TelegramWebviewProxy || window.TelegramWebview) return friendBotUrl();
    if (/Android/i.test(agent)) {
      // A browser inside another app cannot open `intent:` addresses.
      return /; wv\)/.test(agent) ? friendBotUrl() : friendAppUrl();
    }
    var ipad = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
    if (!ipad && !/iPhone|iPad|iPod/i.test(agent)) return "";
    // A page cannot see an app on the Home Screen. Where HSK AI was open in
    // this Safari before, it is probably there: do not send that learner away.
    return params.get("known") === "1" ? "" : friendBotUrl();
  }

  /* Once per tab, after the page is in the history: Back returns here. */
  function followFriendRoute() {
    var route = friendCode && friendRoute();
    if (!route) return;
    try {
      if (sessionStorage.getItem("hsk_friend_route") === friendCode) return;
      sessionStorage.setItem("hsk_friend_route", friendCode);
    } catch (error) { return; }
    window.setTimeout(function () { window.location.href = route; }, 0);
  }

  /* The code never travels to sign-in or onboarding in the address. The
     signed-in course page reads it here, once and only for an hour. */
  function rememberFriendCode() {
    try {
      localStorage.setItem("hsk_friend_code", JSON.stringify({ code: friendCode, at: Date.now() }));
    } catch (error) { /* The code on the page still works. */ }
  }

  function copyReferralCode() {
    copyCodeField("[data-referral-code]", "[data-referral-copy-status]");
  }

  function copyCodeField(fieldSelector, statusSelector) {
    var field = document.querySelector(fieldSelector);
    if (!field || !field.value) return;
    var value = field.value;
    var promise;
    try {
      promise = navigator.clipboard && typeof navigator.clipboard.writeText === "function"
        ? navigator.clipboard.writeText(value) : legacyCopy(value);
    } catch (error) {
      promise = Promise.reject(error);
    }
    Promise.resolve(promise).then(function () {
      setText(statusSelector, copy().copied);
    }).catch(function () {
      field.focus();
      field.select();
      setText(statusSelector, copy().referralManual);
    });
  }

  // Carry only the selected locale and allowlisted public acquisition tags
  // into the PWA; referral eligibility remains owned by the verified bot flow.
  function pwaLaunchUrl() {
    var url = new URL(PWA_URL, window.location.origin);
    url.searchParams.set("lang", state.language);
    ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "source"]
      .forEach(function (key) {
        var value = params.get(key);
        if (value && value.length <= 100) url.searchParams.set(key, value);
      });
    return url.pathname + url.search;
  }

  function renderRelease() {
    var localized = copy();
    renderFriend();
    renderReferral();
    var button = document.querySelector("[data-download-button]");
    var status = document.querySelector("[data-download-status]");
    var selected = supportedPlatforms.indexOf(state.platform) >= 0;
    var entry = selected ? platformEntry(state.platform) : null;

    renderTransfer();

    // iOS primarily opens the PWA; invitations retain their optional bot link.
    if (state.platform === "ios") {
      setText("[data-version]", "");
      setText("[data-published]", "");
      if (!button || !status) return;
      button.href = pwaLaunchUrl();
      button.removeAttribute("aria-disabled");
      button.dataset.action = "open";
      status.dataset.state = "ready";
      status.lastElementChild.textContent = localized.iosStatus;
      return;
    }

    setText(
      "[data-version]",
      !selected
        ? ""
        : entry && entry.version
        ? localized.version.replace("{version}", String(entry.version))
        : localized.checking
    );
    setText("[data-published]", (selected && entry && entry.published) || "");
    if (!button || !status) return;

    if (!selected) {
      button.href = "#";
      button.setAttribute("aria-disabled", "true");
      status.dataset.state = "choose";
      status.lastElementChild.textContent = localized.selectBody;
      return;
    }

    // After an in-app browser rejects the OS handoff, the same APK button
    // opens the bot, which sends the published direct-build APK into the chat.
    if (renderSocialApkFallback(button, status, localized)) return;

    var url = downloadUrl(state.platform);
    if (!url) {
      button.href = "#";
      button.setAttribute("aria-disabled", "true");
      status.dataset.state = state.release ? "error" : "checking";
      status.lastElementChild.textContent = state.release
        ? localized.unavailable
        : localized.checking;
      return;
    }

    button.href = url;
    button.removeAttribute("aria-disabled");
    button.dataset.action = "download";
    status.dataset.state = "ready";
    status.lastElementChild.textContent = localized.ready;
  }

  function setPlatform(platform) {
    if (supportedPlatforms.indexOf(platform) < 0) return;
    if (state.platform !== platform) socialApkFallbackArmed = false;
    state.platform = platform;
    resetTransferFeedback();
    renderPlatform();
    var nextUrl = new URL(window.location.href);
    nextUrl.searchParams.set("platform", platform);
    window.history.replaceState({}, "", nextUrl);
  }

  function keepVisitDetails(link) {
    // The page in the other language must still know the platform, the
    // invitation, the download request and the campaign of this visit.
    var next = new URL(link.href);
    new URLSearchParams(window.location.search).forEach(function (value, key) {
      if (key !== "lang") next.searchParams.set(key, value);
    });
    link.href = next.pathname + next.search;
  }

  function loadRelease() {
    fetch(STATUS_ENDPOINT, {
      headers: { Accept: "application/json" },
      cache: "no-store"
    })
      .then(function (response) {
        if (!response.ok) throw new Error("release_status_failed");
        return response.json();
      })
      .then(function (payload) {
        state.release = payload && payload.ok === true ? payload : {};
        renderRelease();
      })
      .catch(function () {
        state.release = {};
        renderRelease();
      });
  }

  function setTransferStatus(message, kind) {
    var status = document.querySelector("[data-transfer-status]");
    if (!status) return;
    status.textContent = message || "";
    status.dataset.state = kind || "";
  }

  function resetTransferFeedback() {
    var manual = document.querySelector("[data-transfer-manual]");
    if (manual) manual.hidden = true;
    setTransferStatus("", "");
  }

  function showManualTransfer(url) {
    var manual = document.querySelector("[data-transfer-manual]");
    var input = document.querySelector("[data-transfer-link]");
    if (input) input.value = url;
    if (manual) manual.hidden = false;
    setTransferStatus(copy().copyFailed, "error");
    if (input) {
      try {
        input.focus();
        input.select();
      } catch (error) {}
    }
  }

  function legacyCopy(value) {
    return new Promise(function (resolve, reject) {
      var helper = document.createElement("textarea");
      helper.className = "transfer-copy-helper";
      helper.value = value;
      helper.readOnly = true;
      helper.setAttribute("aria-hidden", "true");
      document.body.appendChild(helper);
      helper.select();
      var copied = false;
      try {
        copied = Boolean(
          document.execCommand && document.execCommand("copy")
        );
      } catch (error) {}
      helper.remove();
      if (copied) resolve();
      else reject(new Error("clipboard_unavailable"));
    });
  }

  function copyPublicTransfer(url) {
    var operation = null;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        operation = navigator.clipboard.writeText(url);
      }
    } catch (error) {}
    var copyOperation = operation
      ? Promise.resolve(operation).catch(function () {
          return legacyCopy(url);
        })
      : legacyCopy(url);
    return copyOperation
      .then(function () {
        setTransferStatus(copy().copied, "success");
      })
      .catch(function () {
        showManualTransfer(url);
        throw new Error("clipboard_unavailable");
      });
  }

  function sharePublicTransfer(url) {
    if (!navigator.share) return copyPublicTransfer(url);
    var payload = {
      title: "HSK AI",
      text: copy().mobileBody,
      url: url
    };
    try {
      if (navigator.canShare && !navigator.canShare(payload)) {
        return copyPublicTransfer(url);
      }
    } catch (error) {}
    var shareOperation = null;
    try {
      shareOperation = navigator.share(payload);
    } catch (error) {
      return copyPublicTransfer(url);
    }
    return Promise.resolve(shareOperation)
      .then(function () {
        setTransferStatus(copy().shared, "success");
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") return;
        return copyPublicTransfer(url);
      });
  }

  function bindEvents() {
    document.querySelectorAll("[data-platform]").forEach(function (button) {
      button.addEventListener("click", function () {
        setPlatform(button.dataset.platform);
      });
    });
    document.querySelectorAll("[data-language]").forEach(function (link) {
      link.addEventListener("click", function () { keepVisitDetails(link); });
    });

    var iosVideo = document.querySelector("[data-ios-video]");
    if (iosVideo) iosVideo.addEventListener("error", function () {
      // On missing media, the three written Safari steps stay visible.
      iosVideoUnavailable = true;
      var section = document.querySelector("[data-ios-install]");
      if (section) section.hidden = true;
    });
    var downloadButton = document.querySelector("[data-download-button]");
    if (downloadButton) {
      downloadButton.addEventListener("click", function (event) {
        if (downloadButton.getAttribute("aria-disabled") === "true") {
          event.preventDefault();
          return;
        }
        if (downloadButton.dataset.action === "open") return;
        if (state.platform === "android" && isAndroidSocialBrowser()) {
          // There is no reliable success callback for an external-browser
          // handoff. Arm a visible Telegram fallback *before* attempting it.
          event.preventDefault();
          socialApkFallbackArmed = true;
          renderRelease();
          try {
            window.location.assign(externalAndroidBrowserIntent());
          } catch (error) {
            // The now-visible button goes to Telegram on the next tap.
          }
          return;
        }
        var startedPlatform = state.platform;
        setText("[data-download-label]", copy().opening);
        openQuickGuide();
        window.setTimeout(function () {
          if (state.platform === startedPlatform) {
            setText("[data-download-label]", copy().downloadAgain);
          }
        }, 1200);
      });
    }

    document.querySelectorAll("[data-quick-guide-close]").forEach(function (button) {
      button.addEventListener("click", closeQuickGuide);
    });
    var quickGuide = document.querySelector("[data-quick-guide]");
    if (quickGuide) {
      quickGuide.addEventListener("close", function () {
        document.body.classList.remove("quick-guide-open");
      });
    }

    var referralCopyButton = document.querySelector("[data-referral-copy]");
    if (referralCopyButton) referralCopyButton.addEventListener("click", copyReferralCode);
    var friendOpen = document.querySelector("[data-friend-open]");
    if (friendOpen) friendOpen.addEventListener("click", rememberFriendCode);
    var friendCopy = document.querySelector("[data-friend-copy]");
    if (friendCopy) {
      friendCopy.addEventListener("click", function () {
        copyCodeField("[data-friend-code]", "[data-friend-copy-status]");
      });
    }

    var copyButton = document.querySelector("[data-copy-link]");
    if (copyButton) {
      copyButton.addEventListener("click", function () {
        var url = shareDownloadUrl(state.platform);
        if (url) copyPublicTransfer(url).catch(function () {});
      });
    }

    var shareButton = document.querySelector("[data-share-link]");
    if (shareButton) {
      shareButton.addEventListener("click", function () {
        var url = shareDownloadUrl(state.platform);
        if (url) sharePublicTransfer(url).catch(function () {});
      });
    }
  }

  function init() {
    bindEvents();
    var mobileTransfer = document.querySelector("[data-mobile-transfer]");
    // Hidden until a platform is chosen; renderTransfer decides from there.
    if (mobileTransfer) mobileTransfer.hidden = true;
    applyLanguage();
    loadRelease();
    if (document.readyState === "complete") followFriendRoute();
    else window.addEventListener("load", followFriendRoute);
  }

  init();
})();
