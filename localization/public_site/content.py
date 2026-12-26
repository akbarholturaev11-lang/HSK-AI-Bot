"""Reviewed public copy. Never derive marketing claims from user statistics."""

from datetime import date
import re
from urllib.parse import urlsplit

DOWNLOAD_PATH = "/download"

# Legal notices are kept outside PAGES so they are not treated as marketing pages.
AUTOMATIC_DIAGNOSTICS_DISCLOSURE = (
    "When enabled, Android and our browser apps automatically send technical error reports "
    "to help us fix failures. These reports contain codes, app version and timing, and "
    "are linked to your signed-in account. For an error in our browser apps they can also name "
    "the error type and the place in our own app code where it happened. "
    "They do not include your messages, lesson answers, "
    "audio, screenshots or payment details. After 30 days, account-linked reports no longer count "
    "toward affected-account totals. Scheduled cleanup then deletes the reports. Service interruptions "
    "or a backlog can delay deletion. Deleting your account also removes its reports. We do not share them "
    "with advertisers or other third parties for their own use; our hosting providers process them to operate HSK AI."
)

# /privacy shows it while course friends is open to everyone (openspec/changes/course-friends).
FRIENDS_DISCLOSURE = """<h2 id="friends">Friends and younger learners</h2>
<p>Friends is optional. Another learner becomes your friend only after both of you agree. A friend sees your name, avatar, streak, weekly XP and whether you studied today. Friendship does not show them your email address, Telegram account or payments. The weekly rating is separate: it shows every learner a name, avatar, XP, level and Pro mark, and in the Telegram Mini App also a Telegram username if there is one. Two friends can also agree to share one weekly goal: each then sees the XP the other earns towards it and can send them one ready-made reminder a day, never a text of their own. The shared goal and these reminders each have their own switch. You can remove or block a person, or switch Friends off, at any time. A person you blocked can no longer send you requests or challenges and is not told about it.</p>
<p>We protect learners who are under 13 or under the age of digital consent in their country. If your Telegram profile shows our bot your date of birth, we use it only to work out your age, and we take the country from your device's time zone. If we do not know your age, we ask for your year of birth once, when you first add someone from the rating or when someone from there asks you. You can close the question; until you answer, only those two things wait. We do not keep the date or year itself; we keep the time of the check and whether the protection applies and, for a protected learner, the month when it ends. Other learners never see any of this. If a learner has not told us their age, we do not know that they are younger.</p>
<p>A protected learner can be added only with their exact invite code or link and is not suggested to anyone, and HSK AI gives other learners no way to write to them. In the rating and in challenges other learners see a different first name; the learner's own name is shown only to friends and to people connected with them by an invitation or a code. A learner, parent or guardian can ask us through support to correct this or to delete the account.</p>
"""

GOOGLE_SIGNIN_PRIVACY_PAGES = {
    "/privacy/google-sign-in/uz/": {
        "lang": "uz",
        "title": "Google bilan kirish maxfiyligi — HSK AI",
        "description": "HSK AI Google bilan kirishida qaysi ma’lumotlar ishlatilishi haqida maxfiylik eslatmasi.",
        "updated": "17 oktyabr 2026",
        "h1": "Google bilan kirish: maxfiylik eslatmasi",
        "intro": "Bu eslatma HSK AI’da Google bilan kirish yoki Google hisobini mavjud HSK AI hisobiga ulash uchun qo‘llanadi.",
        "sections": [
            ("Qaysi ma’lumot ishlatiladi", "Google tasdiqlagan hisob identifikatori, email manzili, email tasdiqlanganligi holati va profil nomi olinadi. Bu ma’lumot Google bilan kirish va qaysi HSK AI hisobiga bog‘langanini ko‘rsatish uchun kerak."),
            ("Hisob qanday yaratiladi va bog‘lanadi", "Google orqali birinchi tasdiqlangan kirishda HSK AI hisobi yaratiladi; Telegram talab qilinmaydi. Shu Google hisobi bilan qayta kirish mavjud HSK AI hisobini ochadi. Boshqa kirish usulini mavjud hisobga ulash uchun avval o‘sha HSK AI hisobiga kirib, profildan ulashni boshlang. Email manzili hisoblarni birlashtirish uchun ishlatilmaydi."),
            ("Nima saqlanadi", "Google hisobining barqaror identifikatori kalitli HMAC ko‘rinishida saqlanadi. Bog‘langan hisob uchun email, email tasdiqlanganligi, profil nomi hamda ulash va oxirgi kirish vaqtlari saqlanishi mumkin."),
            ("Tokenlar va tashqi xizmatlar", "Google access va refresh tokenlari saqlanmaydi; HSK AI foydalanuvchi nomidan Google API’lariga murojaat qilmaydi. Google autentifikatsiyasi Google orqali, ilova esa HSK AI texnik infratuzilmasi orqali qayta ishlanadi."),
            ("Sizning tanlovingiz", "Google bilan kirishdan foydalanmaslik mumkin. Hisobda boshqa kirish usuli qolsa, bog‘lanishni HSK AI profilidagi Sozlamalar → Kirish usullari orqali uzish mumkin; bu boshqa qurilmalardagi sessiyalarni ham yakunlaydi. Hisobni o‘chirish so‘rovini ilovada yoki /account-deletion sahifasida yuborish mumkin. Savollar uchun ilovadagi yordam bo‘limidan foydalaning."),
        ],
    },
    "/privacy/google-sign-in/ru/": {
        "lang": "ru",
        "title": "Конфиденциальность входа через Google — HSK AI",
        "description": "Уведомление HSK AI о данных, используемых при входе через Google.",
        "updated": "17 октября 2026",
        "h1": "Вход через Google: конфиденциальность",
        "intro": "Это уведомление относится к входу через Google в HSK AI и к привязке Google-аккаунта к существующему аккаунту HSK AI.",
        "sections": [
            ("Какие данные используются", "Мы получаем подтверждённые Google идентификатор аккаунта, email, статус подтверждения email и имя профиля. Эти данные нужны для входа через Google и отображения связанного аккаунта HSK AI."),
            ("Как создаётся и связывается аккаунт", "При первом подтверждённом входе через Google создаётся аккаунт HSK AI; Telegram не требуется. Повторный вход с тем же Google открывает существующий аккаунт HSK AI. Чтобы добавить способ входа, сначала войдите в нужный аккаунт HSK AI и начните привязку из профиля. Email не используется для объединения аккаунтов."),
            ("Что хранится", "Стабильный идентификатор Google-аккаунта хранится в виде HMAC с секретным ключом. Для привязанного аккаунта могут храниться email, статус его подтверждения, имя профиля, а также время привязки и последнего входа."),
            ("Токены и внешние сервисы", "Google access- и refresh-токены не хранятся; HSK AI не обращается к Google API от имени пользователя. Аутентификация проходит через Google, а работа приложения обрабатывается технической инфраструктурой HSK AI."),
            ("Ваш выбор", "Вход через Google необязателен. Связь можно отключить в HSK AI: Профиль → Настройки → Способы входа, если остаётся другой способ входа; это завершит сессии на других устройствах. Запрос на удаление доступен в приложении и на /account-deletion. По вопросам используйте раздел поддержки в приложении."),
        ],
    },
    "/privacy/google-sign-in/tj/": {
        "lang": "tg",
        "title": "Махфияти воридшавӣ бо Google — HSK AI",
        "description": "Огоҳиномаи HSK AI дар бораи маълумоте, ки ҳангоми воридшавӣ бо Google истифода мешавад.",
        "updated": "17 октябри 2026",
        "h1": "Воридшавӣ бо Google: махфият",
        "intro": "Ин огоҳинома барои воридшавӣ бо Google ба HSK AI ва пайваст кардани ҳисоби Google ба ҳисоби мавҷудаи HSK AI мебошад.",
        "sections": [
            ("Кадом маълумот истифода мешавад", "Мо шиносномаи тасдиқшудаи ҳисоби Google, email, ҳолати тасдиқи email ва номи профилро мегирем. Ин маълумот барои воридшавӣ бо Google ва нишон додани ҳисоби пайвастшудаи HSK AI лозим аст."),
            ("Ҳисоб чӣ гуна сохта ва пайваст мешавад", "Ҳангоми воридшавии аввалини тасдиқшуда бо Google ҳисоби HSK AI сохта мешавад; Telegram лозим нест. Воридшавии такрорӣ бо ҳамон Google ҳисоби мавҷударо мекушояд. Барои илова кардани роҳи воридшавӣ аввал ба ҳисоби лозимаи HSK AI ворид шавед ва пайвасткуниро аз профил оғоз кунед. Email барои якҷо кардани ҳисобҳо истифода намешавад."),
            ("Чӣ нигоҳ дошта мешавад", "Шиносномаи доимии ҳисоби Google ба шакли HMAC бо калиди махфӣ нигоҳ дошта мешавад. Барои ҳисоби пайвастшуда email, ҳолати тасдиқи он, номи профил ва вақти пайвастшавӣ ё воридшавии охирин нигоҳ дошта шуда метавонанд."),
            ("Токенҳо ва хизматрасониҳои беруна", "Google access ва refresh token-ҳо нигоҳ дошта намешаванд; HSK AI аз номи корбар ба Google API муроҷиат намекунад. Тасдиқи шахсият тавассути Google ва кори барнома тавассути инфрасохтори техникии HSK AI анҷом меёбад."),
            ("Интихоби шумо", "Воридшавӣ бо Google ҳатмӣ нест. Агар роҳи дигари воридшавӣ боқӣ монад, пайвастро аз Профил → Танзимот → Роҳҳои воридшавӣ ҷудо кардан мумкин аст; ин сессияҳоро дар дастгоҳҳои дигар ҳам анҷом медиҳад. Дархости ҳазф дар барнома ё /account-deletion дастрас аст. Барои саволҳо бахши ёрии барномаро истифода баред."),
        ],
    },
}

# The unlocalized legal URL is Russian by default; Uzbek has its own locale URL.
GOOGLE_SIGNIN_PRIVACY_PAGES["/privacy/google-sign-in/"] = dict(
    GOOGLE_SIGNIN_PRIVACY_PAGES["/privacy/google-sign-in/ru/"]
)

PAGES = {
    "/": {
        "lang": "ru", "title": "HSK AI — официальный сайт приложения для изучения китайского языка",
        "description": "HSK AI — официальный сайт приложения: уроки китайского языка HSK 1–4, AI-репетитор, словарь, тесты и упражнения. Android, Windows, macOS, Telegram и PWA.",
        "h1": "HSK AI — изучайте китайский язык с курсами и AI",
        "intro": "Китайский по уровням HSK 1–4 с объяснениями на русском, узбекском и таджикском. Откройте страницу загрузки и начните первый доступный урок.",
        "sections": [
            ("Изучайте китайский с HSK AI", "Обучение организовано по уровням HSK 1–4: лексика, грамматика, диалоги и проверочные упражнения. Прогресс сохраняется в едином аккаунте HSK AI."),
            ("Словарь, тесты и AI-помощник", "Повторяйте слова, тренируйте произношение, задавайте вопросы AI и проверяйте понимание китайских предложений. Ответы AI могут содержать ошибки."),
            ("На телефоне, компьютере и в Telegram", "Используйте HSK AI на Android, macOS или Windows, через Telegram Mini App или веб-приложение PWA на iPhone. Доступность конкретных способов входа и оплаты зависит от версии."),
            ("Официальный сайт HSK AI", "Именно hskai.app — официальный адрес приложения HSK AI. Это самостоятельный образовательный продукт, а не сайт экзаменационного центра HSK. Здесь доступны загрузки, руководство, поддержка, политика конфиденциальности и удаление аккаунта."),
        ],
    },
    "/tj/": {
        "lang": "tg", "title": "HSK AI — омӯзиши забони чинӣ ба тоҷикӣ",
        "description": "HSK AI — платформаи омӯзиши чинӣ ба тоҷикӣ: HSK 1–4, луғат, тестҳо, AI ва барномаҳои Android, macOS, Windows ё Telegram Mini App.",
        "h1": "HSK AI — забони чиниро ба тоҷикӣ омӯзед",
        "intro": "Забони чиниро аз рӯйи сатҳҳои HSK бо шарҳи тоҷикӣ, ӯзбекӣ ё русӣ омӯзед. Саҳифаи боргириро кушоед ва дарси аввали дастрасро оғоз кунед.",
        "sections": [
            ("Курсҳои HSK 1–4", "Курсҳо калима, грамматика ва гуфтугӯро бо машқ мепайванданд. Дар HSK 1 аз ибораҳои сода оғоз кунед; барои идомаи омӯзиш маводи HSK 2, HSK 3 ва HSK 4 мавҷуд аст. Пешрафти дарсҳо дар барнома нишон дода мешавад."),
            ("AI барои фаҳмидани дарс", "Дар саволу ҷавоб аз AI шарҳи калима ё ҷумла пурсед. Барои талаффуз намунаи овозиро гӯш кунед ва такрор намоед; дар машқи овозӣ гуфтугӯ кунед. AI метавонад хато кунад: ҷавоби шубҳанокро бо маводи дарс ё омӯзгор санҷед."),
            ("Санҷиш ва такрор", "Тестҳо, луғат ва бахши хатоҳо барои мустаҳкам кардани мавод ҳастанд. Танҳо тарҷумаро аз ёд накунед: калимаро дар ҷумла истифода баред ва рӯзи дигар бе нигоҳ кардан ба ҷавоб такрор кунед."),
            ("Чӣ тавр оғоз кардан мумкин аст?", "Аз саҳифаи боргирӣ Android, macOS, Windows ё PWA барои iPhone-ро интихоб кунед. Бо роҳи дастрас ворид шуда, дарси аввали дастрасро кушоед. Telegram Mini App низ дастрас аст. Шартҳои истифодаи ройгон дар барнома нишон дода мешаванд."),
        ],
    },
    "/ru/": {
        "lang": "ru", "title": "HSK AI — китайский язык и курсы HSK",
        "description": "Изучайте китайский по курсам HSK 1–4 с AI и повторением слов. HSK AI поддерживает русский, таджикский и узбекский в Android, desktop и Telegram Mini App.",
        "h1": "HSK AI — учите китайский шаг за шагом",
        "intro": "Изучайте китайский по уровням HSK с объяснениями на русском, узбекском и таджикском. Откройте страницу загрузки и начните первый доступный урок.",
        "sections": [
            ("Курсы HSK 1–4", "Последовательные уроки HSK 1–4 объединяют лексику, грамматику, диалоги и задания. Результаты обучения сохраняются в аккаунте HSK AI."),
            ("Читайте объяснения на своём языке", "Выберите русский, таджикский или узбекский. Иероглиф, пиньинь и перевод помогают прочитать новое слово, услышать его и проверить значение."),
            ("Практикуйтесь с AI и аудио", "Задавайте конкретные вопросы о словах и предложениях, слушайте образец произношения и сверяйте ответы с уроком."),
            ("Выберите способ обучения", "На странице загрузки выберите Android, macOS, Windows или веб-приложение PWA для iPhone. Войдите доступным способом и откройте первый доступный урок. Telegram Mini App — ещё один вариант."),
        ],
    },
    "/uz/": {
        "lang": "uz", "title": "HSK AI — xitoy tili va HSK kurslari",
        "description": "HSK AI — xitoy tilini HSK 1–4 kurslari bilan o‘rganish, AI yordamchida mashq qilish va so‘zlarni takrorlash ilovasi. O‘zbek, rus va tojik tillarida.",
        "h1": "HSK AI — xitoy tilini bosqichma-bosqich o‘rganing",
        "intro": "Xitoy tilini HSK darajalari bo‘yicha o‘zbekcha, ruscha yoki tojikcha izohlar bilan o‘rganing. Yuklab olish sahifasini ochib, birinchi mavjud darsni boshlang.",
        "sections": [
            ("HSK 1–4 kurslari", "Bosqichma-bosqich HSK 1–4 darslari lug‘at, grammatika, dialog va mashqlarni birlashtiradi. O‘quv natijalari HSK AI hisobida saqlanadi."),
            ("Izohlarni o‘z tilingizda o‘qing", "O‘zbek, rus yoki tojik tilini tanlang. Iyeroglif, pinyin va tarjima yangi so‘zni o‘qish, tinglash va ma’nosini tekshirishga yordam beradi."),
            ("AI va audio bilan mashq qiling", "So‘z yoki gap haqida aniq savol bering, talaffuz namunasini tinglang va javobni dars bilan solishtiring."),
            ("O‘rganish usulini tanlang", "Yuklab olish sahifasidan Android, macOS, Windows yoki iPhone uchun PWA’ni tanlang. Hisobingizga kiring va birinchi mavjud darsni oching. Telegram Mini App’dan ham foydalanish mumkin."),
        ],
    },
    "/tj/hsk/": {
        "lang": "tg", "title": "HSK ба тоҷикӣ: курсҳои HSK 1–4 — HSK AI",
        "description": "Барои омӯзиши HSK ба тоҷикӣ аз куҷо оғоз кунем? Роҳнамои интихоби маводи HSK 1–4, машқи калимаҳо ва такрори дарсҳо дар HSK AI.",
        "h1": "HSK ба тоҷикӣ: роҳи омӯзиш аз дарс то машқ",
        "intro": "Дар HSK AI дарсҳои HSK 2.0 (сатҳҳои 1–4) ва маводи HSK 3.0 (N1–N3) мавҷуданд. Ин сатҳҳои барномаанд, на тавсифи расмии имтиҳон. Шартҳои дастрасиро дар барнома санҷед.",
        "sections": [
            ("HSK 1: асосҳоро мустаҳкам кунед", "Агар нав оғоз карда бошед, ба пинйин, оҳангҳо ва ҷумлаҳои кӯтоҳ диққат диҳед. Калимаи навро танҳо нахонед: онро гӯш кунед, такрор кунед ва бо маънояш пайваст намоед. Машқ: дӯстатон 对不起 — duìbuqǐ — мебахшед мегӯяд. Шумо чӣ мегӯед, то ӯро ором кунед? Ҷавоб: 没关系 — méi guānxi — ҳеҷ гап не. Ин ибораро баъд аз узрхоҳӣ истифода мебаранд."),
            ("HSK 2: аз калима ба ҷумла", "Пеш аз маводи нав санҷед, ки оё бе нигоҳ кардан ба тарҷума ҷумлаи сода сохта метавонед. Барои машқ як хабарро ба савол табдил диҳед, шахс ё вақтро иваз кунед ва фарқи маъноро шарҳ диҳед."),
            ("HSK 3: матнро бо маъно хонед", "Ҳангоми хондани гуфтугӯ аввал мавзӯъро фаҳмед, баъд калимаҳои ношиносро ҷудо кунед. Ҳар ҷумларо калима ба калима тарҷума накунед. Дар охир мазмунро бо чанд ҷумлаи кӯтоҳи худ бозгӯ кунед."),
            ("HSK 4: истифодаи дақиқтар", "Дар маводи HSK 4 ба интихоби калима ва робитаи ҷумлаҳо диққат диҳед. Ду ҷумлаи монандро муқоиса кунед: чаро дар яке ин калима муносиб аст? Барои ҷавоб аз мисолҳои дарс ва шарҳи AI истифода баред, сипас худатон мисол нависед."),
            ("Санҷиши дарсӣ ва муайян кардани сатҳи HSK", "Аввал маводи дирӯзаро аз хотир такрор кунед, баъд дарсро гузаред ва хатоҳоро таҳлил кунед. Санҷиши муайян кардани сатҳ барои интихоби оғози омӯзиш кумак мекунад. Санҷиши дарсӣ ва муайян кардани сатҳ ҷойи имтиҳони расмии озмоишии HSK-ро намегиранд. Шартҳои дастрасиро дар барнома санҷед."),
            ("Луғати забони хитоӣ ба тоҷикӣ", "Дар луғати HSK AI калимаҳои чиниро бо пинйин ва тарҷумаи тоҷикӣ омӯзед. Намуна: 你好 — nǐ hǎo — салом; 谢谢 — xièxie — раҳмат. Луғати пурра дар худи барнома дастрас аст; дар ин саҳифа танҳо намунаҳо оварда шудаанд."),
            ("Курсро дар куҷо кушоем?", "Барномаи HSK AI-ро барои Android, macOS ё Windows аз саҳифаи боргирӣ гиред ё PWA барои iPhone ва Telegram Mini App-ро истифода баред. HSK AI тоҷикӣ, русӣ ва ӯзбекиро дастгирӣ мекунад. Шартҳои дастрасӣ дар барнома нишон дода мешаванд."),
        ],
    },
    "/tj/learn-chinese/": {
        "lang": "tg", "title": "Омӯзиши забони чинӣ аз сифр ба тоҷикӣ — HSK AI",
        "description": "Забони чиниро аз сифр оғоз кунед: пинйин, оҳангҳо, иероглиф ва ҷумлаи аввал. Роҳнамои кӯтоҳи тоҷикӣ бо намуна ва машқи мустақилона.",
        "h1": "Забони чиниро аз сифр чӣ гуна омӯзем?",
        "intro": "Дар оғоз се чизро якҷо омӯзед: садо, шакли иероглиф ва маъно. HSK AI — платформаи AI барои омӯзандагони тоҷикзабон — барои ин кор курсҳои HSK 1–4 ва машқҳоро пешниҳод мекунад. Дар Android, PWA барои iPhone, компютер ва Telegram Mini App омӯзед.",
        "sections": [
            ("Алифбои забони хитоӣ: пинйин ва иероглиф", "Навишти чинӣ аз алифбои одии ҳарфӣ иборат нест: дар он иероглифҳо истифода мешаванд. Пинйин навишти талаффуз бо ҳарфҳои лотинӣ аст. Он тарҷума нест ва талаффузаш ҳамеша ба хондани ҳарфи лотинӣ дар тоҷикӣ монанд нест. Намунаи овозиро гӯш кунед ва баъд аз рӯйи пинйин такрор намоед."),
            ("Оҳанг ҷузъи калима аст", "Дар чинии мандарин чор оҳанги асосӣ ва оҳанги бетараф ҳаст. Масалан, 妈 — mā — модар; 马 — mǎ — асп. Оҳанги якум баланду ҳамвор аст; оҳанги сеюм ҳангоми алоҳида гуфтан паст шуда, боз боло меравад. Аломати болои садонокро нодида нагиред. Аввал ҳар калимаро ҷудо, баъд дар ҷумла гӯш кунед."),
            ("Иероглиф, пинйин ва маъно", "Барои ҳар калима се сутун созед: иероглиф, пинйин, маънои тоҷикӣ. Як сутунро пӯшонда, аз хотир ҷавоб диҳед. Агар танҳо пинйинро хонед, шинохтани худи иероглифро алоҳида машқ кунед."),
            ("Ҷумлаи аввалро тағйир диҳед", "Намуна: 我学中文。 — Wǒ xué Zhōngwén. — Ман забони чинӣ меомӯзам. Барои саволи «ҳа» ё «не» ҳиссачаи 吗 — ma-ро дар охири ҷумлаи хабарӣ илова кунед: 你学中文吗？ — Nǐ xué Zhōngwén ma? — Оё ту забони чинӣ меомӯзӣ? Санҷиш: барои «Ман забони чинӣ меомӯзам» кадом ҷонишин лозим аст — 我 (wǒ) ё 你 (nǐ)? Ҷавоб: 我 (wǒ) — ман; 你 (nǐ) — ту."),
            ("Машқи кӯтоҳи ҳаррӯза", "Пешниҳод: чанд дақиқа шунидан, як қисми дарс, баъд як ҷумлаи мустақилона. Рӯзи дигар аз хотир такрор кунед. Дар HSK AI луғат, тестҳо, машқи талаффуз ва пешрафт ҳастанд; AI барои саволҳо кумак мекунад. Русӣ ва ӯзбекӣ низ дастгирӣ мешаванд."),
            ("Барнома барои омӯзиши забони хитоӣ", "HSK AI як барномаи омӯзишӣ (илова) барои телефон ва компютер аст. Аз саҳифаи боргирӣ роҳи мувофиқро интихоб кунед ва дарси аввали дастрасро оғоз намоед."),
            ("Курси забони хитоӣ дар Душанбе — онлайн", "Агар дар Душанбе ё дигар шаҳри Тоҷикистон зиндагӣ кунед, метавонед бо HSK AI забони чиниро онлайн омӯзед. HSK AI барномаи омӯзишӣ аст, на маркази дарсҳои ҳузурӣ дар Душанбе."),
        ],
    },
    "/tj/ai-chinese-teacher/": {
        "lang": "tg", "title": "Ёрдамчии AI барои забони чинӣ ба тоҷикӣ — HSK AI",
        "description": "Аз AI барои омӯзиши чинӣ чӣ гуна истифода барем? Намунаи саволҳо ба тоҷикӣ, таҳлили ҷумла, машқи овозӣ ва санҷидани ҷавобҳои AI дар HSK AI.",
        "h1": "Ёрдамчии AI барои фаҳмидан ва машқ кардани чинӣ",
        "intro": "HSK AI омӯзиши пайдарпайро бо саволу ҷавоби AI мепайвандад. Барои омӯзандагони тоҷикзабон, бо дастгирии русӣ ва ӯзбекӣ. AI ба дарс кумак мекунад; ҷои омӯзгор ё санҷиши мустақили донишро пурра намегирад.",
        "sections": [
            ("Саволи мушаххас диҳед", "Намунаи савол: «我学中文。 — Wǒ xué Zhōngwén. — Ман забони чинӣ меомӯзам. Чаро калимаҳо бо ин тартибанд?» Намунаи шарҳи таҳриршуда: дар ҷумлаи сода аввал мубтадо, баъд феъл ва пуркунанда меоянд: 我 (wǒ) — мубтадо, 学 (xué) — феъл, 中文 (Zhōngwén) — пуркунанда. Ин тартиб барои ҳамин навъи ҷумла аст; ин ҷавоби зиндаи AI нест."),
            ("Аввал кӯшиши худро нишон диҳед", "Худатон ҷумла созед ва баъд пурсед: «Хатои ҷумлаам дар куҷост? Сабабро фаҳмон ва ба ман як машқи монанд деҳ». Бо ин роҳ шарҳ ба мушкили шумо дахл дорад. Ҷавоби тайёрро нусхабардорӣ накунед; ҷумлаи ислоҳшударо аз хотир нависед."),
            ("Овозро ба маъно пайваст кунед", "Дар машқи талаффуз аввал намунаро гӯш кунед, баъд такрор кунед. Барои гуфтугӯи AI мавзӯи шинос интихоб кунед: шиносоӣ, хӯрок ё нақшаи рӯз. Бо ҷумлаҳои кӯтоҳи сатҳи худ оғоз кунед ва калимаҳои курси охиринро истифода баред."),
            ("Ҷавобро санҷед", "AI метавонад тарҷума, оҳанг ё қоидаи грамматикаро нодуруст шарҳ диҳад. Агар ҷавоб ба маводи дарс мувофиқ набошад, аз омӯзгор ё манбаи боэътимод санҷед. Хатои шинохти овозро ҳамеша хатои дониши худ ҳисоб накунед."),
            ("Ба курс баргардед", "Пас аз саволу ҷавоб як машқи мустақилона кунед. Дар HSK AI курсҳои HSK 1–4, луғат, тестҳо, такрор ва пешрафт мавҷуданд. Барои оғоз барномаи Android ё компютерро гиред, PWA барои iPhone ё Telegram Mini App-ро кушоед; лимит ва шартҳои дастрасӣ дар барнома нишон дода мешаванд."),
        ],
    },
}


def _page(lang, group, content_group, title, description, h1, intro, sections):
    return {
        "lang": lang,
        "translation_group": group,
        "content_group": content_group,
        "title": title,
        "description": description,
        "h1": h1,
        "intro": intro,
        "sections": sections,
    }


PAGES.update({
    "/uz/hsk/": _page(
        "uz", "hsk", "hsk",
        "HSK imtihoniga tayyorgarlik: HSK 1–4 — HSK AI",
        "HSK 1–4 ni o‘zbek tilida o‘rganish: darslar, lug‘at, grammatika va mashqlar. HSK AI kurslari Android, iPhone uchun PWA, kompyuter va Telegram Mini App’da mavjud.",
        "HSK 1–4 ni bosqichma-bosqich o‘rganing",
        "HSK AI’da HSK 2.0 (1–4-darajalar) va HSK 3.0 (N1–N3) materiallari mavjud. Bu ilovadagi kurslar, imtihonning rasmiy tavsifi emas. Kirish shartlarini ilovada tekshiring.",
        [
            ("HSK 1: asoslardan boshlang", "Pinyin, ohanglar va kundalik iboralarni o‘rganing. Mashq: do‘stingiz 对不起 — duìbuqǐ — kechirasiz, dedi. Uni tinchlantirish uchun nima deysiz? Javob: 没关系 — méi guānxi — hech gap emas. Bu ibora uzrga javoban ishlatiladi."),
            ("HSK 2: gap tuzishni mashq qiling", "Tanish so‘zlarni yangi vaziyatda ishlating. Gapdagi shaxs yoki vaqtni almashtirib, ma’no qanday o‘zgarishini tekshiring."),
            ("HSK 3: matnni mazmuni bilan o‘qing", "Avval dialogning umumiy mazmunini tushuning, so‘ng notanish so‘zlarni ajrating. Oxirida fikrni o‘z so‘zlaringiz bilan qayta ayting."),
            ("HSK 4: aniqroq ifoda qiling", "O‘xshash so‘z va gaplarni dars misollari bilan taqqoslang. AI izohidan yordam sifatida foydalaning va o‘zingiz yangi misol tuzing."),
            ("HSK dars testlari va darajani aniqlash", "Darslarni ketma-ket o‘ting, dars testlarini bajaring va xatolarga qayting. Darajani aniqlash testi o‘qishni qayerdan boshlashni tanlashga yordam beradi. Dars testlari va daraja testi rasmiy HSK sinov imtihonining o‘rnini bosmaydi. Mavjud darajalar hamda kirish shartlari ilovaning o‘zida ko‘rsatiladi."),
        ],
    ),
    "/ru/hsk/": _page(
        "ru", "hsk", "hsk",
        "Подготовка к HSK: уровни 1–4 — HSK AI",
        "Изучайте HSK 1–4 с уроками, лексикой, грамматикой и практикой. Курсы HSK AI доступны на Android, в PWA для iPhone, на компьютере и в Telegram Mini App.",
        "Изучайте HSK 1–4 последовательно",
        "В HSK AI есть материалы HSK 2.0 (уровни 1–4) и HSK 3.0 (N1–N3). Это уровни курсов приложения, а не официальное описание экзамена. Условия доступа проверяйте в приложении.",
        [
            ("HSK 1: начните с основ", "Изучайте пиньинь, тоны и повседневные фразы. Проверьте себя: друг сказал 对不起 — duìbuqǐ — извини. Как ответить, что ничего страшного? Ответ: 没关系 — méi guānxi — ничего страшного. Так можно ответить на извинение."),
            ("HSK 2: практикуйте построение фраз", "Используйте знакомую лексику в новой ситуации. Меняйте в предложении человека или время и проверяйте, как меняется смысл."),
            ("HSK 3: читайте, понимая содержание", "Сначала уловите общий смысл диалога, затем разберите незнакомые слова. В конце перескажите содержание своими словами."),
            ("HSK 4: выражайте мысли точнее", "Сравнивайте похожие слова и предложения на примерах из урока. Используйте объяснение AI как подсказку и составьте собственный пример."),
            ("Учебные тесты HSK и определение уровня", "Проходите уроки по порядку, выполняйте учебные тесты и возвращайтесь к ошибкам. Тест определения уровня помогает выбрать начало обучения. Учебные тесты и проверка уровня не заменяют официальный пробный экзамен HSK. Доступные уровни и условия доступа показаны в приложении."),
        ],
    ),
    "/uz/learn-chinese/": _page(
        "uz", "learn-chinese", "learn-chinese",
        "Xitoy tilini noldan o‘rganish — HSK AI",
        "Xitoy tilini noldan boshlang: pinyin, ohanglar, iyerogliflar va sodda gaplar. O‘zbek tilidagi tavsiyalar va HSK AI kurslari.",
        "Xitoy tilini noldan qanday o‘rganish kerak?",
        "Boshida tovush, iyeroglif va ma’noni birga o‘rganing. HSK AI darslari xitoy tilini HSK 1–4 bosqichlari bo‘yicha o‘rganish va mashq qilishga yordam beradi.",
        [
            ("Xitoy tili alifbosi: pinyin va iyeroglif", "Xitoy yozuvida oddiy harfli alifbo emas, iyerogliflar ishlatiladi. Pinyin xitoycha tovushlarni lotin harflarida ko‘rsatadi; u tarjima emas. Harfni o‘qish bilan cheklanmay, audio namunani tinglang va takrorlang."),
            ("Ohangni ham eshiting", "Mandarin tilida to‘rtta asosiy ohang va neytral ohang bor. Masalan, 妈 — mā — ona; 马 — mǎ — ot. Birinchi ohang tekis, uchinchi ohang pastga tushib ko‘tariladi (alohida aytilganda)."),
            ("Iyeroglif, pinyin va tarjima", "Har bir yangi so‘zni uch tomondan eslab qoling: iyeroglifini taning, pinyinini ayting va ma’nosini tushuntiring. Bir ustunni yopib, javobni xotiradan toping."),
            ("Birinchi gapni o‘zgartirib ko‘ring", "我学中文。 — Wǒ xué Zhōngwén. — Men xitoy tilini o‘rganyapman. Mashq: «Sen xitoy tilini o‘rganyapsanmi?» deb so‘rang. Javob: 你学中文吗？ — Nǐ xué Zhōngwén ma? 吗 (ma) darak gap oxirida ha/yo‘q savolini hosil qiladi."),
            ("Qisqa mashqni odat qiling", "Bir darsni o‘ting, bir necha so‘zni takrorlang va mustaqil gap tuzing. HSK AI’da kurs, lug‘at, testlar va talaffuz mashqlari mavjud; kirish shartlari ilovada ko‘rsatiladi."),
        ],
    ),
    "/ru/learn-chinese/": _page(
        "ru", "learn-chinese", "learn-chinese",
        "Как учить китайский язык с нуля самостоятельно — HSK AI",
        "Начните с нуля: пиньинь, тоны, иероглифы и простые фразы. Практические советы и курсы HSK AI.",
        "Как учить китайский язык с нуля?",
        "С самого начала связывайте звучание, иероглиф и значение. Уроки HSK AI помогают изучать китайский по уровням HSK 1–4 и сразу переходить к практике.",
        [
            ("Китайский алфавит: иероглифы и пиньинь", "Китайское письмо использует иероглифы, а не обычный буквенный алфавит. Пиньинь записывает китайские звуки латинскими буквами, но не является переводом. Слушайте аудиообразец и повторяйте, а не полагайтесь только на чтение."),
            ("Слушайте тоны", "В мандаринском китайском четыре основных тона и нейтральный тон. Например, 妈 — mā — мама; 马 — mǎ — лошадь. Первый тон ровный, третий в изолированном произношении понижается и поднимается."),
            ("Иероглиф, пиньинь и перевод", "Запоминайте новое слово с трёх сторон: узнавайте иероглиф, произносите пиньинь и вспоминайте значение. Закройте один столбец и проверьте себя."),
            ("Измените первую фразу", "我学中文。 — Wǒ xué Zhōngwén. — Я учу китайский. Задание: спросите «Ты учишь китайский?». Ответ: 你学中文吗？ — Nǐ xué Zhōngwén ma? Частица 吗 (ma) в конце утвердительного предложения образует вопрос с ответом «да» или «нет»."),
            ("Занимайтесь небольшими подходами", "Пройдите урок, повторите несколько слов и составьте собственную фразу. В HSK AI есть курсы, словарь, тесты и упражнения на произношение; условия доступа показаны в приложении."),
        ],
    ),
    "/uz/ai-chinese-teacher/": _page(
        "uz", "ai-teacher", "ai-teacher",
        "Xitoy tilini o‘rganishda AI yordamchi — HSK AI",
        "AI yordamchidan xitoycha so‘z va gaplarni qanday tushuntirib berishni so‘rash mumkin? Namuna savollar, ovozli mashq va javobni tekshirish bo‘yicha yo‘riqnoma.",
        "AI yordamchi bilan xitoy tilini tushuning va mashq qiling",
        "HSK AI kurs darslarini AI savol-javobi bilan birlashtiradi. Yordamchidan aniq so‘z, gap yoki xato haqida so‘rang; AI javobini dars bilan tekshirib boring.",
        [
            ("Savolni aniq bering", "Namuna savol: «我学中文。 — Wǒ xué Zhōngwén. — Men xitoy tilini o‘rganyapman. Nega so‘zlar shu tartibda?» Tahrirlangan izoh namunasi: bunday sodda gapda avval ega, keyin fe’l va to‘ldiruvchi keladi: 我 (wǒ) — ega, 学 (xué) — fe’l, 中文 (Zhōngwén) — to‘ldiruvchi. Bu AI’ning jonli javobi emas."),
            ("Avval o‘zingiz urinib ko‘ring", "O‘z gapingizni yozib, xatoni va sababini so‘rang. Keyin o‘xshash mashq so‘rab, tuzatilgan gapni xotiradan qayta yozing."),
            ("Ovoz bilan mashq qiling", "Talaffuz bo‘limidagi namunani tinglang va takrorlang. Ovozli suhbatda qisqa va tanish mavzudan boshlang; kerakli funksiya ilovadagi tegishli bo‘limda ochiladi."),
            ("Javobni tekshiring", "AI ba’zan tarjima, ohang yoki grammatikani noto‘g‘ri izohlashi mumkin. Shubhali javobni dars materiali yoki o‘qituvchi bilan solishtiring."),
            ("Mashqni kursga qaytaring", "AI izohidan keyin shu mavzuga oid testni bajaring yoki o‘zingiz yangi gap tuzing. Bepul foydalanish limitlari va obuna shartlari ilovada ko‘rsatiladi."),
        ],
    ),
    "/ru/ai-chinese-teacher/": _page(
        "ru", "ai-teacher", "ai-teacher",
        "AI-помощник для изучения китайского — HSK AI",
        "Как спрашивать AI о китайских словах и предложениях: примеры запросов, голосовая практика и проверка ответов.",
        "Разбирайте китайский и практикуйтесь с AI-помощником",
        "HSK AI объединяет последовательные уроки с вопросами к AI. Спрашивайте о конкретном слове, предложении или ошибке и сверяйте ответ с материалом урока.",
        [
            ("Задавайте конкретный вопрос", "Пример вопроса: «我学中文。 — Wǒ xué Zhōngwén. — Я учу китайский. Почему слова стоят именно так?» Пример редакционного объяснения: в таком простом предложении сначала идёт подлежащее, затем глагол и дополнение: 我 (wǒ) — подлежащее, 学 (xué) — глагол, 中文 (Zhōngwén) — дополнение. Это не ответ AI в реальном времени."),
            ("Сначала попробуйте сами", "Напишите собственную фразу, затем спросите, где ошибка и почему. Попросите похожее упражнение и попробуйте восстановить исправленное предложение по памяти."),
            ("Практикуйте произношение", "Слушайте аудиообразец в разделе произношения и повторяйте. В голосовом разговоре начните с короткой знакомой темы; функция открывается в соответствующем разделе приложения."),
            ("Проверяйте ответы", "AI иногда ошибается в переводе, тонах или грамматике. Сомнительное объяснение сравните с уроком или уточните у преподавателя."),
            ("Возвращайтесь к курсу", "После объяснения выполните тест по теме или составьте собственную фразу. Бесплатные лимиты и условия подписки показаны в приложении."),
        ],
    ),
    "/tj/guide/": _page(
        "tg", "guide", "guide",
        "Роҳнамои истифодаи HSK AI — курс, AI ва обуна",
        "Роҳнамои HSK AI ба тоҷикӣ: аз куҷо оғоз кардан, чӣ гуна истифода бурдани курс ва AI, ва чӣ гуна харидани обуна.",
        "Роҳнамои HSK AI",
        "Дар ин ҷо тарзи оғоз, истифодаи курс ва функсияҳо, инчунин қадамҳои обуна шарҳ дода мешаванд. Шартҳои дастрасӣ ва нархи ҷорӣ ҳамеша дар худи барнома нишон дода мешаванд.",
        [
            ("Оғоз ва омӯзиш", "Дар iPhone/iPad аз саҳифаи «Боргирӣ» HSK AI PWA-ро дар Safari кушоед: «Мубодила» → «Ба экрани асосӣ» → «Илова кардан». Барои Android ва desktop барномаи мувофиқро гиред; Telegram Mini App низ дастрас аст. Бо ҳисоби HSK AI-и пешина ворид шавед."),
            ("Курс ва функсияҳо", "Дарсҳо луғат, грамматика ва машқро мепайванданд. Тестҳоро анҷом диҳед, талаффузро машқ кунед ва ба хатоҳо баргардед."),
            ("Обуна ва пардохт", "Муддатро интихоб кунед, нархи дар экрани пардохт нишон додашударо бинед ва танҳо бо реквизитҳои ҳамон экран пардохт кунед. Ҳангоми пардохти дастӣ, агар экран талаб кунад, расидро фиристед. Барои пардохти худкор расид лозим нест."),
        ],
    ),
    "/ru/guide/": _page(
        "ru", "guide", "guide",
        "Руководство HSK AI: курс, функции и подписка",
        "Руководство HSK AI на русском: с чего начать, как пользоваться курсом и AI, как оформить подписку и подтвердить оплату.",
        "Руководство HSK AI",
        "Здесь собраны инструкции по началу обучения, курсу и функциям, а также по оформлению подписки. Актуальные условия доступа и цены всегда отображаются в приложении.",
        [
            ("Начало обучения", "На iPhone/iPad откройте HSK AI PWA со страницы «Скачать» в Safari, затем «Поделиться» → «На экран «Домой»» → «Добавить». Для Android и desktop скачайте соответствующее приложение; Telegram Mini App остаётся дополнительным способом. Для сохранения прогресса войдите в прежний аккаунт HSK AI."),
            ("Курс и функции", "Уроки объединяют лексику, грамматику и практику. Выполняйте тесты, тренируйте произношение и возвращайтесь к ошибкам."),
            ("Подписка и оплата", "Выберите срок, проверьте цену на экране оплаты и используйте только показанные там реквизиты. При ручной оплате отправьте подтверждение, если это требуется на экране. При автоматической оплате чек не нужен."),
        ],
    ),
    "/uz/guide/": _page(
        "uz", "guide", "guide",
        "HSK AI qo‘llanmasi: kurs, funksiyalar va obuna",
        "HSK AI o‘zbekcha qo‘llanmasi: boshlash, kurs va AI funksiyalaridan foydalanish, obunani olish va to‘lovni tasdiqlash.",
        "HSK AI qo‘llanmasi",
        "Bu bo‘limda o‘qishni boshlash, kurs va funksiyalardan foydalanish hamda obuna olish tartibi tushuntiriladi. Joriy kirish shartlari va narx ilovaning o‘zida ko‘rsatiladi.",
        [
            ("O‘qishni boshlash", "iPhone/iPad’da «Yuklab olish» sahifasidan HSK AI PWA’ni Safari’da oching: «Ulashish» → «Bosh ekranga qo‘shish» → «Qo‘shish». Android va desktop uchun mos ilovani yuklang; Telegram Mini App ham alohida variant. Progressni saqlash uchun avvalgi HSK AI hisobingizga kiring."),
            ("Kurs va funksiyalar", "Darslarda lug‘at, grammatika va mashqlar birlashadi. Testlarni bajaring, talaffuzni mashq qiling va xatolaringizga qayting."),
            ("Obuna va to‘lov", "Muddatni tanlang, to‘lov oynasidagi narxni tekshiring va faqat o‘sha yerda ko‘rsatilgan rekvizitlardan foydalaning. Qo‘lda to‘lovda ekranda so‘ralsa, chek yuboring. Avtomatik to‘lovda chek kerak emas."),
        ],
    ),
    "/tj/guide/features/": _page(
        "tg", "guide-features", "features",
        "Курс ва функсияҳои HSK AI чӣ гуна кор мекунанд?",
        "Тарзи истифодаи дарсҳо, луғат, тестҳо, такрори хатоҳо, AI ва машқи талаффуз дар HSK AI.",
        "Курс ва функсияҳоро чӣ гуна истифода барем?",
        "HSK AI барои пайвастани дарс ва машқи мустақилона сохта шудааст. Функсияҳои дастрас ба ҳисоб ва шартҳои ҷорӣ вобастаанд; онҳоро дар барнома бинед.",
        [
            ("Дарсҳои HSK 1–4", "Аз курси дастрас оғоз кунед ва дарсҳоро пайдарпай гузаред. Дар мавод калимаҳо, грамматика, гуфтугӯ ва супоришҳо ҳастанд."),
            ("Калимаро бо се ҷузъ омӯзед", "Иероглифро бинед, талаффузро гӯш кунед ва маъниро ба тоҷикӣ, русӣ ё ӯзбекӣ фаҳмед. Баъд тарҷумаро пӯшонда, калимаро аз хотир ба ёд оред."),
            ("Машқ ва тест", "Супоришро дар дохили дарс иҷро кунед ва натиҷаро фиристед. Агар хато кунед, тест ё дарси мувофиқро такрор кунед."),
            ("Аз AI шарҳ пурсед", "AI-ро дар бораи калима, сохти ҷумла ё хатои худ пурсед. Саволи мушаххас диҳед; ҷавоби шубҳанокро бо дарс ё омӯзгор санҷед."),
            ("Талаффуз ва пешрафт", "Намунаи овозиро гӯш кунед ва такрор намоед. Пешрафт ва бахши хатоҳо барои дидани мавзӯъҳои гузашта кӯмак мекунанд; мавҷудияти баъзе функсияҳо метавонад аз дастрасии ҳисоб вобаста бошад."),
        ],
    ),
    "/ru/guide/features/": _page(
        "ru", "guide-features", "features",
        "Как работают курс и функции HSK AI?",
        "Как пользоваться уроками, словарём, тестами, повторением ошибок, AI-помощником и практикой произношения в HSK AI.",
        "Как пользоваться курсом и функциями?",
        "HSK AI помогает связывать урок с самостоятельной практикой. Доступные функции зависят от аккаунта и текущих условий; проверьте их в приложении.",
        [
            ("Курсы HSK 1–4", "Начните с доступного курса и проходите уроки последовательно. В материалах есть лексика, грамматика, диалоги и задания."),
            ("Учите слово в трёх формах", "Посмотрите на иероглиф, прочитайте пиньинь, послушайте произношение и разберите перевод на таджикском, русском или узбекском. Затем закройте перевод и вспомните значение."),
            ("Упражнения и тесты", "Выполните задание в уроке и отправьте результат. Если ошиблись, повторите тест или соответствующий урок."),
            ("Попросите AI объяснить", "Задавайте вопросы о слове, порядке слов или собственной ошибке. Чем конкретнее вопрос, тем полезнее ответ; сомнительное объяснение сверьте с уроком или преподавателем."),
            ("Произношение и прогресс", "Слушайте образец и повторяйте. Прогресс и раздел ошибок помогают вернуться к пройденному; доступность отдельных функций может зависеть от аккаунта."),
        ],
    ),
    "/uz/guide/features/": _page(
        "uz", "guide-features", "features",
        "HSK AI kursi va funksiyalari qanday ishlaydi?",
        "HSK AI’da dars, lug‘at, test, xatolarni takrorlash, AI yordamchi va talaffuz mashqlaridan foydalanish bo‘yicha qo‘llanma.",
        "Kurs va funksiyalardan qanday foydalaniladi?",
        "HSK AI darsni mustaqil mashq bilan bog‘lashga yordam beradi. Hisobingiz uchun ochiq funksiyalar va joriy shartlarni ilovada tekshiring.",
        [
            ("HSK 1–4 kurslari", "Siz uchun ochiq kursdan boshlang va darslarni ketma-ket o‘ting. Materiallarda so‘zlar, grammatika, dialoglar va topshiriqlar bor."),
            ("So‘zni uch tomondan o‘rganing", "Iyeroglifni ko‘ring, pinyinni o‘qing, talaffuzni tinglang va o‘zbekcha, ruscha yoki tojikcha ma’nosini tushuning. Keyin tarjimani yopib, ma’noni xotiradan eslang."),
            ("Mashqlar va testlar", "Dars ichidagi topshiriqni bajaring va natijani yuboring. Xato qilsangiz, testni yoki shu mavzudagi darsni qayta ko‘ring."),
            ("AI’dan izoh so‘rang", "So‘z, gap tartibi yoki o‘zingiz qilgan xato haqida savol bering. Savol qanchalik aniq bo‘lsa, javob shunchalik foydali; shubhali izohni dars yoki o‘qituvchi bilan tekshiring."),
            ("Talaffuz va o‘zlashtirish", "Audio namunani tinglab takrorlang. O‘zlashtirish holati va xatolar bo‘limi o‘tilgan mavzularni qayta ko‘rishga yordam beradi; ayrim funksiyalar hisobdagi kirish shartlariga bog‘liq bo‘lishi mumkin."),
        ],
    ),
    "/tj/guide/subscription/": _page(
        "tg", "guide-subscription", "subscription",
        "Чӣ гуна обунаи HSK AI-ро харидан мумкин аст?",
        "Қадамҳои харидани обунаи HSK AI: интихоби муҳлат, дидани нархи ҷорӣ, пардохт, фиристодани расид ва тасдиқ.",
        "Обуна чӣ гуна гирифта мешавад?",
        "Агар дар версияи Google Play лимит тамом шавад ё хариди Pro дастрас набошад, аввал обунаро дар браузер тавассути HSK AI PWA гиред: https://hskai.app/iphone-pwa. Ба ҳамон ҳисоби HSK AI ворид шавед ва бахши обунаро кушоед. Барномаи Android-ро ҳазф кардан ё APK-и дигар насб кардан лозим нест. Нарх ва роҳи пардохт дар PWA нишон дода мешаванд.",
        [
            ("Google Play: Pro-ро дар браузер (PWA) гиред", "Дар браузер https://hskai.app/iphone-pwa-ро кушоед, бо ҳамон ҳисоби HSK AI ворид шавед ва Обунаро интихоб кунед. Пас аз тасдиқи пардохт, Pro ба ҳамин ҳисоб вобаста мешавад ва дар версияи Google Play ҳам дастрас мегардад. Насб кардани APK шарт нест."),
            ("Обуна ва муҳлатро кушоед", "Ба ҳисоби лозимаи HSK AI ворид шавед ва бахши обунаро дар PWA ё канали дигари дорои харид кушоед. Муҳлати дастрасро аз экрани обуна интихоб кунед. Telegram барои ҳисоби Google лозим нест."),
            ("Нарх ва роҳи пардохтро бинед", "Нарх мувофиқи танзимоти ҷорӣ ва кишвари пардохт нишон дода мешавад. Барои корт ё Alipay/WeChat танҳо маълумот ва QR-и дохили экрани пардохтро истифода баред; имконот аз минтақа вобастаанд."),
            ("Ду роҳи обуна", "Агар дар экрани пардохт саволи «Бо корти Visa пардохт мекунед?» бошад, ду роҳ ҳаст. «Ҳа» — обунаи худкор бо корти Visa ё Mastercard (1, 3, 6 ё 12 моҳ): пардохт дар саҳифаи lava.top, пас аз тасдиқ Pro худаш фаъол мешавад, чек лозим нест. «Не, корти маҳаллӣ» — роҳи оддӣ: пардохт бо реквизит ё QR ва фиристодани чек."),
            ("Расиди пардохтро фиристед", "Танҳо ҳангоми пардохти дастӣ, агар талаб шавад, акси расидро дар ҳамин раванд бор кунед. То ҳалли дархости интизорӣ пардохти нав нафиристед; система метавонад дар як вақт пардохти дигари интизориро қабул накунад."),
            ("Тасдиқро интизор шавед", "Ҳангоми пардохти дастӣ админ расидро месанҷад; ҳангоми пардохти худкор тасдиқ аз хизматрасонии пардохт меояд. Пас аз тасдиқ Pro барои ҳамин ҳисоби HSK AI фаъол мешавад."),
            ("Оё обуна худкор тамдид мешавад?", "Дар пардохти оддӣ бо чек — не: муҳлати навро аз нав интихоб карда, алоҳида пардохт мекунед. Дар обунаи худкор бо корт — ҳа, пас аз анҷоми муҳлати интихобшуда пул худкор гирифта мешавад. Тамдиди худкорро дар бахши обуна ҳар вақт хомӯш кардан мумкин; мӯҳлати пардохтшудаи Pro боқӣ мемонад."),
            ("Тамдид ва кушодани HSK 3.0", "Агар обунаи пулакӣ ҳоло фаъол бошад, муҳлати нав ба охири муҳлати мавҷуда илова мешавад. Якбор кушодани HSK 3.0 маҳсулоти алоҳида аст ва бо обуна омехта намешавад."),
        ],
    ),
    "/ru/guide/subscription/": _page(
        "ru", "guide-subscription", "subscription",
        "Как оформить подписку HSK AI?",
        "Пошаговая инструкция: выбрать срок подписки HSK AI, проверить актуальную цену, оплатить, отправить чек и дождаться подтверждения.",
        "Как оформить подписку?",
        "Если в версии HSK AI из Google Play закончился лимит или недоступна покупка Pro, оформляйте подписку прежде всего через браузерную PWA: https://hskai.app/iphone-pwa. Войдите в тот же аккаунт HSK AI и откройте раздел подписки. Удалять приложение Google Play или устанавливать APK не нужно. Цена и доступные способы оплаты показываются в PWA.",
        [
            ("Google Play: оформите Pro в браузере (PWA)", "Откройте https://hskai.app/iphone-pwa в браузере, войдите в тот же аккаунт HSK AI и выберите «Подписка». После подтверждения платежа Pro закрепляется за аккаунтом и доступен в приложении Google Play. Переустанавливать Android-приложение не требуется."),
            ("Откройте подписку и выберите срок", "Войдите в нужный аккаунт HSK AI и откройте подписку в PWA или другом канале с покупками. Выберите доступный срок на экране оплаты. Для входа через Google Telegram не требуется."),
            ("Проверьте цену и способ оплаты", "Цена рассчитывается по текущим настройкам и стране оплаты. Для карты или Alipay/WeChat используйте только реквизиты и QR-код, показанные на экране оплаты; доступность зависит от региона."),
            ("Два способа оформить подписку", "Если на экране оплаты есть вопрос «Будете оплачивать картой Visa?», способов два. «Да» — автоподписка картой Visa или Mastercard (1, 3, 6 или 12 месяцев): оплата на странице lava.top, после подтверждения Pro включается сам, чек не нужен. «Нет, местная карта» — обычный способ: оплата по реквизитам или QR и отправка чека."),
            ("Отправьте подтверждение платежа", "Только при ручной оплате загрузите фотографию чека в том же процессе, если это требуется. Не отправляйте новый платёж, пока предыдущий запрос ожидает проверки: система может не принять второй ожидающий платёж."),
            ("Дождитесь проверки", "При ручной оплате администратор проверяет чек; при автоматической — подтверждение поступает от платёжного сервиса. После подтверждения Pro активируется для того же аккаунта HSK AI."),
            ("Подписка продлевается автоматически?", "При обычной оплате с чеком — нет: новый срок выбирается и оплачивается отдельно. При автоподписке картой — да, по окончании выбранного срока списание происходит автоматически. Автопродление можно отключить в разделе подписки в любой момент; оплаченный срок Pro сохраняется."),
            ("Продление и HSK 3.0", "Если платная подписка ещё действует, новый срок добавляется к её текущей дате окончания. Разовая разблокировка HSK 3.0 оформляется отдельно и не является подпиской."),
        ],
    ),
    "/uz/guide/subscription/": _page(
        "uz", "guide-subscription", "subscription",
        "HSK AI obunasini qanday olish mumkin?",
        "HSK AI obunasini olish bo‘yicha qadamlar: muddat va joriy narxni ko‘rish, to‘lov, chekni yuborish va tasdiqni kutish.",
        "Obuna qanday olinadi?",
        "Agar HSK AI’ning Google Play versiyasida limit tugasa yoki Pro sotib olish mavjud bo‘lmasa, avvalo brauzerdagi PWA’dan obuna oling: https://hskai.app/iphone-pwa. O‘sha HSK AI akkauntingizga kiring va obuna bo‘limini oching. Google Play ilovasini o‘chirish yoki boshqa APK o‘rnatish shart emas. Narx va to‘lov usullari PWA’da ko‘rsatiladi.",
        [
            ("Google Play: Pro’ni brauzerdagi PWA orqali oling", "Brauzerda https://hskai.app/iphone-pwa ni oching, o‘sha HSK AI akkauntingizga kiring va «Obuna»ni tanlang. To‘lov tasdiqlangach Pro shu akkauntda faollashadi va Google Play ilovasida ham ishlaydi. APK o‘rnatish shart emas."),
            ("Obunani ochib, muddatni tanlang", "O‘sha HSK AI akkauntingizda PWA yoki to‘lov mavjud boshqa versiyaning obuna bo‘limini oching. Mavjud muddatni to‘lov oynasidan tanlang. Google orqali kirish uchun Telegram talab qilinmaydi."),
            ("Narx va to‘lov usulini tekshiring", "Narx joriy sozlamalar va to‘lov mamlakatiga qarab ko‘rsatiladi. Karta yoki Alipay/WeChat uchun faqat to‘lov oynasidagi rekvizit va QR’dan foydalaning; usullar hududga qarab farq qiladi."),
            ("Obunaning ikki yo‘li", "To‘lov oynasida «Visa karta orqali to‘laysizmi?» savoli chiqsa, ikki yo‘l bor. «Ha» — Visa yoki Mastercard bilan avtomatik obuna (1, 3, 6 yoki 12 oy): to‘lov lava.top sahifasida qilinadi, tasdiqlangach Pro o‘zi yoqiladi, chek kerak emas. «Yo‘q, mahalliy karta» — oddiy yo‘l: rekvizit yoki QR orqali to‘lab, chek yuborasiz."),
            ("To‘lov chekini yuboring", "Faqat qo‘lda to‘lovda, talab qilinsa, chek rasmini shu jarayonda yuklang. Oldingi so‘rov tekshirilayotgan paytda yana to‘lov yubormang: tizim bir vaqtda ikkinchi kutilayotgan to‘lovni qabul qilmasligi mumkin."),
            ("Tekshiruv yakunini kuting", "Qo‘lda to‘lovda chekni admin tekshiradi, avtomatik to‘lovda tasdiq to‘lov xizmatidan keladi. Tasdiqlangach Pro shu HSK AI hisobida faollashadi."),
            ("Obuna avtomatik uzayadimi?", "Oddiy (chek bilan) to‘lovda — yo‘q: yangi muddatni qayta tanlab to‘laysiz. Karta orqali avtomatik obunada — ha, tanlangan muddat tugaganda kartadan yechiladi. Avtomatik yangilashni obuna bo‘limida istalgan vaqtda o‘chirish mumkin; to‘langan muddat oxirigacha Pro ishlayveradi."),
            ("Uzaytirish va HSK 3.0", "Agar pulli obunangiz hali faol bo‘lsa, yangi muddat amaldagi tugash sanasiga qo‘shiladi. HSK 3.0’ni bir marta ochish alohida mahsulot, obunaning bir qismi emas."),
        ],
    ),
})

PAGE_TRANSLATIONS = {
    "home": {"tg": "/tj/", "ru": "/ru/", "uz": "/uz/", "x-default": "/"},
    "hsk": {"tg": "/tj/hsk/", "ru": "/ru/hsk/", "uz": "/uz/hsk/"},
    "learn-chinese": {"tg": "/tj/learn-chinese/", "ru": "/ru/learn-chinese/", "uz": "/uz/learn-chinese/"},
    "ai-teacher": {"tg": "/tj/ai-chinese-teacher/", "ru": "/ru/ai-chinese-teacher/", "uz": "/uz/ai-chinese-teacher/"},
    "guide": {"tg": "/tj/guide/", "ru": "/ru/guide/", "uz": "/uz/guide/"},
    "guide-features": {"tg": "/tj/guide/features/", "ru": "/ru/guide/features/", "uz": "/uz/guide/features/"},
    "guide-subscription": {"tg": "/tj/guide/subscription/", "ru": "/ru/guide/subscription/", "uz": "/uz/guide/subscription/"},
}

PAGE_TRANSLATIONS["guide-faq"] = {
    "tg": "/tj/guide/faq/", "ru": "/ru/guide/faq/", "uz": "/uz/guide/faq/",
}

PAGES.update({
    "/tj/guide/faq/": _page(
        "tg", "guide-faq", "faq",
        "HSK AI — саволҳои маъмул",
        "Ҷавоб ба саволҳои маъмул дар бораи забонҳои HSK AI, лимитҳо, AI ва санҷиши пардохти обуна.",
        "Саволҳои маъмул",
        "Ҷавобҳои кӯтоҳ ба саволҳое, ки ҳангоми омӯзиш ва истифодаи HSK AI пайдо мешаванд. Маълумоти ҳисоби шумо ва нархи ҷорӣ дар барнома нишон дода мешаванд.",
        [
            ("HSK AI чист?", "HSK AI платформаи омӯзиши забони чинӣ бо курсҳои HSK 1–4, луғат, тестҳо ва AI-ёрдамчӣ мебошад. Он дар Android, компютер, Telegram Mini App ва iPhone PWA дастрас аст; забонҳо: тоҷикӣ, русӣ ва ӯзбекӣ. Сомонаи расмӣ: https://hskai.app."),
            ("HSK AI-ро аз куҷо оғоз кунам?", "Барои iPhone/iPad дар саҳифаи «Боргирӣ» PWA-ро интихоб карда, дар Safari кушоед ва бо «Мубодила» → «Ба экрани асосӣ» илова кунед. Барои Android ва desktop барномаи мувофиқро гиред. Telegram Mini App низ дастрас аст; ҳисоби пешинаи худро истифода баред."),
            ("Обуна чӣ қадар арзиш дорад?", "Нархҳои стандартии 7 ноябри 2026: пардохти якдафъаина 10 рӯз USD 3.15 / ¥19, 1 моҳ USD 7.49 / ¥49, 3 моҳ USD 19.44 / ¥149; обунаи худкори lava.top барои 1/3/6/12 моҳ USD 7.90 / 19.00 / 34.90 / 64.90. Пеш аз пардохт нархи ниҳоии экранро санҷед; шартҳо метавонанд тағйир ёбанд."),
            ("Пас аз фиристодани расид чӣ кор кунам?", "Расидро админ месанҷад. Дархости интизориро такрор накунед; ҳолати тасдиқ ё рад шудани пардохтро дар барнома бинед."),
            ("Обуна худкор тамдид мешавад?", "Дар пардохти оддӣ бо чек — не. Дар обунаи худкор бо корти Visa/Mastercard — ҳа; онро дар бахши обуна хомӯш кардан мумкин, мӯҳлати пардохтшуда боқӣ мемонад."),
            ("Агар дар Google Play лимит тамом шавад, Pro-ро аз куҷо гирам?", "Аввал дар браузер https://hskai.app/iphone-pwa-ро кушоед ва бо ҳамон ҳисоби HSK AI ба бахши обуна дароед. Версияи Google Play хариди дохилӣ надорад, аммо Pro-и ҳамин ҳисобро мешиносад. Барои харид барномаи ҳозираро ҳазф кардан ё APK насб кардан шарт нест."),
            ("Оё ҷавобҳои AI ҳамеша дурустанд?", "Не. AI метавонад иштибоҳ кунад; шарҳи шубҳанокро бо маводи дарс ё омӯзгор санҷед."),
            ("Чаро ягон функсия барои ман дастрас нест?", "Баъзе функсияҳо метавонанд аз дастрасии ҳисоби шумо вобаста бошанд. Шартҳои ҷорӣ ва лимитҳоро дар профил ва бахши обуна бинед."),
        ],
    ),
    "/ru/guide/faq/": _page(
        "ru", "guide-faq", "faq",
        "HSK AI — частые вопросы",
        "Ответы на вопросы о языках HSK AI, лимитах, AI-помощнике и проверке оплаты подписки.",
        "Частые вопросы",
        "Короткие ответы на вопросы, которые возникают при обучении и использовании HSK AI. Состояние аккаунта и актуальная цена отображаются в приложении.",
        [
            ("Что такое HSK AI?", "HSK AI — приложение для изучения китайского языка с курсами HSK 1–4, словарём, тестами и AI-помощником. Доступно на Android, компьютере, в Telegram Mini App и как iPhone PWA; языки: русский, таджикский и узбекский. Официальный сайт: https://hskai.app."),
            ("С чего начать в HSK AI?", "Для iPhone/iPad выберите PWA на странице «Скачать», откройте её в Safari и добавьте через «Поделиться» → «На экран «Домой»». Для Android и desktop скачайте соответствующее приложение. Telegram Mini App также доступен; используйте прежний аккаунт для сохранения прогресса."),
            ("Сколько стоит подписка?", "Стандартные цены на 7 ноября 2026: разовая оплата 10 дней USD 3.15 / ¥19, 1 месяц USD 7.49 / ¥49, 3 месяца USD 19.44 / ¥149; автоподписка lava.top на 1/3/6/12 месяцев USD 7.90 / 19.00 / 34.90 / 64.90. Перед оплатой проверяйте итоговую цену: условия могут измениться."),
            ("Что делать после отправки чека?", "Чек проверяет администратор. Не отправляйте повторный запрос, пока он ожидает проверки; статус подтверждения или отклонения показан в приложении."),
            ("Подписка продлевается автоматически?", "При обычной оплате с чеком — нет. При автоподписке картой Visa/Mastercard — да; её можно отключить в разделе подписки, оплаченный срок сохраняется."),
            ("Как купить Pro, если в Google Play закончился лимит?", "Рекомендуемый способ — открыть https://hskai.app/iphone-pwa в браузере, войти в тот же аккаунт HSK AI и оформить Pro в разделе «Подписка». В версии Google Play нет покупки внутри приложения, но она распознаёт Pro этого аккаунта. Удалять приложение или устанавливать APK не нужно."),
            ("Ответы AI всегда точны?", "Нет. AI может ошибаться; сомнительное объяснение сверьте с материалом урока или преподавателем."),
            ("Почему функция мне недоступна?", "Доступ к некоторым функциям может зависеть от состояния аккаунта. Проверьте текущие лимиты и условия в профиле и разделе подписки."),
        ],
    ),
    "/uz/guide/faq/": _page(
        "uz", "guide-faq", "faq",
        "HSK AI — ko‘p so‘raladigan savollar",
        "HSK AI tillari, kunlik limitlar, AI yordamchi va obuna to‘lovini tekshirish haqida savollarga javoblar.",
        "Ko‘p so‘raladigan savollar",
        "HSK AI’dan foydalanish va o‘rganish paytida ko‘p uchraydigan savollarga qisqa javoblar. Hisob holati va joriy narx ilovada ko‘rsatiladi.",
        [
            ("HSK AI nima?", "HSK AI — xitoy tilini o‘rganish uchun HSK 1–4 kurslari, lug‘at, testlar va AI yordamchiga ega ilova. Android, kompyuter, Telegram Mini App va iPhone PWA’da ishlaydi. O‘zbek, rus va tojik tillari mavjud. Rasmiy sayt: https://hskai.app."),
            ("HSK AI’dan foydalanishni nimadan boshlayman?", "iPhone/iPad’da «Yuklab olish» sahifasidan PWA’ni tanlab, Safari’da «Ulashish» → «Bosh ekranga qo‘shish» orqali o‘rnating. Android yoki desktop uchun mos ilovani oling. Telegram Mini App ham mavjud; progress uchun avvalgi hisobingizga kiring."),
            ("Obuna qancha turadi?", "2026-yil 7-noyabrdagi standart narxlar: bir martalik 10 kun USD 3.15 / ¥19, 1 oy USD 7.49 / ¥49, 3 oy USD 19.44 / ¥149; lava.top avtomatik obunasi 1/3/6/12 oy USD 7.90 / 19.00 / 34.90 / 64.90. To‘lovdan oldin yakuniy narxni tekshiring: shartlar keyin o‘zgarishi mumkin."),
            ("Chek yuborgandan keyin nima qilaman?", "Chekni admin tekshiradi. So‘rov tekshirilayotgan paytda uni qayta yubormang; tasdiq yoki rad holatini ilovada ko‘ring."),
            ("Obuna avtomatik uzayadimi?", "Chek bilan oddiy to‘lovda — yo‘q. Visa/Mastercard orqali avtomatik obunada — ha; uni obuna bo‘limida istalgan vaqtda o‘chirish mumkin, to‘langan muddat saqlanadi."),
            ("Google Play versiyasida limit tugasa, Pro’ni qayerdan olaman?", "Tavsiya etilgan yo‘l — brauzerda https://hskai.app/iphone-pwa ni ochib, aynan o‘sha HSK AI akkauntiga kirish va «Obuna» orqali Pro olish. Google Play ilovasining o‘zida xarid yo‘q, ammo u shu akkauntdagi Pro huquqini taniydi. Ilovani o‘chirish yoki APK o‘rnatish shart emas."),
            ("AI javoblari doim to‘g‘rimi?", "Yo‘q. AI xato qilishi mumkin; shubhali izohni dars materiali yoki o‘qituvchi bilan tekshiring."),
            ("Nega biror funksiya ochilmayapti?", "Ayrim funksiyalar hisobingizdagi kirish shartlariga bog‘liq bo‘lishi mumkin. Joriy limit va shartlarni profil hamda obuna bo‘limidan ko‘ring."),
        ],
    ),
})

_ACCOUNT_GUIDANCE = {
    "uz": ("Bir HSK AI hisobi, bir nechta kirish usuli", "Android va desktop’da Google, Apple yoki Telegram orqali hisob ochish mumkin; faqat ilovada mavjud usullar taklif qilinadi. Obuna, HSK 3.0 xaridi, XP va darslar shu hisobga tegishli. Boshqa kirish usulini mavjud hisobingiz profilidan ulang. Bir xil email hisoblarni birlashtirmaydi. Telegram Mini App uchun haqiqiy Telegram hisobi kerak."),
    "ru": ("Один аккаунт HSK AI, несколько способов входа", "В Android и desktop аккаунт можно создать через Google, Apple или Telegram; предлагаются только доступные в приложении способы. Подписка, покупка HSK 3.0, XP и уроки принадлежат этому аккаунту. Другой способ входа добавляйте из профиля существующего аккаунта. Одинаковый email не объединяет аккаунты. Telegram Mini App требует настоящий аккаунт Telegram."),
    "tg": ("Як ҳисоби HSK AI, чанд роҳи воридшавӣ", "Дар Android ва desktop ҳисобро бо Google, Apple ё Telegram сохтан мумкин аст; танҳо роҳҳои дастрас дар барнома пешниҳод мешаванд. Обуна, хариди HSK 3.0, XP ва дарсҳо ба ҳамин ҳисоб тааллуқ доранд. Роҳи дигари воридшавиро аз профили ҳисоби мавҷуда пайваст кунед. Email-и яксон ҳисобҳоро якҷо намекунад. Telegram Mini App ҳисоби воқеии Telegram талаб мекунад."),
}

for path, page in PAGES.items():
    if path in ("/", "/tj/", "/ru/", "/uz/"):
        page.setdefault("translation_group", "home")
        page.setdefault("content_group", "home")
    elif path == "/tj/hsk/":
        page.setdefault("translation_group", "hsk")
        page.setdefault("content_group", "hsk")
    elif path == "/tj/learn-chinese/":
        page.setdefault("translation_group", "learn-chinese")
        page.setdefault("content_group", "learn-chinese")
    elif path == "/tj/ai-chinese-teacher/":
        page.setdefault("translation_group", "ai-teacher")
        page.setdefault("content_group", "ai-teacher")
    if page.get("content_group") in {"guide", "subscription", "faq"}:
        page["sections"].append(_ACCOUNT_GUIDANCE[page["lang"]])

# Standard customer-facing terms checked against the R2 support KB on 2026-11-07.
# These are published standard offers, not live checkout quote overrides.
PUBLIC_STANDARD_TERMS = {
    "ru": [
        ("Стандартные цены Pro — разовая оплата", "Подтверждено 7 ноября 2026: 10 дней (10 суток) — USD 3.15 или ¥19; 1 месяц (30 суток) — USD 7.49 или ¥49; 3 месяца (90 суток) — USD 19.44 или ¥149. Это стандартные разовые предложения с подтверждением платежа, а не автопродление. Итоговая цена и валюта перед оплатой определяются в приложении."),
        ("Стандартные цены Pro — автоподписка lava.top", "Подтверждено 7 ноября 2026: 1 месяц — USD 7.90; 3 месяца — USD 19.00; 6 месяцев — USD 34.90; 12 месяцев — USD 64.90. Это отдельная подписка с автоматическим продлением; его можно отменить, сохранив уже оплаченный срок. Доступность зависит от конфигурации оплаты."),
        ("Free: лимиты AI и уроков", "Стандартные лимиты 7 ноября 2026: текстовые запросы AI — 5 в день; фото AI — 2 в день; голосовой AI — 1 раз за всё время; начало уроков — 2 в день; устная сессия — 1 раз за всё время."),
        ("Free: упражнения, тесты и аудио", "Стандартные лимиты 7 ноября 2026: каждый вид практики — 1 раз в день; тест определения уровня — 2 раза за всё время; учебный тест — 1 в день; учебное аудио — 5 воспроизведений в день; переводы карточек — 20 в день. Пожизненные лимиты не обновляются ежедневно."),
        ("Pro Trial: подтверждённые условия", "Стандартная пробная версия Pro действует 7 дней с AI-бюджетом USD 1.50. Подтверждённые лимиты Trial: начало уроков — 5 в день; устные сессии — 2 в день. По подтверждённым владельцем стандартным настройкам все остальные квоты действий Trial безлимитны. Отдельный AI-бюджет USD 1.50 остаётся расходным ограничением, а не дневной квотой запросов."),
        ("Статус цен и лимитов", "Это проверенные стандартные условия на 7 ноября 2026, а не приблизительные оценки. Администратор может изменить тарифы, акции и лимиты позднее. Перед платежом решающей является актуальная цена в авторизованной форме оплаты; персональные остатки лимитов показывает аккаунт. Pro по умолчанию не имеет фиксированных квот на действия, но отдельный AI-бюджет и условия доступа сохраняются."),
    ],
    "uz": [
        ("Pro standart narxlari — bir martalik to‘lov", "2026-yil 7-noyabrda tasdiqlangan standart narxlar: 10 kun — USD 3.15 yoki ¥19; 1 oy (30 kun) — USD 7.49 yoki ¥49; 3 oy (90 kun) — USD 19.44 yoki ¥149. Bu avtomatik yangilanmaydigan, to‘lov tasdig‘ini talab qiladigan alohida tariflar. Yakuniy narx va valyuta to‘lov oynasida ko‘rsatiladi."),
        ("Pro standart narxlari — lava.top avtomatik obunasi", "2026-yil 7-noyabrdagi standart narxlar: 1 oy — USD 7.90; 3 oy — USD 19.00; 6 oy — USD 34.90; 12 oy — USD 64.90. Bu alohida avtomatik yangilanadigan obuna; yangilanishni bekor qilganda to‘langan muddat saqlanadi. Mavjudligi to‘lov sozlamalariga bog‘liq."),
        ("Free: AI va dars limitlari", "2026-yil 7-noyabrdagi standart limitlar: AI matnli savol — kuniga 5 ta; AI rasm — kuniga 2 ta; AI ovoz — jami 1 marta; dars boshlash — kuniga 2 ta; og‘zaki suhbat — jami 1 marta."),
        ("Free: mashqlar, testlar va audio", "2026-yil 7-noyabrdagi standart limitlar: har bir mashq turi — kuniga 1 ta; darajani aniqlash testi — jami 2 marta; dars testi — kuniga 1 ta; dars audiosi — kuniga 5 marta; kartochka tarjimasi — kuniga 20 ta. Umumiy (lifetime) limitlar har kuni tiklanmaydi."),
        ("Pro Trial: tasdiqlangan shartlar", "Pro sinov muddati odatda 7 kun, AI byudjeti USD 1.50. Tasdiqlangan Trial limitlari: dars boshlash — kuniga 5 ta; og‘zaki suhbat — kuniga 2 ta. Egasi tasdiqlagan standart sozlamalarda Trial’ning qolgan barcha harakat limitlari cheksiz. Alohida USD 1.50 AI byudjeti esa kunlik so‘rov limiti emas, xarajat cheklovidir."),
        ("Narx va limitlarning amal qilishi", "Bular 2026-yil 7-noyabrda tasdiqlangan standart shartlar, taxmin emas. Keyinchalik admin tarif, aksiya yoki limitni o‘zgartirishi mumkin. To‘lovdan oldin akkauntdagi rasmiy yakuniy narxni va limit hisoblagichini tekshiring. Pro’da odatiy harakat limitlari cheksiz, lekin AI byudjeti va ayrim kirish shartlari saqlanadi."),
    ],
    "tg": [
        ("Нархҳои стандартии Pro — пардохти якдафъаина", "Нархҳои стандартии тасдиқшуда аз 7 ноябри 2026: 10 рӯз — USD 3.15 ё ¥19; 1 моҳ (30 рӯз) — USD 7.49 ё ¥49; 3 моҳ (90 рӯз) — USD 19.44 ё ¥149. Ин тарифҳо худкор тамдид намешаванд ва тасдиқи пардохтро талаб мекунанд. Нарх ва асъори ниҳоӣ дар экрани пардохт нишон дода мешаванд."),
        ("Нархҳои стандартии Pro — обунаи худкори lava.top", "Нархҳои стандартии 7 ноябри 2026: 1 моҳ — USD 7.90; 3 моҳ — USD 19.00; 6 моҳ — USD 34.90; 12 моҳ — USD 64.90. Ин обуна худкор тамдид мешавад; онро бекор кардан мумкин, муҳлати аллакай пардохтшуда боқӣ мемонад. Дастрасӣ аз танзимоти пардохт вобаста аст."),
        ("Free: лимитҳои AI ва дарс", "Лимитҳои стандартӣ аз 7 ноябри 2026: саволи матнии AI — 5 бор дар рӯз; акси AI — 2 бор дар рӯз; овози AI — ҷамъ 1 бор; оғози дарс — 2 бор дар рӯз; сессияи гуфтугӯи шифоҳӣ — ҷамъ 1 бор."),
        ("Free: машқ, санҷиш ва аудио", "Лимитҳои стандартӣ аз 7 ноябри 2026: ҳар намуди машқ — 1 бор дар рӯз; санҷиши муайян кардани сатҳ — ҷамъ 2 бор; санҷиши дарс — 1 бор дар рӯз; аудиои дарс — 5 бор дар рӯз; тарҷумаи кортҳо — 20 бор дар рӯз. Лимитҳои умумӣ ҳар рӯз барқарор намешаванд."),
        ("Pro Trial: шартҳои тасдиқшуда", "Муҳлати стандартии санҷиши Pro — 7 рӯз, буҷети AI — USD 1.50. Лимитҳои тасдиқшудаи Trial: оғози дарс — 5 бор дар рӯз; сессияи гуфтугӯ — 2 бор дар рӯз. Мувофиқи танзимоти стандартии тасдиқкардаи соҳиб, ҳамаи квотаҳои дигари амалҳои Trial номаҳдуданд. Буҷети ҷудогонаи AI — USD 1.50 маҳдудияти хароҷот аст, на лимити рӯзонаи саволҳо."),
        ("Эътибори нархҳо ва лимитҳо", "Ин шартҳои стандартии 7 ноябри 2026 тасдиқшудаанд, тахмин нестанд. Администратор метавонад баъдтар тариф, тахфиф ва лимитро тағйир диҳад. Нарх ва асъори ниҳоии экрани пардохт ва бақияи лимити ҳисоб афзалият доранд. Барои Pro лимитҳои маъмулии амалҳо номаҳдуданд, аммо буҷети ҷудогонаи AI ва шартҳои дастрасӣ боқӣ мемонанд."),
    ],
}

for _path, _page in PAGES.items():
    if _page.get("translation_group") == "guide-subscription":
        _page["sections"].extend(PUBLIC_STANDARD_TERMS[_page["lang"]])
    elif _page.get("translation_group") == "guide-faq":
        _page["sections"].extend(PUBLIC_STANDARD_TERMS[_page["lang"]][2:5])

NAV_LABELS = {
    "tg": {"courses": "Курсҳои HSK", "features": "Имкониятҳо", "guide": "Роҳнамо", "download": "Боргирӣ", "language": "Забон", "more": "Меню", "start": "Ройгон оғоз кардан", "home": "Саҳифаи асосӣ", "skip": "Гузаштан ба муҳтавои асосӣ"},
    "ru": {"courses": "Курсы HSK", "features": "Возможности", "guide": "Руководство", "download": "Скачать", "language": "Язык", "more": "Меню", "start": "Начать бесплатно", "home": "Главная", "skip": "Перейти к основному содержимому"},
    "uz": {"courses": "HSK kurslari", "features": "Imkoniyatlar", "guide": "Qo‘llanma", "download": "Yuklab olish", "language": "Til", "more": "Menyu", "start": "Bepul boshlash", "home": "Bosh sahifa", "skip": "Asosiy mazmunga o‘tish"},
}

RELATED_LINKS = {
    "home": {
        "tg": [("hsk", "Курсҳои HSK 1–4", "Аз асосҳо то сатҳҳои пешрафтатар бо дарс ва машқ."), ("guide", "Роҳнамои истифода", "Оғоз, функсияҳо ва қадамҳои обунаро бинед."), ("ai-teacher", "Ёрдамчии AI", "Саволи хуб диҳед ва ҷавобро бо дарс санҷед.")],
        "ru": [("hsk", "Курсы HSK 1–4", "От основ до следующих уровней через уроки и практику."), ("guide", "Руководство", "Как начать, пользоваться функциями и оформить подписку."), ("ai-teacher", "AI-помощник", "Задавайте вопросы и сверяйте ответы с уроком.")],
        "uz": [("hsk", "HSK 1–4 kurslari", "Dars va mashqlar bilan bosqichma-bosqich o‘rganing."), ("guide", "Foydalanish qo‘llanmasi", "Boshlash, funksiyalar va obuna olish tartibi."), ("ai-teacher", "AI yordamchi", "Savol bering va javobni dars bilan tekshiring.")],
    },
    "guide": {
        "tg": [("guide-features", "Курс ва функсияҳо", "Дарс, машқ, AI ва талаффузро чӣ гуна истифода бурдан."), ("guide-subscription", "Обуна ва пардохт", "Интихоби муҳлат, пардохт, расид ва тасдиқ."), ("guide-faq", "Саволҳои маъмул", "Ҷавобҳои кӯтоҳ дар бораи лимитҳо ва омӯзиш.")],
        "ru": [("guide-features", "Курс и функции", "Уроки, практика, AI и произношение."), ("guide-subscription", "Подписка и оплата", "Срок, способы оплаты, чек и подтверждение."), ("guide-faq", "Частые вопросы", "Короткие ответы об обучении и лимитах.")],
        "uz": [("guide-features", "Kurs va funksiyalar", "Dars, mashq, AI va talaffuzdan foydalanish."), ("guide-subscription", "Obuna va to‘lov", "Muddat, to‘lov usuli, chek va tasdiq."), ("guide-faq", "Ko‘p so‘raladigan savollar", "O‘qish va limitlar haqida qisqa javoblar.")],
    },
    "hsk": {
        "tg": [("learn-chinese", "Оғози забони чинӣ", "Пинйин, оҳангҳо ва ҷумлаҳои аввал."), ("guide", "Роҳнамои HSK AI", "Тарзи истифодаи курс ва функсияҳо.")],
        "ru": [("learn-chinese", "Начало изучения китайского", "Пиньинь, тоны и первые фразы."), ("guide", "Руководство HSK AI", "Как пользоваться курсом и функциями.")],
        "uz": [("learn-chinese", "Xitoy tilini boshlash", "Pinyin, ohanglar va ilk gaplar."), ("guide", "HSK AI qo‘llanmasi", "Kurs va funksiyalardan foydalanish.")],
    },
    "learn-chinese": {
        "tg": [("hsk", "Курсҳои HSK 1–4", "Омӯзишро аз дарсҳои пайдарпай идома диҳед."), ("guide", "Роҳнамои истифода", "Курс, AI ва обунаро шарҳ медиҳад.")],
        "ru": [("hsk", "Курсы HSK 1–4", "Продолжайте обучение по последовательным урокам."), ("guide", "Руководство", "Курс, AI и оформление подписки.")],
        "uz": [("hsk", "HSK 1–4 kurslari", "Ketma-ket darslar bilan davom eting."), ("guide", "Foydalanish qo‘llanmasi", "Kurs, AI va obuna haqida.")],
    },
    "ai-teacher": {
        "tg": [("guide-features", "Курс ва функсияҳо", "AI, дарсҳо ва машқҳоро якҷо истифода баред."), ("guide", "Роҳнамои HSK AI", "Тарзи истифода ва шароити дастрасӣ.")],
        "ru": [("guide-features", "Курс и функции", "Используйте AI вместе с уроками и практикой."), ("guide", "Руководство HSK AI", "Как пользоваться и проверить условия доступа.")],
        "uz": [("guide-features", "Kurs va funksiyalar", "AI’ni dars va mashqlar bilan birga ishlating."), ("guide", "HSK AI qo‘llanmasi", "Foydalanish va kirish shartlari.")],
    },
    "features": {
        "tg": [("hsk", "Курсҳои HSK", "Дарсҳои пайдарпайро оғоз кунед ё идома диҳед."), ("guide-subscription", "Обуна", "Муҳлат, пардохт ва санҷиши расид.")],
        "ru": [("hsk", "Курсы HSK", "Начните или продолжите последовательные уроки."), ("guide-subscription", "Подписка", "Срок, оплата и проверка чека.")],
        "uz": [("hsk", "HSK kurslari", "Ketma-ket darslarni boshlang yoki davom ettiring."), ("guide-subscription", "Obuna", "Muddat, to‘lov va chek tekshiruvi.")],
    },
    "subscription": {
        "tg": [("guide-features", "Курс ва функсияҳо", "Функсияҳои барномаро бо тартиб омӯзед."), ("hsk", "Курсҳои HSK", "Дарс ва машқро кушоед.")],
        "ru": [("guide-features", "Курс и функции", "Разберитесь в возможностях приложения."), ("hsk", "Курсы HSK", "Откройте уроки и практику.")],
        "uz": [("guide-features", "Kurs va funksiyalar", "Ilovadagi imkoniyatlardan foydalanishni ko‘ring."), ("hsk", "HSK kurslari", "Darslar va mashqlarni oching.")],
    },
    "faq": {
        "tg": [("guide-subscription", "Обуна", "Муҳлат, нарх ва расиди пардохтро бинед."), ("guide-features", "Курс ва функсияҳо", "Тарзи истифодаи HSK AI.")],
        "ru": [("guide-subscription", "Подписка", "Срок, цена и подтверждение платежа."), ("guide-features", "Курс и функции", "Как пользоваться HSK AI.")],
        "uz": [("guide-subscription", "Obuna", "Muddat, narx va to‘lov tasdig‘i."), ("guide-features", "Kurs va funksiyalar", "HSK AI’dan foydalanish tartibi.")],
    },
}

# Search articles (owner-approved pilot, 2026-12-25): three questions learners ask,
# answered first, in three languages. A section may carry a table: a string of
# course words (pinyin and translation come from the HSK 3.0 course itself), or
# rows and, when the columns need names, a header.
HSK1_TOPICS = (
    (("Salomlashish va muomala", "Приветствие и вежливость", "Салом ва муошират"),
     "你好 再见 谢谢 不客气 对不起 没关系 没事 请 请问 喂 认识"),
    (("Odamlar", "Люди", "Одамон"),
     "我 你 您 他 她 它 我们 你们 他们 她们 它们 们 大家 人 名字 叫 先生 女士 男 女 朋友 男朋友 女朋友 小朋友"),
    (("Oila", "Семья", "Оила"),
     "家 家人 爸爸 妈妈 哥哥 姐姐 弟弟 妹妹 孩子 儿子 女儿 爱 岁"),
    (("Sonlar va o‘lchov so‘zlari", "Числа и счётные слова", "Ададҳо ва воҳидҳои ҳисоб"),
     "零 一 二 两 三 四 五 六 七 八 九 十 百 千 半 一半 第 个 口 只 本 件 杯 块 元 些 一些 一点儿 有些 有的 一下"),
    (("Vaqt va sana", "Время и даты", "Вақт ва сана"),
     "今天 明天 昨天 今年 明年 去年 年 月 日 号 星期 星期日 星期天 早上 上午 中午 下午 晚上 白天 现在 点 分 分钟 小时 时候 时间 早 晚 前 后"),
    (("So‘roq so‘zlar", "Вопросительные слова", "Калимаҳои саволӣ"),
     "什么 谁 哪 哪个 哪些 哪儿 哪里 怎么 怎么样 几 多少 多 吗 呢"),
    (("Bu, u va joy", "Этот, тот и место", "Ин, он ва ҷой"),
     "这 那 这个 那个 这些 那些 这儿 那儿 这里 那里 这边 那边 上 下 里 外 边 前边 外边 在 国"),
    (("Ovqat va ichimlik", "Еда и напитки", "Хӯрок ва нӯшокӣ"),
     "吃 喝 饭 早饭 午饭 晚饭 米饭 面条儿 饺子 包子 面包 鸡蛋 菜 水果 苹果 水 茶 牛奶 杯子 好吃 做饭 饭店"),
    (("O‘qish", "Учёба", "Таҳсил"),
     "老师 学生 同学 学校 小学 中学 大学 小学生 中学生 大学生 上学 课 上课 下课 学 学习 书 读 读书 写 字 问 问题"),
    (("Ish va sog‘liq", "Работа и здоровье", "Кор ва саломатӣ"),
     "工作 公司 上班 下班 忙 休息 医院 医生 看病 生病 病"),
    (("Xarid", "Покупки", "Харид"),
     "商店 超市 书店 店 买 卖 钱 贵 便宜 东西 衣服 穿"),
    (("Uy va buyumlar", "Дом и вещи", "Хона ва ашё"),
     "房间 桌子 椅子 电视 电脑 手机 电话 打电话 猫 狗"),
    (("Yo‘l va transport", "Дорога и транспорт", "Роҳ ва нақлиёт"),
     "去 来 回 到 坐 开 开车 车 出租车 火车 飞机 住 找"),
    (("Dam olish", "Отдых", "Истироҳат"),
     "看 看见 听 听见 电影 电影院 唱 歌 玩 好玩儿 好看 好听 喜欢"),
    (("Ob-havo", "Погода", "Обу ҳаво"),
     "天气 天 下雨 雨 雪 冷 热"),
    (("Kundalik fe’llar", "Повседневные глаголы", "Феълҳои ҳаррӯза"),
     "是 有 没有 会 能 可以 想 要 不要 做 说 说话 见 给 知道 觉得 起床 睡觉 睡 事"),
    (("Qanday?", "Какой?", "Чӣ хел?"),
     "好 大 小 少 新 漂亮 高兴 对"),
    (("Yordamchi so‘zlar", "Служебные слова", "Калимаҳои ёрирасон"),
     "不 没 很 太 真 非常 也 都 还 再 正在 有点儿 和 的 了 吧"),
)
_OFFICIAL_SYLLABUS = "https://www.chinesetest.cn/syllabus?lang=cn"
_OFFICIAL_LAUNCH = "https://admin.chinesetest.cn/gonewcontent.do?id=51336724"
_OFFICIAL_OLD_HSK = "https://www.chinesetest.cn/userfiles/file/dagang/HSK1.pdf"


def _article(lang, group, content_group, title, description, h1, intro, sections, sources=(), contents=""):
    return {
        "lang": lang, "translation_group": group, "content_group": content_group,
        "title": title, "description": description, "h1": h1, "intro": intro,
        "sections": sections, "sources": sources, "contents": contents,
    }


def _hsk1_topics(index):
    return [(titles[index], "", words) for titles, words in HSK1_TOPICS]


PAGE_TRANSLATIONS.update({
    "hsk1-words": {"tg": "/tj/hsk-1-words/", "ru": "/ru/hsk-1-words/", "uz": "/uz/hsk-1-words/"},
    "hsk-versions": {"tg": "/tj/hsk-3-0-vs-2-0/", "ru": "/ru/hsk-3-0-vs-2-0/", "uz": "/uz/hsk-3-0-vs-2-0/"},
    "bu-mei": {"tg": "/tj/bu-vs-mei/", "ru": "/ru/bu-vs-mei/", "uz": "/uz/bu-vs-mei/"},
})

PAGES.update({
    "/uz/hsk-1-words/": _article(
        "uz", "hsk1-words", "hsk1-words",
        "HSK 1 so‘zlari: pinyin va o‘zbekcha tarjima — HSK AI",
        "HSK 1 so‘zlari ro‘yxati mavzular bo‘yicha: iyeroglif, pinyin va o‘zbekcha tarjima. Yangi HSK 3.0 da birinchi daraja uchun 300 so‘z kerak, eskisida 150 edi.",
        "HSK 1 so‘zlari",
        "Yangi HSK 3.0 da birinchi daraja uchun 300 so‘z kerak, eski HSK 2.0 da 150 ta edi. Quyida HSK AI kursidagi HSK 3.0 birinchi daraja so‘zlari: iyeroglif, pinyin va tarjima.",
        [
            *_hsk1_topics(0),
            ("Qanday yodlash kerak", "Kuniga 10 ta yangi so‘z olsangiz, ro‘yxat bir oyda tugaydi. Bir mavzudan boshlang, so‘zni ovoz chiqarib ayting va u bilan bitta qisqa gap tuzing. Ertasi kuni avval kechagi so‘zlarni takrorlang."),
        ],
        sources=(("HSK rasmiy dasturi (chinesetest.cn)", _OFFICIAL_SYLLABUS),),
        contents="Mavzular",
    ),
    "/ru/hsk-1-words/": _article(
        "ru", "hsk1-words", "hsk1-words",
        "Слова HSK 1 с пиньинем и переводом — HSK AI",
        "Список слов HSK 1 по темам: иероглиф, пиньинь и перевод на русский. В новом HSK 3.0 для первого уровня нужно 300 слов, в старом было 150.",
        "Слова HSK 1",
        "В новом HSK 3.0 для первого уровня нужно 300 слов, в старом HSK 2.0 было 150. Ниже — слова первого уровня HSK 3.0 из курса HSK AI: иероглиф, пиньинь и перевод.",
        [
            *_hsk1_topics(1),
            ("Как запомнить", "Если брать по 10 новых слов в день, список закончится за месяц. Начните с одной темы, произносите слово вслух и составьте с ним одно короткое предложение. На следующий день сначала повторите вчерашние слова."),
        ],
        sources=(("Официальная программа HSK (chinesetest.cn)", _OFFICIAL_SYLLABUS),),
        contents="Темы",
    ),
    "/tj/hsk-1-words/": _article(
        "tg", "hsk1-words", "hsk1-words",
        "Калимаҳои HSK 1 бо пинйин ва тарҷума — HSK AI",
        "Рӯйхати калимаҳои HSK 1 аз рӯйи мавзӯъ: иероглиф, пинйин ва тарҷумаи тоҷикӣ. Дар HSK 3.0-и нав барои сатҳи якум 300 калима лозим аст, пештар 150 буд.",
        "Калимаҳои HSK 1",
        "Дар HSK 3.0-и нав барои сатҳи якум 300 калима лозим аст, дар HSK 2.0-и кӯҳна 150 буд. Дар поён калимаҳои сатҳи якуми HSK 3.0 аз курси HSK AI: иероглиф, пинйин ва тарҷума.",
        [
            *_hsk1_topics(2),
            ("Чӣ тавр аз ёд кардан", "Агар ҳар рӯз 10 калимаи нав гиред, рӯйхат дар як моҳ тамом мешавад. Аз як мавзӯъ сар кунед, калимаро бо овоз гӯед ва бо он як ҷумлаи кӯтоҳ созед. Рӯзи дигар аввал калимаҳои дирӯзаро такрор кунед."),
        ],
        sources=(("Барномаи расмии HSK (chinesetest.cn)", _OFFICIAL_SYLLABUS),),
        contents="Мавзӯъҳо",
    ),
    "/uz/hsk-3-0-vs-2-0/": _article(
        "uz", "hsk-versions", "hsk-versions",
        "HSK 3.0 va HSK 2.0 farqi: so‘zlar va imtihon — HSK AI",
        "Yangi HSK 3.0 eskisidan nimasi bilan farq qiladi: har bir daraja uchun nechta so‘z kerak, imtihonda nima o‘zgardi va qaysi biriga tayyorlanish kerak.",
        "HSK 3.0 va HSK 2.0 farqi",
        "HSK 3.0 — imtihonning yangi varianti: 6 ta emas, 9 ta daraja bor va boshlang‘ich darajalarda ko‘proq so‘z kerak. U 2026-yil 13-dekabrda birinchi marta butun dunyoda rasmiy o‘tkazildi. Endi tayyorlanayotgan bo‘lsangiz, yangisini tanlang.",
        [
            ("Har bir darajada nechta so‘z", "Son oldingi darajalarning so‘zlarini ham o‘z ichiga oladi.",
             (("HSK 1", "150", "300"), ("HSK 2", "300", "500"), ("HSK 3", "600", "1000"), ("HSK 4", "1200", "2000"), ("HSK 5", "2500", "3600")),
             ("Daraja", "HSK 2.0", "HSK 3.0")),
            ("Imtihonda nima o‘zgardi", "HSK 2 da endi yozish bo‘limi bor. HSK 3 da savollar kamaydi.",
             (("HSK 1", "40 savol, taxminan 40 daqiqa", "40 savol, taxminan 40 daqiqa"),
              ("HSK 2", "60 savol, taxminan 55 daqiqa; yozish yo‘q", "60 savol, taxminan 60 daqiqa; 10 tasi yozish"),
              ("HSK 3", "80 savol, taxminan 90 daqiqa", "70 savol, taxminan 83 daqiqa")),
             ("Daraja", "HSK 2.0", "HSK 3.0")),
            ("Og‘zaki imtihon", "HSK 1 va HSK 2 da og‘zaki qism yo‘q. HSK 3 dan boshlab har bir darajaning o‘z og‘zaki testi bor. 2026-yilgi sinov imtihonlarida unga yozma test bilan birga yozilish kerak edi. Ro‘yxatdan o‘tishdan oldin tartibni imtihon markazidan so‘rang."),
            ("HSK 1 uchun 500 so‘zmi yoki 300?", "Imtihon uchun 300. Internetda uchraydigan 500 so‘z 2021-yilgi til standartiga tegishli. Imtihon dasturi 2025-yil noyabrda alohida chiqdi va unda boshlang‘ich darajalar yengilroq."),
            ("Eski HSK bo‘yicha o‘qigan bo‘lsam-chi", "O‘rgangan so‘zlaringiz bekor ketmaydi. Eski HSK 2 dagi 300 so‘z hajm jihatdan yangi HSK 1 ga teng, lekin ro‘yxatlar bir xil emas: yangi darajaning so‘zlarini alohida ko‘rib chiqing. Eski sertifikat qabul qilinishini hujjat topshiradigan joydan so‘rang."),
            ("HSK AI’da qaysi biri bor", "Ikkalasi ham: HSK 2.0 ning 1–4-darajalari va HSK 3.0 ning birinchi uch darajasi (N1–N3)."),
        ],
        sources=(("HSK 3.0 rasmiy dasturi", _OFFICIAL_SYLLABUS), ("13-dekabr imtihoni haqidagi e’lon", _OFFICIAL_LAUNCH), ("Eski HSK tavsifi", _OFFICIAL_OLD_HSK)),
    ),
    "/ru/hsk-3-0-vs-2-0/": _article(
        "ru", "hsk-versions", "hsk-versions",
        "HSK 3.0 и HSK 2.0: отличия и сколько слов — HSK AI",
        "Чем новый HSK 3.0 отличается от старого: сколько слов нужно для каждого уровня, что изменилось на экзамене и к какому варианту готовиться.",
        "Чем HSK 3.0 отличается от HSK 2.0",
        "HSK 3.0 — новая версия экзамена: в ней 9 уровней вместо 6, а на начальных уровнях нужно больше слов. 13 декабря 2026 года её впервые официально провели по всему миру. Если вы готовитесь сейчас, выбирайте новую.",
        [
            ("Сколько слов на каждом уровне", "Число включает слова предыдущих уровней.",
             (("HSK 1", "150", "300"), ("HSK 2", "300", "500"), ("HSK 3", "600", "1000"), ("HSK 4", "1200", "2000"), ("HSK 5", "2500", "3600")),
             ("Уровень", "HSK 2.0", "HSK 3.0")),
            ("Что изменилось на экзамене", "В HSK 2 появилось письмо. В HSK 3 стало меньше вопросов.",
             (("HSK 1", "40 вопросов, около 40 минут", "40 вопросов, около 40 минут"),
              ("HSK 2", "60 вопросов, около 55 минут; письма нет", "60 вопросов, около 60 минут; 10 из них — письмо"),
              ("HSK 3", "80 вопросов, около 90 минут", "70 вопросов, около 83 минут")),
             ("Уровень", "HSK 2.0", "HSK 3.0")),
            ("Устный экзамен", "В HSK 1 и HSK 2 устной части нет. Начиная с HSK 3 у каждого уровня свой устный тест. На пробных экзаменах 2026 года на него нужно было записываться вместе с письменным. Перед регистрацией уточните порядок в экзаменационном центре."),
            ("Для HSK 1 нужно 500 слов или 300?", "Для экзамена — 300. Число 500, которое встречается в интернете, относится к языковому стандарту 2021 года. Программа экзамена вышла отдельно, в ноябре 2025 года, и начальные уровни в ней легче."),
            ("Если вы учились по старому HSK", "Выученные слова не пропадут. 300 слов старого HSK 2 по объёму равны новому HSK 1, но списки не совпадают: слова нового уровня просмотрите отдельно. Примут ли старый сертификат, спросите там, куда подаёте документы."),
            ("Что есть в HSK AI", "Обе версии: уровни 1–4 HSK 2.0 и первые три уровня HSK 3.0 (N1–N3)."),
        ],
        sources=(("Официальная программа HSK 3.0", _OFFICIAL_SYLLABUS), ("Объявление об экзамене 13 декабря", _OFFICIAL_LAUNCH), ("Описание старого HSK", _OFFICIAL_OLD_HSK)),
    ),
    "/tj/hsk-3-0-vs-2-0/": _article(
        "tg", "hsk-versions", "hsk-versions",
        "Фарқи HSK 3.0 ва HSK 2.0: калимаҳо, имтиҳон — HSK AI",
        "HSK 3.0-и нав аз кӯҳна чӣ фарқ дорад: барои ҳар сатҳ чанд калима лозим аст, дар имтиҳон чӣ тағйир ёфт ва ба кадомаш тайёрӣ дидан беҳтар аст.",
        "Фарқи HSK 3.0 ва HSK 2.0",
        "HSK 3.0 шакли нави имтиҳон аст: ба ҷойи 6 сатҳ 9 сатҳ дорад ва дар сатҳҳои аввал калимаи бештар лозим аст. Он 13 декабри 2026 бори аввал дар тамоми ҷаҳон расман гузаронида шуд. Агар ҳоло тайёрӣ бинед, шакли навро интихоб кунед.",
        [
            ("Дар ҳар сатҳ чанд калима", "Шумора калимаҳои сатҳҳои пешинаро ҳам дар бар мегирад.",
             (("HSK 1", "150", "300"), ("HSK 2", "300", "500"), ("HSK 3", "600", "1000"), ("HSK 4", "1200", "2000"), ("HSK 5", "2500", "3600")),
             ("Сатҳ", "HSK 2.0", "HSK 3.0")),
            ("Дар имтиҳон чӣ тағйир ёфт", "Дар HSK 2 акнун қисми навиштан ҳаст. Дар HSK 3 саволҳо камтар шуданд.",
             (("HSK 1", "40 савол, тақрибан 40 дақиқа", "40 савол, тақрибан 40 дақиқа"),
              ("HSK 2", "60 савол, тақрибан 55 дақиқа; навиштан нест", "60 савол, тақрибан 60 дақиқа; 10-тоаш навиштан"),
              ("HSK 3", "80 савол, тақрибан 90 дақиқа", "70 савол, тақрибан 83 дақиқа")),
             ("Сатҳ", "HSK 2.0", "HSK 3.0")),
            ("Имтиҳони шифоҳӣ", "Дар HSK 1 ва HSK 2 қисми шифоҳӣ нест. Аз HSK 3 сар карда ҳар сатҳ тести шифоҳии худро дорад. Дар имтиҳонҳои озмоишии соли 2026 ба он якҷоя бо тести хаттӣ номнавис шудан лозим буд. Пеш аз номнависӣ тартибро аз маркази имтиҳон пурсед."),
            ("Барои HSK 1 500 калима лозим аст ё 300?", "Барои имтиҳон 300. Рақами 500, ки дар интернет вомехӯрад, ба стандарти забонии соли 2021 тааллуқ дорад. Барномаи имтиҳон моҳи ноябри 2025 алоҳида баромад ва дар он сатҳҳои аввал осонтаранд."),
            ("Агар аз рӯйи HSK-и кӯҳна хонда бошам", "Калимаҳои омӯхтаатон бефоида намемонанд. 300 калимаи HSK 2-и кӯҳна аз рӯйи ҳаҷм ба HSK 1-и нав баробар аст, вале рӯйхатҳо як хел нестанд: калимаҳои сатҳи навро алоҳида аз назар гузаронед. Қабул шудани сертификати кӯҳнаро аз ҷойе, ки ҳуҷҷат месупоред, пурсед."),
            ("Дар HSK AI кадомаш ҳаст", "Ҳардуяш: сатҳҳои 1–4-и HSK 2.0 ва се сатҳи аввали HSK 3.0 (N1–N3)."),
        ],
        sources=(("Барномаи расмии HSK 3.0", _OFFICIAL_SYLLABUS), ("Эълон дар бораи имтиҳони 13 декабр", _OFFICIAL_LAUNCH), ("Тавсифи HSK-и кӯҳна", _OFFICIAL_OLD_HSK)),
    ),
    "/uz/bu-vs-mei/": _article(
        "uz", "bu-mei", "bu-mei",
        "不 (bù) va 没 (méi) farqi: qoida va misollar — HSK AI",
        "Xitoy tilida 不 va 没 qachon ishlatiladi: qisqa qoida, pinyin va tarjimali misollar, ko‘p uchraydigan xatolar va javobli mashq.",
        "不 va 没 farqi",
        "不 (bù) — «qilmayman, emas»: hozir, odatda yoki kelajakda. 没 (méi) — «qilmadim, yo‘q»: ish bo‘lmagan yoki narsa mavjud emas.",
        [
            ("Bitta gap, ikki ma’no", "",
             (("我不吃。", "Wǒ bù chī.", "Yemayman."), ("我没吃。", "Wǒ méi chī.", "Yemadim."),
              ("他不来。", "Tā bù lái.", "U kelmaydi."), ("他没来。", "Tā méi lái.", "U kelmadi."))),
            ("Qachon 不", "Odat, xohish, kelajak va sifat bilan. 是 (bo‘lmoq) ham faqat 不 bilan inkor qilinadi.",
             (("我不喝茶。", "Wǒ bù hē chá.", "Men choy ichmayman."), ("我不想去。", "Wǒ bù xiǎng qù.", "Borgim kelmaydi."),
              ("他明天不来。", "Tā míngtiān bù lái.", "U ertaga kelmaydi."), ("我不忙。", "Wǒ bù máng.", "Band emasman."),
              ("她不是老师。", "Tā bú shì lǎoshī.", "U o‘qituvchi emas."))),
            ("Qachon 没", "Ish sodir bo‘lmagan bo‘lsa. 有 (bor) ham faqat 没 bilan inkor qilinadi.",
             (("我昨天没去。", "Wǒ zuótiān méi qù.", "Kecha bormadim."), ("我没看见。", "Wǒ méi kànjiàn.", "Ko‘rmadim."),
              ("他还没来。", "Tā hái méi lái.", "U hali kelmadi."), ("我没有哥哥。", "Wǒ méiyǒu gēge.", "Mening akam yo‘q."))),
            ("Ko‘p uchraydigan xatolar", "没 bo‘lgan gapda tugallangan ish belgisi 了 qo‘yilmaydi. 知道 (bilmoq) va 想 (xohlamoq) kabi fe’llar o‘tgan zamonda ham 不 bilan keladi: 昨天我不知道 — kecha bilmasdim.",
             (("我不有钱。", "我没有钱。", "Pulim yo‘q."), ("我昨天不去。", "我昨天没去。", "Kecha bormadim."), ("我没吃了。", "我没吃。", "Yemadim.")),
             ("Xato", "To‘g‘ri", "Ma’nosi")),
            ("不 ning ohangi", "不 to‘rtinchi ohangdagi bo‘g‘indan oldin ikkinchi ohangda o‘qiladi: bú shì, bú qù, bú kèqi. 没 ning ohangi o‘zgarmaydi."),
            ("O‘zingizni tekshiring", "不 mi yoki 没?",
             (("我＿是学生。", "不", "Men o‘quvchi emasman."), ("他昨天＿来。", "没", "U kecha kelmadi."), ("我＿有时间。", "没", "Vaqtim yo‘q."), ("明天我＿去。", "不", "Ertaga bormayman.")),
             ("Gap", "Javob", "Ma’nosi")),
        ],
    ),
    "/ru/bu-vs-mei/": _article(
        "ru", "bu-mei", "bu-mei",
        "不 (bù) и 没 (méi): разница, правило, примеры — HSK AI",
        "Когда в китайском ставить 不, а когда 没: короткое правило, примеры с пиньинем и переводом, частые ошибки и упражнение с ответами.",
        "Разница между 不 и 没",
        "不 (bù) — «не делаю, не являюсь»: сейчас, обычно или в будущем. 没 (méi) — «не сделал, нет»: действия не было или чего-то нет в наличии.",
        [
            ("Одна фраза, два смысла", "",
             (("我不吃。", "Wǒ bù chī.", "Я не ем / не буду есть."), ("我没吃。", "Wǒ méi chī.", "Я не ел."),
              ("他不来。", "Tā bù lái.", "Он не придёт."), ("他没来。", "Tā méi lái.", "Он не пришёл."))),
            ("Когда нужно 不", "Привычка, желание, будущее и прилагательные. 是 (быть) тоже отрицается только через 不.",
             (("我不喝茶。", "Wǒ bù hē chá.", "Я не пью чай."), ("我不想去。", "Wǒ bù xiǎng qù.", "Я не хочу идти."),
              ("他明天不来。", "Tā míngtiān bù lái.", "Завтра он не придёт."), ("我不忙。", "Wǒ bù máng.", "Я не занят."),
              ("她不是老师。", "Tā bú shì lǎoshī.", "Она не учитель."))),
            ("Когда нужно 没", "Действие не произошло. 有 (иметь) тоже отрицается только через 没.",
             (("我昨天没去。", "Wǒ zuótiān méi qù.", "Вчера я не ходил."), ("我没看见。", "Wǒ méi kànjiàn.", "Я не видел."),
              ("他还没来。", "Tā hái méi lái.", "Он ещё не пришёл."), ("我没有哥哥。", "Wǒ méiyǒu gēge.", "У меня нет старшего брата."))),
            ("Частые ошибки", "Вместе с 没 не ставят 了 — показатель завершённого действия. Глаголы вроде 知道 (знать) и 想 (хотеть) и в прошлом отрицаются через 不: 昨天我不知道 — вчера я не знал.",
             (("我不有钱。", "我没有钱。", "У меня нет денег."), ("我昨天不去。", "我昨天没去。", "Вчера я не ходил."), ("我没吃了。", "我没吃。", "Я не ел.")),
             ("Неверно", "Верно", "Значение")),
            ("Тон 不", "Перед слогом четвёртого тона 不 читается вторым тоном: bú shì, bú qù, bú kèqi. Тон 没 не меняется."),
            ("Проверьте себя", "不 или 没?",
             (("我＿是学生。", "不", "Я не ученик."), ("他昨天＿来。", "没", "Вчера он не пришёл."), ("我＿有时间。", "没", "У меня нет времени."), ("明天我＿去。", "不", "Завтра я не пойду.")),
             ("Предложение", "Ответ", "Значение")),
        ],
    ),
    "/tj/bu-vs-mei/": _article(
        "tg", "bu-mei", "bu-mei",
        "Фарқи 不 (bù) ва 没 (méi): қоида ва мисолҳо — HSK AI",
        "Дар забони хитоӣ 不 ва 没 кай истифода мешаванд: қоидаи кӯтоҳ, мисолҳо бо пинйин ва тарҷума, хатоҳои маъмул ва машқ бо ҷавоб.",
        "Фарқи 不 ва 没",
        "不 (bù) — «намекунам, нестам»: ҳоло, одатан ё дар оянда. 没 (méi) — «накардам, нест»: кор нашудааст ё чиз мавҷуд нест.",
        [
            ("Як ҷумла, ду маъно", "",
             (("我不吃。", "Wǒ bù chī.", "Намехӯрам."), ("我没吃。", "Wǒ méi chī.", "Нахӯрдам."),
              ("他不来。", "Tā bù lái.", "Ӯ намеояд."), ("他没来。", "Tā méi lái.", "Ӯ наомад."))),
            ("Кай 不 лозим аст", "Барои одат, хоҳиш, оянда ва сифат. 是 (будан) ҳам танҳо бо 不 инкор мешавад.",
             (("我不喝茶。", "Wǒ bù hē chá.", "Ман чой наменӯшам."), ("我不想去。", "Wǒ bù xiǎng qù.", "Рафтан намехоҳам."),
              ("他明天不来。", "Tā míngtiān bù lái.", "Ӯ фардо намеояд."), ("我不忙。", "Wǒ bù máng.", "Ман банд нестам."),
              ("她不是老师。", "Tā bú shì lǎoshī.", "Ӯ омӯзгор нест."))),
            ("Кай 没 лозим аст", "Вақте ки кор рух надодааст. 有 (доштан) ҳам танҳо бо 没 инкор мешавад.",
             (("我昨天没去。", "Wǒ zuótiān méi qù.", "Дирӯз нарафтам."), ("我没看见。", "Wǒ méi kànjiàn.", "Надидам."),
              ("他还没来。", "Tā hái méi lái.", "Ӯ ҳанӯз наомадааст."), ("我没有哥哥。", "Wǒ méiyǒu gēge.", "Ман бародари калонӣ надорам."))),
            ("Хатоҳои маъмул", "Бо 没 аломати кори анҷомёфта 了 гузошта намешавад. Феълҳое мисли 知道 (донистан) ва 想 (хостан) дар замони гузашта ҳам бо 不 меоянд: 昨天我不知道 — дирӯз намедонистам.",
             (("我不有钱。", "我没有钱。", "Пул надорам."), ("我昨天不去。", "我昨天没去。", "Дирӯз нарафтам."), ("我没吃了。", "我没吃。", "Нахӯрдам.")),
             ("Нодуруст", "Дуруст", "Маъно")),
            ("Оҳанги 不", "Пеш аз ҳиҷои оҳанги чорум 不 бо оҳанги дуюм хонда мешавад: bú shì, bú qù, bú kèqi. Оҳанги 没 тағйир намеёбад."),
            ("Худро санҷед", "不 ё 没?",
             (("我＿是学生。", "不", "Ман хонанда нестам."), ("他昨天＿来。", "没", "Ӯ дирӯз наомад."), ("我＿有时间。", "没", "Вақт надорам."), ("明天我＿去。", "不", "Фардо намеравам.")),
             ("Ҷумла", "Ҷавоб", "Маъно")),
        ],
    ),
})

for _lang, _words, _versions, _bu_mei, _hsk in (
    ("tg", "Калимаҳои HSK 1", "Фарқи HSK 3.0 ва 2.0", "Фарқи 不 ва 没", "Курсҳои HSK 1–4"),
    ("ru", "Слова HSK 1", "HSK 3.0 и 2.0: отличия", "Разница между 不 и 没", "Курсы HSK 1–4"),
    ("uz", "HSK 1 so‘zlari", "HSK 3.0 va 2.0 farqi", "不 va 没 farqi", "HSK 1–4 kurslari"),
):
    _links = {"hsk1-words": ("hsk1-words", _words, ""), "hsk-versions": ("hsk-versions", _versions, ""),
              "bu-mei": ("bu-mei", _bu_mei, "")}
    for _group in _links:
        RELATED_LINKS.setdefault(_group, {})[_lang] = [
            *(link for key, link in _links.items() if key != _group), ("hsk", _hsk, "")]
    RELATED_LINKS["hsk"][_lang] += [_links["hsk1-words"], _links["hsk-versions"]]
    RELATED_LINKS["learn-chinese"][_lang] += [_links["hsk1-words"], _links["bu-mei"]]


HOME_PATHS = {"tg": "/tj/", "ru": "/ru/", "uz": "/uz/", "x-default": "/"}
PAGE_PATHS = PAGE_TRANSLATIONS
CTA = {"tg": "Ботро дар Telegram кушоед", "ru": "Открыть бота в Telegram", "uz": "Telegram botni ochish"}
DOWNLOAD_CTA = {"tg": "Барномаҳои HSK AI-ро боргирӣ кунед",
                "ru": "Скачать приложения HSK AI",
                "uz": "HSK AI ilovalarini yuklab olish"}
# The download page has one address per language; /download is the Russian one.
# Its other words come from downloadPage.* of the course catalogue.
DOWNLOAD_PAGES = {
    "tg": {
        "path": "/tj/download/",
        "title": "Боргирии HSK AI — Android, iPhone, Windows ва macOS",
        "description": "Барномаҳои расмии HSK AI барои Android, Windows ва macOS. Барои iPhone ва iPad — PWA, ки тавассути Safari ба экрани асосӣ илова мешавад.",
        "h1": "Боргирии HSK AI",
        # Before the script runs: the Android steps, as most visitors come by phone.
        "steps": (
            ("APK-ро боргирӣ кунед", "Тугмаи боло файлро ба телефони шумо мегузорад."),
            ("Файлро кушоед ва насб кунед", "Файли боргиришударо пахш кунед → «Насб кардан»."),
            ("Ба HSK AI ворид шавед", "Бо Google, Apple ё Telegram-и дастрас ворид шавед. Барои обуна ва пешрафти пешина роҳи ба ҳамон ҳисоби HSK AI пайвастшударо истифода баред."),
        ),
    },
    "ru": {
        "path": DOWNLOAD_PATH,
        "title": "Скачать HSK AI — Android, macOS, Windows и PWA для iPhone",
        "description": "Официальные приложения HSK AI для Android, macOS и Windows. Для iPhone и iPad — PWA с установкой через Safari на экран «Домой».",
        "h1": "Скачать HSK AI",
    },
    "uz": {
        "path": "/uz/download/",
        "title": "HSK AI yuklab olish — Android, iPhone, Windows va macOS",
        "description": "Android, Windows va macOS uchun rasmiy HSK AI ilovalari. iPhone va iPad uchun — Safari orqali bosh ekranga qo‘shiladigan PWA.",
        "h1": "HSK AI’ni yuklab olish",
        "steps": (
            ("APK faylni yuklang", "Yuqoridagi tugma faylni telefoningizga saqlaydi."),
            ("Faylni oching va o‘rnating", "Yuklangan faylni bosing → «O‘rnatish»."),
            ("HSK AI hisobingizga kiring", "Ilovada mavjud Google, Apple yoki Telegram bilan kiring. Oldingi obuna va progress uchun o‘sha HSK AI hisobiga bog‘langan kirish usulidan foydalaning."),
        ),
    },
}
# Russian words of the page file that the course catalogue does not hold.
DOWNLOAD_PAGE_WORDS = {
    "Выбрать язык": {"tg": "Интихоби забон", "uz": "Tilni tanlash"},
    "Меню": {"tg": "Меню", "uz": "Menyu"},
    "Устройство": {"tg": "Дастгоҳ", "uz": "Qurilma"},
    "Установка HSK AI PWA на iPhone": {"tg": "Насби HSK AI PWA дар iPhone", "uz": "HSK AI PWA’ni iPhone’ga o‘rnatish"},
    "Официальные соцсети": {"tg": "Шабакаҳои расмӣ", "uz": "Rasmiy ijtimoiy tarmoqlar"},
    "Поддержка и документы": {"tg": "Дастгирӣ ва маълумот", "uz": "Yordam va hujjatlar"},
}


# Public HSK sample headings; the actual examples use the existing safe course projection.
HSK_SAMPLE_TITLES = {"ru": "Пример из курса HSK 1", "uz": "HSK 1 kursidan namuna", "tg": "Намуна аз курси HSK 1"}


# English reference, not a fourth learner locale. Authored here alongside
# the existing public catalog; only verified, public-safe facts belong here.
REFERENCE_PAGES = {
    "/knowledge/": {
        "lang": "en",
        "title": "HSK AI knowledge base — learning approach and product facts",
        "description": "A concise reference about HSK AI, Chinese course coverage, learning methods, supported languages and platforms, and access conditions.",
        "h1": "HSK AI knowledge base",
        "intro": "HSK AI is a Chinese-learning application designed for learners who use Uzbek, Tajik or Russian explanations. This English reference describes the product; it is not an English-language learner course.",
        "reviewed": "2026-12-07",
        "sections": [
            ("product", "Product and course coverage", "HSK AI combines structured Chinese lessons, vocabulary, grammar, dialogues, exercises and tests. The released HSK 2.0 course covers levels 1–4. As verified on 7 December 2026, the HSK 3.0 course has N1–N3 available. Course availability is not the same as exam registration, certification or a guarantee of passing. Check your account for access conditions."),
            ("learning", "Learning approach", "Lessons connect Chinese characters, pinyin and explanations in the learner’s language. Practice includes recalling vocabulary, using words in sentences, checking answers and returning to mistakes. Try to answer before checking the explanation, then use the same expression in a new sentence. The AI assistant can explain specific words and sentences, but may make errors; verify doubtful answers against the lesson or a teacher."),
            ("platforms", "Platforms and languages", "The learner languages are Uzbek, Tajik and Russian. Android and browser-based PWA access are supported; Telegram Mini App is another web entry. The official download page provides available installation channels, including desktop options. Platform features and availability can differ. The iPhone entry is a browser PWA, not a claim of a native App Store release."),
            ("facts", "Access, privacy and verified facts", "Free access to released course content is subject to applicable usage and access conditions. Some actions have daily or lifetime limits. Pro and trial access depend on account eligibility and current server settings. Check the subscription guide and actual account checkout before paying. No public page promises an exam result or an error-free AI answer. Privacy, security, and account deletion information is available on the official legal pages."),
        ],
        "links": [
            ("/ru/hsk/", "Course coverage in Russian"),
            ("/uz/hsk/", "Course coverage in Uzbek"),
            ("/tj/hsk/", "Course coverage in Tajik"),
            ("/ru/guide/features/", "Feature guide"),
            ("/ru/guide/subscription/", "Subscription and access guide"),
            ("/download", "Official downloads"),
            ("/privacy", "Privacy policy"),
            ("/account-deletion", "Account deletion"),
            ("https://www.chinesetest.cn/HSK", "Official HSK exam information"),
        ],
    },
}
REFERENCE_LINK_LABELS = {
    "ru": "База знаний (English)",
    "uz": "Bilimlar bazasi (English)",
    "tg": "Пойгоҳи дониш (English)",
}


# Release records are authored only after actual platform deployment/readback.
# One ID, date, version and public evidence URL; one translation per required
# locale. No auto-generated entries from commits, feature flags or drafts.
# Initial notes use verified production deployment evidence, not draft merges.
# Web releases are identified by source revision rather than an invented app version.
PUBLIC_RELEASES = (
    {
        "id": "hsk-ai-google-play-first-public-release-66",
        "date": "2026-12-12",
        "kind": "major",
        "version": "1.7.35",
        "platform": "Android · Google Play",
        "source_url": "https://play.google.com/store/apps/details?id=com.pomp.hskai",
        "copy": {
            "uz": {
                "title": "HSK AI Google Play’da mavjud",
                "summary": "Android uchun HSK AI’ni rasmiy Google Play sahifasidan o‘rnatish mumkin.",
                "body": "HSK AI’ning ochiq Google Play sahifasi 2026-yil 12-dekabrda hisobga kirmasdan tekshirildi. Sahifada o‘rnatish tugmasi, 1.7.35 versiya va birinchi Google Play relizi haqidagi izoh mavjud. Do‘konda oxirgi yangilanish sanasi 3-dekabr deb ko‘rsatilgan. Ushbu xabar sanasi mavjudlik tekshirilgan sanani bildiradi. O‘rnatish imkoniyati Google Play hisobingiz, mamlakat va qurilma mosligiga bog‘liq.",
            },
            "ru": {
                "title": "HSK AI доступен в Google Play",
                "summary": "HSK AI для Android можно установить с официальной страницы Google Play.",
                "body": "Открытая страница HSK AI в Google Play проверена 12 декабря 2026 года без входа в аккаунт. На ней есть кнопка установки, версия 1.7.35 и описание первого выпуска в Google Play. Магазин указывает 3 декабря как дату последнего обновления. Дата этой новости обозначает дату проверки доступности. Возможность установки зависит от аккаунта Google Play, страны и совместимости устройства.",
            },
            "tg": {
                "title": "HSK AI дар Google Play дастрас аст",
                "summary": "HSK AI барои Android-ро аз саҳифаи расмии Google Play насб кардан мумкин аст.",
                "body": "Саҳифаи кушодаи HSK AI дар Google Play 12 декабри соли 2026 бе ворид шудан ба ҳисоб санҷида шуд. Дар он тугмаи насб, версияи 1.7.35 ва шарҳи нашри аввал дар Google Play мавҷуд аст. Дӯкон 3 декабрро ҳамчун санаи навсозии охирин нишон медиҳад. Санаи ин хабар санаи санҷиши дастрасиро ифода мекунад. Имкони насб аз ҳисоби Google Play, кишвар ва мувофиқати дастгоҳ вобаста аст.",
            },
        },
    },
    {
        "id": "iphone-pwa-repeat-launch",
        "date": "2026-12-11",
        "kind": "minor",
        "version": "Web revision a5392472",
        "platform": "iPhone PWA",
        "source_url": "https://github.com/akbarholturaev11-lang/HSK-AI-Bot/commit/a5392472120ff66b6b1b9183f60aa5eb63c5999b",
        "copy": {
            "en": {
                "title": "Reduced repeat-launch downloads on iPhone",
                "summary": "The iPhone web app can reuse its application code between launches instead of downloading it with every full page response.",
                "body": "Repeat launches can reuse cached course code where supported. If loading fails, a retry is available in the course screen. This update reduces avoidable downloads; actual loading time depends on the device and connection.",
            },
        },
    },
    {
        "id": "russian-exercise-corrections",
        "date": "2026-12-08",
        "kind": "minor",
        "version": "Web revision 4e936880",
        "platform": "Web course",
        "source_url": "https://github.com/akbarholturaev11-lang/HSK-AI-Bot/pull/406",
        "copy": {
            "en": {
                "title": "Russian word-order exercise corrections",
                "summary": "Corrected 15 reviewed Russian word-order exercise cards.",
                "body": "The update improves wording and answer tiles in the affected exercises. It is a targeted correction, not a new course or an expansion of available HSK levels.",
            },
        },
    },
    {
        "id": "teacher-greeting-russian-exercise",
        "date": "2026-12-08",
        "kind": "minor",
        "version": "Web revision 0259718a",
        "platform": "Web course (HSK 3.0, Level 1)",
        "source_url": "https://github.com/akbarholturaev11-lang/HSK-AI-Bot/pull/405",
        "copy": {
            "en": {
                "title": "Teacher greeting exercise correction",
                "summary": "Clarified the Russian answer tiles for a teacher-greeting exercise.",
                "body": "The exercise now follows the order of the Chinese greeting more clearly, and its explanation recognizes the other natural Russian wording.",
            },
        },
    },
)
NEWS_LABELS = {
    "ru": ("Новости HSK AI", "Проверенные крупные обновления HSK AI.", "Пока нет опубликованных новостей.", "Дата публикации", "Версия", "Платформа", "Источник", "Исправления"),
    "uz": ("HSK AI yangiliklari", "HSK AI’ning tasdiqlangan yirik yangilanishlari.", "Hozircha e’lon qilingan yangilik yo‘q.", "E’lon qilingan sana", "Versiya", "Platforma", "Manba", "Tuzatishlar"),
    "tg": ("Ахбори HSK AI", "Навсозиҳои бузурги тасдиқшудаи HSK AI.", "Ҳоло ахбори нашршуда нест.", "Санаи нашр", "Версия", "Платформа", "Манбаъ", "Ислоҳот"),
    "en": ("HSK AI release notes", "Verified smaller user-facing updates to HSK AI.", "No release notes published yet.", "Published", "Version", "Platform", "Source", "Corrections"),
}
NEWS_PATHS = {"ru": "/ru/news/", "uz": "/uz/news/", "tg": "/tj/news/"}
NEWS_PATHS["en"] = "/release-notes/"


def build_release_pages(records):
    """Build exact public routes from the reviewed release catalog; reject bad records."""
    pages, seen = {}, set()
    grouped = {lang: [] for lang in NEWS_PATHS}
    for release in records:
        slug = release["id"]
        published = date.fromisoformat(release["date"])
        if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
                or slug in seen or published.isoformat() != release["date"]
                or published > date.today()):
            raise ValueError("Invalid or duplicate public release identity/date")
        seen.add(slug)
        if release["kind"] not in ("major", "minor"):
            raise ValueError("Invalid public release kind")
        locales = ("ru", "uz", "tg") if release["kind"] == "major" else ("en",)
        if set(release["copy"]) != set(locales):
            raise ValueError("Missing or unexpected public release locale")
        if not all(isinstance(release[k], str) and release[k].strip()
                   for k in ("version", "platform", "source_url")):
            raise ValueError("Missing public release evidence")
        source = urlsplit(release["source_url"])
        public_play_listing = release["source_url"] == (
            "https://play.google.com/store/apps/details?id=com.pomp.hskai"
        )
        if (source.scheme != "https" or not source.hostname
                or source.username or source.password or (source.query and not public_play_listing)):
            raise ValueError("Release evidence must be a public HTTPS URL")
        for lang in locales:
            copy = release["copy"][lang]
            if not all(isinstance(copy[k], str) and copy[k].strip()
                       for k in ("title", "summary", "body")):
                raise ValueError("Missing localized release copy")
        for correction in release.get("corrections", ()):
            correction_date = date.fromisoformat(correction["date"])
            if (not published <= correction_date <= date.today()
                    or set(correction["copy"]) != set(locales)
                    or not all(isinstance(v, str) and v.strip() for v in correction["copy"].values())):
                raise ValueError("Invalid public correction history")
        paths = {lang: NEWS_PATHS[lang] + release["date"] + "-" + slug + "/" for lang in locales}
        for lang in locales:
            grouped[lang].append(release)
            if release["kind"] == "minor":
                continue
            copy = release["copy"][lang]
            labels = NEWS_LABELS[lang]
            pages[paths[lang]] = {
                "lang": lang, "title": copy["title"] + " — HSK AI",
                "description": copy["summary"], "h1": copy["title"],
                "intro": copy["summary"], "published": release["date"],
                "date_label": labels[3], "alternates": paths,
                "release_id": slug, "version": release["version"],
                "platform": release["platform"], "source_url": release["source_url"],
                "sections": [("update", copy["title"], copy["body"])],
                "links": [(NEWS_PATHS[lang], labels[0]), (DOWNLOAD_PAGES[lang]["path"], "HSK AI")],
                "corrections": [(item["date"], item["copy"][lang]) for item in release.get("corrections", ())],
            }
    for lang, path in NEWS_PATHS.items():
        labels = NEWS_LABELS[lang]
        entries = []
        for release in sorted(grouped[lang], key=lambda item: (item["date"], item["id"]), reverse=True):
            copy = release["copy"][lang]
            entries.append({
                "id": release["id"], "date": release["date"], "title": copy["title"],
                "summary": copy["summary"], "body": copy["body"] if lang == "en" else "",
                "version": release["version"], "platform": release["platform"],
                "source_url": release["source_url"],
                "url": path + release["date"] + "-" + release["id"] + "/" if lang != "en" else "",
                "corrections": [(item["date"], item["copy"][lang]) for item in release.get("corrections", ())],
            })
        pages[path] = {
            "lang": lang, "title": labels[0], "description": labels[1],
            "h1": labels[0], "intro": labels[1] if entries else labels[2],
            "sections": [], "entries": entries, "noindex": not entries,
            "alternates": {key: NEWS_PATHS[key] for key in ("ru", "uz", "tg")} if lang != "en" else {},
            "links": [("/knowledge/", "HSK AI knowledge base")] if lang == "en" else [(HOME_PATHS[lang], "HSK AI")],
        }
    return pages


REFERENCE_PAGES.update(build_release_pages(PUBLIC_RELEASES))

# Owner-approved website composition. Canonical fixed copy for all three locales.
SITE_DESIGN = {
    "uz": {
        "h1": "Xitoy tilini o‘z tilingizda o‘rganing",
        "intro": "HSK darsliklari asosidagi darslar. Noldan boshlab, bosqichma-bosqich.",
        "android": "Android — Yuklab olish", "ios": "iPhone — O‘rnatish",
        "proofs": (
            ("Noldan boshlab, bosqichma-bosqich", "HSK darsliklari asosida tartibli o‘quv dasturi."),
            ("O‘qing. Tinglang. Mashq qiling.", "Dialoglar, yangi so‘zlar, grammatika va mashqlar."),
            ("Tushunmadingizmi? AI’dan so‘rang.", "Qiyin so‘zlar va grammatikani o‘z tilingizda tushuning."),
        ),
        "final": "Xitoy tilini bugun boshlang", "learning": "O‘rganish", "information": "Ma’lumot",
        "trial": "Bepul sinab ko‘rish", "pro": "Pro olish",
        "trial_title": "Avval sinab ko‘ring", "pro_title": "HSK AI Pro bilan davom eting",
        "trial_terms": "Sinov imkoniyati va shartlari hisobingizga kirgandan keyin ko‘rsatiladi. Bosish sinovni avtomatik boshlamaydi.",
        "pro_terms": "Amaldagi narx, muddat va to‘lov usullari hisobingizdagi to‘lov sahifasida ko‘rsatiladi. To‘lovni o‘zingiz tasdiqlaysiz.",
        "play": "Videoni ko‘rish", "pause": "Videoni to‘xtatish",
        "media_fallback": "Mahsulot videosini hozir ko‘rsatib bo‘lmadi.",
    },
    "ru": {
        "h1": "Учите китайский на своём языке",
        "intro": "Уроки по учебникам HSK. С нуля, шаг за шагом.",
        "android": "Android — Скачать", "ios": "iPhone — Установить",
        "proofs": (
            ("С нуля, шаг за шагом", "Последовательная программа по учебникам HSK."),
            ("Читайте. Слушайте. Практикуйтесь.", "Диалоги, новые слова, грамматика и упражнения."),
            ("Не поняли? Спросите AI.", "Разбирайтесь в сложных словах и грамматике на своём языке."),
        ),
        "final": "Начните учить китайский сегодня", "learning": "Обучение", "information": "Информация",
        "trial": "Попробовать бесплатно", "pro": "Оформить Pro",
        "trial_title": "Сначала попробуйте", "pro_title": "Продолжайте с HSK AI Pro",
        "trial_terms": "Доступность и условия пробного периода показаны после входа в аккаунт. Переход не запускает его автоматически.",
        "pro_terms": "Актуальные цена, срок и способы оплаты показаны на странице оплаты в вашем аккаунте. Вы сами подтверждаете оплату.",
        "play": "Смотреть видео", "pause": "Приостановить видео",
        "media_fallback": "Сейчас не удалось показать видео продукта.",
    },
    "tg": {
        "h1": "Забони чиниро ба забони худ омӯзед",
        "intro": "Дарсҳо аз рӯи китобҳои HSK. Аз сифр, қадам ба қадам.",
        "android": "Android — Боргирӣ", "ios": "iPhone — Насб кардан",
        "proofs": (
            ("Аз сифр, қадам ба қадам", "Барномаи таълимии муназзам аз рӯи китобҳои HSK."),
            ("Хонед. Гӯш кунед. Машқ кунед.", "Муколамаҳо, калимаҳои нав, грамматика ва машқҳо."),
            ("Нафаҳмидед? Аз AI пурсед.", "Калимаҳои душвор ва грамматикаро ба забони худ фаҳмед."),
        ),
        "final": "Омӯзиши забони чиниро имрӯз оғоз кунед", "learning": "Омӯзиш", "information": "Маълумот",
        "trial": "Ройгон санҷидан", "pro": "Гирифтани Pro",
        "trial_title": "Аввал санҷед", "pro_title": "Бо HSK AI Pro идома диҳед",
        "trial_terms": "Дастрасӣ ва шартҳои давраи озмоишӣ пас аз ворид шудан ба ҳисоб нишон дода мешаванд. Гузариш онро худкор оғоз намекунад.",
        "pro_terms": "Нарх, муҳлат ва роҳҳои пардохти ҷорӣ дар саҳифаи пардохти ҳисоби шумо нишон дода мешаванд. Пардохтро худатон тасдиқ мекунед.",
        "play": "Дидани видео", "pause": "Таваққуфи видео",
        "media_fallback": "Ҳоло видеои маҳсулотро нишон додан нашуд.",
    },
}

# Preserve installation and independence disclosures in the help section.
# The acquisition page has a single approved headline and supporting line.
for _lang in ("uz", "ru", "tg"):
    _home = PAGES[HOME_PATHS[_lang]]
    _guide = PAGES[PAGE_PATHS["guide"][_lang]]
    _guide["sections"].insert(0, _home["sections"][-1])
PAGES["/ru/guide/"]["sections"].append(PAGES["/"]["sections"][-1])
for _path in HOME_PATHS.values():
    _home = PAGES[_path]
    _design = SITE_DESIGN[_home["lang"]]
    _home.update(h1=_design["h1"], intro=_design["intro"], sections=_design["proofs"])
