package com.pomp.hskai.feature.onboarding

import android.animation.ValueAnimator
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.view.HapticFeedbackConstants
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import com.pomp.hskai.R
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.design.PompColors
import java.util.Locale

/**
 * Native port of `app/static/course_v3_onboarding.html`.
 *
 * The Mini App remains the visual/product source of truth. This composable owns
 * presentation only; server completion is deliberately injected through
 * callbacks so Android cannot create a second course-rules implementation.
 */
@Immutable
data class OnboardingUiState(
    val step: Int = 0,
    val selectedTrack: String = "hsk20",
    val selectedLevel: String = "beginner",
    val selectedGoal: String = "hsk_exam",
    val liEnabled: Boolean = false,
    val selectedGoals: List<String> = listOf("hsk_exam"),
    val dailyMinutes: Int = 10,
    val preferredFocus: String = "none",
    val streakTargetDays: Int = 7,
    val hsk30Enabled: Boolean = false,
    val hsk30Allowed: Boolean = false,
    val hsk30LiveLevels: List<String> = listOf("nhsk1"),
    val hsk30IsNew: Boolean = false,
    val hsk30PaymentEnabled: Boolean = false,
    val hsk30PriceTjs: Int = 0,
    val hsk30PriceDisplay: String = "",
    val optin: Boolean = false,
    val submitting: Boolean = false,
    val error: Boolean = false,
)

@Immutable
data class OnboardingCopy(
    val hello: String,
    val boot: String,
    val askLevel: String,
    val levelHint: String,
    val askVersion: String,
    val versionHint: String,
    val hsk20BooksDescription: String,
    val hsk30BooksDescription: String,
    val start: String,
    val continueLabel: String,
    val firstLesson: String,
    val retry: String,
    val askGoal: String,
    val goalHint: String,
    val welcomeNote: String,
    val levelNote: String,
    val goalNote: String,
    val back: String,
    val saving: String,
    val saveError: String,
    val beginner: String,
    val beginnerSub: String,
    val selected: String,
    val courseVersion: String,
    val hsk20: String,
    val hsk30: String,
    val hsk30Disabled: String,
    val notifyTitle: String,
    val notifyLessons: String,
    val notifyUpdates: String,
    val notifyPayments: String,
    val notifyAllow: String,
    val notifyLater: String,
) {
    companion object {
        fun forLanguage(language: String): OnboardingCopy = when (language.lowercase()) {
            "uz" -> OnboardingCopy(
                hello = "Salom! Men Li ustozman.",
                boot = "Xitoy tilini qadamma-qadam o'rganing. O'zingizga mos darajadan boshlang.",
                askLevel = "Xitoy tilini qanchalik bilasiz?",
                levelHint = "HSK — xitoy tilini bilish darajalari.",
                askVersion = "Qaysi HSK versiyasi orqali boshlamoqchisiz?",
                versionHint = "Tanlangan versiyaga mos darsliklardan boshlang.",
                hsk20BooksDescription = "HSK 2.0 eski darsliklari",
                hsk30BooksDescription = "HSK 3.0 yangi darsliklari",
                start = "Boshlash",
                continueLabel = "Davom etish",
                firstLesson = "Birinchi darsni boshlash",
                retry = "Qayta urinib ko'rish",
                askGoal = "Xitoy tili sizga nima uchun kerak?",
                goalHint = "Kunlik rejangiz shu maqsadga mos bo'ladi.",
                welcomeNote = "3 ta qisqa savol. Keyin — birinchi dars.",
                levelNote = "O'zingizga mos darajani tanlang.",
                goalNote = "Tayyor. Endi birinchi darsingizga o'tamiz.",
                back = "Orqaga",
                saving = "Saqlanmoqda…",
                saveError = "Tanlov saqlanmadi. Internetni tekshirib, qayta urinib ko'ring.",
                beginner = "Xitoy tilini umuman bilmayman",
                beginnerSub = "Avval hanzi, pinyin va tonlarni tushunamiz",
                selected = "Darajangiz",
                courseVersion = "Kurs versiyasi",
                hsk20 = "HSK 2.0",
                hsk30 = "HSK 3.0",
                hsk30Disabled = "HSK 3.0 hozircha yopiq.",
                notifyTitle = "Bildirishnomalarni yoqing",
                notifyLessons = "Kechqurun darsni eslatib turamiz",
                notifyUpdates = "Yangi versiya chiqqanda bir marta xabar beramiz",
                notifyPayments = "To‘lov tasdiqlansa yoki rad etilsa xabar beramiz",
                notifyAllow = "Yoqish",
                notifyLater = "Keyinroq",
            )
            "tg", "tj" -> OnboardingCopy(
                hello = "Салом! Ман устод Ли ҳастам.",
                boot = "Забони чинӣ — қадам ба қадам. Аз сатҳи мувофиқ оғоз кунед.",
                askLevel = "Забони чиниро то чӣ андоза медонед?",
                levelHint = "HSK — сатҳҳои дониши забони чинӣ аст.",
                askVersion = "Бо кадом версияи HSK оғоз мекунед?",
                versionHint = "Китобҳо мувофиқи версияи интихобшуда иваз мешаванд.",
                hsk20BooksDescription = "Китобҳои кӯҳнаи HSK 2.0",
                hsk30BooksDescription = "Китобҳои нави HSK 3.0",
                start = "Оғоз",
                continueLabel = "Идома",
                firstLesson = "Оғози дарси аввал",
                retry = "Боз кӯшиш кунед",
                askGoal = "Забони чинӣ ба шумо барои чӣ лозим аст?",
                goalHint = "Нақшаи рӯзонаи шумо ба ин мақсад мувофиқ мешавад.",
                welcomeNote = "Ҳамагӣ 3 савол — ва ба дарси аввал.",
                levelNote = "Сатҳи мувофиқи худро интихоб кунед.",
                goalNote = "Тайёр. Ба дарси аввалини шумо мегузарем.",
                back = "Бозгашт",
                saving = "Сабт мешавад…",
                saveError = "Интихоб сабт нашуд. Пайвастро санҷида, боз кӯшиш кунед.",
                beginner = "Забони чиниро тамоман намедонам",
                beginnerSub = "Аввал ханзӣ, пинйин ва оҳангҳоро мефаҳмем",
                selected = "Сатҳи шумо",
                courseVersion = "Версияи курс",
                hsk20 = "HSK 2.0",
                hsk30 = "HSK 3.0",
                hsk30Disabled = "HSK 3.0 ҳоло баста аст.",
                notifyTitle = "Огоҳиномаҳоро фаъол кунед",
                notifyLessons = "Бегоҳӣ дарсро ёдрас мекунем",
                notifyUpdates = "Вақте версияи нав барояд, як бор хабар медиҳем",
                notifyPayments = "Ҳангоми тасдиқ ё рад шудани пардохт хабар медиҳем",
                notifyAllow = "Фаъол кардан",
                notifyLater = "Баъдтар",
            )
            else -> OnboardingCopy(
                hello = "Привет! Я учитель Ли.",
                boot = "Китайский — шаг за шагом. Начните с того, что уже знаете.",
                askLevel = "Сколько китайского вы уже знаете?",
                levelHint = "HSK — это уровни знания китайского языка.",
                askVersion = "С какой версии HSK вы хотите начать?",
                versionHint = "Учебники меняются вместе с выбранной версией.",
                hsk20BooksDescription = "Учебники старого HSK 2.0",
                hsk30BooksDescription = "Новые учебники HSK 3.0",
                start = "Начать",
                continueLabel = "Продолжить",
                firstLesson = "Начать первый урок",
                retry = "Попробовать снова",
                askGoal = "Зачем вам китайский?",
                goalHint = "Подберём акцент в вашем плане на день.",
                welcomeNote = "Всего 3 вопроса — и к первому уроку.",
                levelNote = "Выберите свой уровень — я помогу начать.",
                goalNote = "Всё готово. Перейдём к вашему первому уроку.",
                back = "Назад",
                saving = "Сохраняем…",
                saveError = "Не удалось сохранить выбор. Проверьте соединение и попробуйте снова.",
                beginner = "Я совсем с нуля",
                beginnerSub = "Сначала разберём ханцзы, пиньинь и тоны",
                selected = "Ваш уровень",
                courseVersion = "Версия курса",
                hsk20 = "HSK 2.0",
                hsk30 = "HSK 3.0",
                hsk30Disabled = "HSK 3.0 пока закрыт.",
                notifyTitle = "Включите уведомления",
                notifyLessons = "Вечером напомним про занятие",
                notifyUpdates = "Один раз сообщим, когда выйдет новая версия",
                notifyPayments = "Сообщим, когда платёж подтвердят или отклонят",
                notifyAllow = "Включить",
                notifyLater = "Позже",
            )
        }
    }
}

private data class LevelOption(
    val key: String,
    val title: String,
    val subtitle: String,
    val isNew: Boolean = false,
)
private data class GoalOption(
    val key: String,
    val titles: Map<String, String>,
    val subtitles: Map<String, String>,
    val icon: OnboardingIconKind,
)

private val stageEaseOut = CubicBezierEasing(0f, 0f, 0.58f, 1f)
private val cssEase = CubicBezierEasing(0.25f, 0.1f, 0.25f, 1f)

private val goals = listOf(
    GoalOption(
        "hsk_exam",
        mapOf("uz" to "HSK imtihonini topshirish", "ru" to "Сдать HSK", "tg" to "Супоридани HSK"),
        mapOf("uz" to "Ko'proq test va xatolar ustida ish", "ru" to "Больше тестов и разбора ошибок", "tg" to "Бештар тест ва кор бар хатоҳо"),
        OnboardingIconKind.HskExam,
    ),
    GoalOption(
        "daily_communication",
        mapOf("uz" to "Kundalik muloqot", "ru" to "Общаться в жизни", "tg" to "Муоширати ҳаррӯза"),
        mapOf("uz" to "Ko'proq gapirish va talaffuz", "ru" to "Больше речи и произношения", "tg" to "Бештар сухан ва талаффуз"),
        OnboardingIconKind.DailyCommunication,
    ),
    GoalOption(
        "travel",
        mapOf("uz" to "Sayohat", "ru" to "Путешествия", "tg" to "Сафар"),
        mapOf("uz" to "Yo'ldagi holatlar va so'zlar", "ru" to "Живые ситуации и слова в дороге", "tg" to "Ҳолатҳо ва калимаҳои роҳ"),
        OnboardingIconKind.Travel,
    ),
    GoalOption(
        "work_china",
        mapOf("uz" to "Ish uchun xitoy tili", "ru" to "Работа с Китаем", "tg" to "Забони чинӣ барои кор"),
        mapOf("uz" to "Ishchan, hurmatli nutq", "ru" to "Вежливая рабочая речь", "tg" to "Сухани кории боэҳтиром"),
        OnboardingIconKind.WorkChina,
    ),
    GoalOption(
        "study_china",
        mapOf("uz" to "Xitoyda o'qish", "ru" to "Учёба в Китае", "tg" to "Таҳсил дар Чин"),
        mapOf("uz" to "Kursga va so'z boyligiga urg'u", "ru" to "Упор на курс и словарный запас", "tg" to "Таъкид ба курс ва луғат"),
        OnboardingIconKind.StudyChina,
    ),
)

/**
 * Bundle only labels with exact UZ/RU/TJ source parity.
 * Android-specific wording stays in OnboardingCopy.forLanguage as fallback.
 */
internal fun OnboardingCopy.withBundledCatalog(context: Context, language: String): OnboardingCopy {
    return runCatching {
        val config = Configuration(context.resources.configuration)
        config.setLocale(Locale.forLanguageTag(canonicalLanguage(language)))
        val localized = context.createConfigurationContext(config)
        copy(
            hello = localized.getString(R.string.hsk_course_onboarding_hello),
            boot = localized.getString(R.string.hsk_course_onboarding_boot),
            askLevel = localized.getString(R.string.hsk_course_onboarding_ask),
            levelHint = localized.getString(R.string.hsk_course_onboarding_level_hint),
            askVersion = localized.getString(R.string.hsk_course_onboarding_ask_version),
            hsk20BooksDescription = localized.getString(R.string.hsk_course_onboarding_books20),
            hsk30BooksDescription = localized.getString(R.string.hsk_course_onboarding_books30),
            start = localized.getString(R.string.hsk_course_onboarding_start),
            continueLabel = localized.getString(R.string.hsk_course_onboarding_cont),
            firstLesson = localized.getString(R.string.hsk_course_onboarding_first),
            retry = localized.getString(R.string.hsk_course_onboarding_retry),
            askGoal = localized.getString(R.string.hsk_course_onboarding_ask_goal),
            goalHint = localized.getString(R.string.hsk_course_onboarding_goal_hint),
            welcomeNote = localized.getString(R.string.hsk_course_onboarding_welcome_note),
            levelNote = localized.getString(R.string.hsk_course_onboarding_level_note),
            goalNote = localized.getString(R.string.hsk_course_onboarding_goal_note),
            back = localized.getString(R.string.hsk_course_onboarding_back),
            saving = localized.getString(R.string.hsk_course_onboarding_saving),
            selected = localized.getString(R.string.hsk_course_onboarding_selected),
            courseVersion = localized.getString(R.string.hsk_course_onboarding_course_version),
            hsk20 = localized.getString(R.string.hsk_course_onboarding_hsk20),
            hsk30 = localized.getString(R.string.hsk_course_onboarding_hsk30),
            hsk30Disabled = localized.getString(R.string.hsk_course_onboarding_hsk30_disabled),
            beginner = localized.getString(R.string.hsk_course_android_onboarding_beginner),
            beginnerSub = localized.getString(R.string.hsk_course_android_onboarding_beginner_sub),
            saveError = localized.getString(R.string.hsk_course_android_onboarding_save_error),
            notifyTitle = localized.getString(R.string.hsk_course_onboarding_notification_title),
            notifyLessons = localized.getString(R.string.hsk_course_onboarding_notification_lessons),
            notifyUpdates = localized.getString(R.string.hsk_course_onboarding_notification_updates),
            notifyPayments = localized.getString(R.string.hsk_course_onboarding_notification_payments),
            notifyAllow = localized.getString(R.string.hsk_course_onboarding_notification_allow),
            notifyLater = localized.getString(R.string.hsk_course_onboarding_notification_later),
        )
    }.getOrDefault(this)
}

@Composable
fun OnboardingScreen(
    language: String,
    state: OnboardingUiState,
    onTrackSelected: (String) -> Unit,
    onLevelSelected: (String) -> Unit,
    onGoalSelected: (String) -> Unit,
    onBack: () -> Unit,
    onNext: () -> Unit,
    modifier: Modifier = Modifier,
    guestEntry: Boolean = false,
) {
    BackHandler(enabled = (state.step > 0 || guestEntry) && !state.submitting, onBack = onBack)
    val context = LocalContext.current
    val bundledCopy = remember(language, context) {
        OnboardingCopy.forLanguage(language).withBundledCatalog(context, language)
    }
    val copy = if (guestEntry) bundledCopy.copy(
        hello = stringResource(R.string.li_copy_hello),
        boot = stringResource(R.string.li_copy_intro),
        start = stringResource(R.string.li_copy_cont),
        welcomeNote = "",
    ) else bundledCopy
    val view = LocalView.current
    val configuration = LocalConfiguration.current
    val layoutSpec = remember(configuration.screenWidthDp, configuration.screenHeightDp) {
        OnboardingLayoutSpec.resolve(
            widthDp = configuration.screenWidthDp,
            heightDp = configuration.screenHeightDp,
        )
    }
    val motionEnabled = remember {
        Build.VERSION.SDK_INT < Build.VERSION_CODES.O || ValueAnimator.areAnimatorsEnabled()
    }
    var reactionKey by remember(state.step) { mutableIntStateOf(0) }
    var stageEntered by remember(state.step, motionEnabled) { mutableStateOf(!motionEnabled) }
    val stageAlpha by animateFloatAsState(
        targetValue = if (stageEntered) 1f else 0f,
        animationSpec = tween(
            durationMillis = if (motionEnabled) 240 else 0,
            easing = stageEaseOut,
        ),
        label = "onboarding-stage-alpha",
    )
    val stageOffset by animateFloatAsState(
        targetValue = if (stageEntered) 0f else 6f,
        animationSpec = tween(
            durationMillis = if (motionEnabled) 240 else 0,
            easing = stageEaseOut,
        ),
        label = "onboarding-stage-offset",
    )
    LaunchedEffect(state.step, motionEnabled) {
        stageEntered = true
    }
    val selectionFeedback: () -> Unit = {
        view.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
        reactionKey += 1
    }
    HskSceneSurface(modifier = modifier.fillMaxSize()) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
            Column(
                modifier = Modifier
                    .fillMaxHeight()
                    .widthIn(max = 520.dp)
                    .fillMaxWidth()
                    .drawBehind {
                        if (layoutSpec.wideWidth) {
                            val stroke = 1.dp.toPx()
                            val halfStroke = stroke / 2f
                            drawLine(
                                color = PompColors.Divider,
                                start = Offset(halfStroke, 0f),
                                end = Offset(halfStroke, size.height),
                                strokeWidth = stroke,
                            )
                            drawLine(
                                color = PompColors.Divider,
                                start = Offset(size.width - halfStroke, 0f),
                                end = Offset(size.width - halfStroke, size.height),
                                strokeWidth = stroke,
                            )
                        }
                    }
                    .windowInsetsPadding(WindowInsets.safeDrawing),
            ) {
                if (state.step > 0 || guestEntry) {
                    OnboardingTopBar(
                        step = state.step,
                        backLabel = copy.back,
                        onBack = onBack,
                        disabled = state.submitting,
                        motionEnabled = motionEnabled,
                        layoutSpec = layoutSpec,
                        totalSteps = if (state.liEnabled) 5 else 3,
                        showStepCount = !state.liEnabled && state.step > 0,
                        showProgress = state.step > 0,
                    )
                }

                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth()
                        .graphicsLayer {
                            alpha = stageAlpha
                            translationY = stageOffset.dp.toPx()
                        },
                ) {
                    key(state.step) {
                        when (state.step) {
                            0 -> WelcomeStep(
                                copy = copy,
                                motionEnabled = motionEnabled,
                                layoutSpec = layoutSpec,
                            )
                            1 -> CourseVersionChoiceStep(
                                copy = copy,
                                state = state,
                                reactionKey = reactionKey,
                                motionEnabled = motionEnabled,
                                layoutSpec = layoutSpec,
                                onTrackSelected = { track ->
                                    onTrackSelected(track)
                                    selectionFeedback()
                                },
                            )
                            2 -> ChoiceStep(
                                question = copy.askLevel,
                                helper = copy.levelHint,
                                reactionKey = reactionKey,
                                motionEnabled = motionEnabled,
                                layoutSpec = layoutSpec,
                            ) {
                                LevelChoices(
                                    language = language,
                                    copy = copy,
                                    track = state.selectedTrack,
                                    liveHsk30Levels = state.hsk30LiveLevels,
                                    selected = state.selectedLevel,
                                    enabled = !state.submitting,
                                    motionEnabled = motionEnabled,
                                    layoutSpec = layoutSpec,
                                    onSelected = { key ->
                                        onLevelSelected(key)
                                        selectionFeedback()
                                    },
                                )
                            }
                            else -> ChoiceStep(
                                question = copy.askGoal,
                                helper = copy.goalHint,
                                reactionKey = reactionKey,
                                motionEnabled = motionEnabled,
                                layoutSpec = layoutSpec,
                            ) {
                                SelectedLevelSummary(copy, state.selectedLevel, state.selectedTrack)
                                GoalChoices(
                                    language = language,
                                    selected = state.selectedGoal,
                                    enabled = !state.submitting,
                                    motionEnabled = motionEnabled,
                                    layoutSpec = layoutSpec,
                                    onSelected = { key ->
                                        onGoalSelected(key)
                                        selectionFeedback()
                                    },
                                )
                            }
                        }
                    }
                }

                OnboardingFooter(
                    copy = copy,
                    state = state,
                    onNext = onNext,
                    motionEnabled = motionEnabled,
                    layoutSpec = layoutSpec,
                )
            }
        }
    }
}

@Composable
internal fun OnboardingTopBar(
    step: Int,
    backLabel: String,
    onBack: () -> Unit,
    disabled: Boolean,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    totalSteps: Int = 3,
    showStepCount: Boolean = true,
    showProgress: Boolean = true,
    nativeLi: Boolean = false,
) {
    val progress by animateFloatAsState(
        targetValue = (step.toFloat() / totalSteps).coerceIn(0f, 1f),
        animationSpec = tween(
            durationMillis = if (motionEnabled) 300 else 0,
            easing = cssEase,
        ),
        label = "onboarding-progress",
    )
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(
                start = layoutSpec.topHorizontalPadding.dp,
                end = layoutSpec.topHorizontalPadding.dp,
                top = 14.dp,
                bottom = 4.dp,
            ),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(if (nativeLi) 48.dp else 44.dp)
                .clip(RoundedCornerShape(12.dp))
                .clickable(enabled = !disabled, role = Role.Button, onClick = onBack)
                .semantics { contentDescription = backLabel },
            contentAlignment = Alignment.Center,
        ) {
            MiniAppOnboardingIcon(
                kind = OnboardingIconKind.Back,
                tint = PompColors.InkSecondary,
            )
        }
        Spacer(Modifier.width(layoutSpec.topGap.dp))
        if (showProgress) {
            Box(
                modifier = Modifier
                    .weight(1f)
                    .height(8.dp)
                    .clip(RoundedCornerShape(20.dp))
                    .background(PompColors.Divider)
                    .semantics {
                        progressBarRangeInfo = androidx.compose.ui.semantics.ProgressBarRangeInfo(
                            current = step.toFloat(),
                            range = 0f..totalSteps.toFloat(),
                            steps = totalSteps - 1,
                        )
                    },
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth(progress)
                        .height(8.dp)
                        .background(PompColors.Cinnabar),
                )
            }
        }
        if (showStepCount) {
            Spacer(Modifier.width(layoutSpec.topGap.dp))
            Text(
                "$step / $totalSteps",
                color = PompColors.InkSecondary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
            )
        }
    }
}

@Composable
private fun WelcomeStep(
    copy: OnboardingCopy,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(
                start = layoutSpec.welcomeHorizontalPadding.dp,
                end = layoutSpec.welcomeHorizontalPadding.dp,
                top = layoutSpec.welcomeTopPadding.dp,
                bottom = layoutSpec.welcomeBottomPadding.dp,
            ),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        SpeechBubble(text = copy.hello, centeredTail = true, large = false)
        Spacer(Modifier.height(layoutSpec.welcomeBubbleBottomMargin.dp))
        Box(
            Modifier.size(
                layoutSpec.welcomePandaWidth.dp,
                layoutSpec.welcomePandaHeight.dp,
            ),
            contentAlignment = Alignment.Center,
        ) {
            OnboardingPandaMascot(
                motionEnabled = motionEnabled,
                modifier = Modifier.fillMaxSize(),
            )
        }
        Spacer(Modifier.height(layoutSpec.welcomePandaBottomMargin.dp))
        Text(
            "HSK AI",
            color = PompColors.Cinnabar,
            fontSize = layoutSpec.welcomeTitleSize.sp,
            lineHeight = (layoutSpec.welcomeTitleSize * 1.15f).sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = (-1).sp,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(14.dp))
        Text(
            copy.boot,
            color = PompColors.InkSecondary,
            style = MaterialTheme.typography.bodyLarge.copy(
                fontSize = layoutSpec.welcomeBodySize.sp,
                lineHeight = (layoutSpec.welcomeBodySize * 1.65f).sp,
            ),
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(max = 330.dp),
        )
    }
}

@Composable
internal fun ChoiceStep(
    question: String,
    helper: String?,
    reactionKey: Int,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    fillAvailableHeight: Boolean = false,
    scrollable: Boolean = true,
    liGuide: Boolean = false,
    choices: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .then(if (scrollable) Modifier.verticalScroll(rememberScrollState()) else Modifier),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(
                    start = layoutSpec.guideHorizontalPadding.dp,
                    end = layoutSpec.guideHorizontalPadding.dp,
                    top = layoutSpec.guideTopPadding.dp,
                    bottom = layoutSpec.guideBottomPadding.dp,
                ),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                Modifier.size(
                    layoutSpec.guidePandaWidth.dp,
                    layoutSpec.guidePandaHeight.dp,
                ),
                contentAlignment = Alignment.Center,
            ) {
                OnboardingPandaMascot(
                    reactionKey = reactionKey,
                    motionEnabled = motionEnabled,
                    modifier = Modifier.fillMaxSize(),
                )
            }
            Spacer(Modifier.width(layoutSpec.guideGap.dp))
            Box(Modifier.weight(1f)) {
                SpeechBubble(
                    text = question,
                    centeredTail = false,
                    large = true,
                    largeFontSize = layoutSpec.questionFontSize,
                    compactPadding = layoutSpec.compactWidth,
                    liGuide = liGuide,
                )
            }
        }
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .then(if (fillAvailableHeight) Modifier.weight(1f) else Modifier)
                .padding(
                    start = layoutSpec.horizontalPadding.dp,
                    end = layoutSpec.horizontalPadding.dp,
                    bottom = if (fillAvailableHeight) 0.dp else 16.dp,
                ),
        ) {
            helper?.takeIf(String::isNotBlank)?.let {
                Text(
                    it,
                    color = PompColors.InkSecondary,
                    fontSize = 13.sp,
                    lineHeight = 20.sp,
                    modifier = Modifier.padding(bottom = 17.dp),
                )
            }
            choices()
        }
    }
}

@Composable
private fun CourseVersionChoiceStep(
    copy: OnboardingCopy,
    state: OnboardingUiState,
    reactionKey: Int,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    onTrackSelected: (String) -> Unit,
) {
    ChoiceStep(
        question = copy.askVersion,
        helper = null,
        reactionKey = reactionKey,
        motionEnabled = motionEnabled,
        layoutSpec = layoutSpec,
        fillAvailableHeight = true,
        scrollable = false,
    ) {
        val isHsk30 = state.hsk30Enabled && state.selectedTrack == "hsk30"
        BoxWithConstraints(
            modifier = Modifier.fillMaxWidth().weight(1f),
            contentAlignment = Alignment.TopCenter,
        ) {
            Image(
                painter = painterResource(
                    if (isHsk30) R.drawable.hsk30_course_books else R.drawable.hsk20_course_books,
                ),
                contentDescription = if (isHsk30) copy.hsk30BooksDescription else copy.hsk20BooksDescription,
                contentScale = ContentScale.Fit,
                colorFilter = ColorFilter.tint(PompColors.Paper, BlendMode.Multiply),
                modifier = Modifier
                    .widthIn(max = 360.dp)
                    .heightIn(max = maxHeight)
                    .aspectRatio(4f / 3f),
            )
        }
        Spacer(Modifier.height(8.dp))
        CourseVersionSwitch(
            copy = copy,
            state = state,
            enabled = !state.submitting,
            onSelected = onTrackSelected,
        )
    }
}

@Composable
internal fun SpeechBubble(
    text: String,
    centeredTail: Boolean,
    large: Boolean,
    largeFontSize: Int = 21,
    compactPadding: Boolean = false,
    liGuide: Boolean = false,
) {
    Box {
        Surface(
            color = PompColors.PaperRaised,
            shape = RoundedCornerShape(if (large) 18.dp else 16.dp),
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.zIndex(1f),
        ) {
            Text(
                text,
                color = PompColors.Ink,
                fontSize = if (large && !liGuide) largeFontSize.sp else 17.sp,
                lineHeight = if (large && !liGuide) (largeFontSize * 1.35f).sp else 25.sp,
                letterSpacing = if (large && !liGuide) (-0.35).sp else 0.sp,
                fontWeight = when {
                    liGuide -> FontWeight.Normal
                    large -> FontWeight.SemiBold
                    else -> FontWeight.Medium
                },
                modifier = Modifier.padding(
                    horizontal = if (large) {
                        if (compactPadding) 14.dp else 18.dp
                    } else {
                        22.dp
                    },
                    vertical = if (large) {
                        if (compactPadding) 14.dp else 17.dp
                    } else {
                        14.dp
                    },
                ),
            )
        }
        MiniAppBubbleTail(
            centered = centeredTail,
            modifier = Modifier
                .align(if (centeredTail) Alignment.BottomCenter else Alignment.CenterStart)
                .zIndex(0f),
        )
    }
}

@Composable
private fun CourseVersionSwitch(
    copy: OnboardingCopy,
    state: OnboardingUiState,
    enabled: Boolean,
    onSelected: (String) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(13.dp))
            .background(PompColors.Divider)
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        val tracks = listOf("hsk20" to copy.hsk20) +
            if (state.hsk30Enabled) listOf("hsk30" to copy.hsk30) else emptyList()
        tracks.forEach { (track, label) ->
            val selected = state.selectedTrack == track || !state.hsk30Enabled
            Surface(
                color = if (selected) PompColors.PaperRaised else Color.Transparent,
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                    .weight(1f)
                    .heightIn(min = 48.dp)
                    .selectable(
                        selected = selected,
                        enabled = enabled && (track != "hsk30" || state.hsk30Enabled),
                        role = Role.RadioButton,
                        onClick = { onSelected(track) },
                    ),
            ) {
                Box(
                    Modifier.fillMaxWidth().heightIn(min = 48.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    val textColor = if (selected) PompColors.CinnabarDark else PompColors.InkSecondary
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                label,
                                color = textColor,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                                lineHeight = 14.sp,
                            )
                        }
                        if (
                            BuildConfig.EXTERNAL_CHECKOUT_ENABLED &&
                            track == "hsk30" &&
                            !state.hsk30Allowed &&
                            state.hsk30PaymentEnabled &&
                            state.hsk30PriceTjs > 0 &&
                            state.hsk30PriceDisplay.isNotBlank()
                        ) {
                            Text(
                                state.hsk30PriceDisplay,
                                color = textColor.copy(alpha = 0.78f),
                                fontSize = 10.sp,
                                fontWeight = FontWeight.SemiBold,
                                lineHeight = 11.sp,
                            )
                        }
                    }
                }
            }
        }
    }
}

/* Replace exact-safe display labels only; HSK and goal option IDs are immutable. */
private val onboardingLevelSubtitleIds = mapOf(
    "hsk1" to R.string.hsk_course_onboarding_level_hsk1_subtitle,
    "hsk2" to R.string.hsk_course_onboarding_level_hsk2_subtitle,
    "hsk3" to R.string.hsk_course_onboarding_level_hsk3_subtitle,
    "hsk4" to R.string.hsk_course_onboarding_level_hsk4_subtitle,
    "nhsk1" to R.string.hsk_course_onboarding_level_nhsk1_subtitle,
    "nhsk2" to R.string.hsk_course_onboarding_level_nhsk2_subtitle,
    "nhsk3" to R.string.hsk_course_onboarding_level_nhsk3_subtitle,
)
private val onboardingGoalTextIds = mapOf(
    "hsk_exam" to Pair(
        R.string.hsk_course_onboarding_goal_hsk_exam_title,
        R.string.hsk_course_onboarding_goal_hsk_exam_subtitle,
    ),
    "daily_communication" to Pair(
        R.string.hsk_course_onboarding_goal_daily_communication_title,
        R.string.hsk_course_onboarding_goal_daily_communication_subtitle,
    ),
    "travel" to Pair(
        R.string.hsk_course_onboarding_goal_travel_title,
        R.string.hsk_course_onboarding_goal_travel_subtitle,
    ),
    "work_china" to Pair(
        R.string.hsk_course_onboarding_goal_work_china_title,
        R.string.hsk_course_onboarding_goal_work_china_subtitle,
    ),
    "study_china" to Pair(
        R.string.hsk_course_onboarding_goal_study_china_title,
        R.string.hsk_course_onboarding_goal_study_china_subtitle,
    ),
)
private fun Context.bundledOnboardingOptions(language: String): Context? = runCatching {
    val config = Configuration(resources.configuration)
    config.setLocale(Locale.forLanguageTag(canonicalLanguage(language)))
    createConfigurationContext(config)
}.getOrNull()

@Composable
private fun LevelChoices(
    language: String,
    copy: OnboardingCopy,
    track: String,
    liveHsk30Levels: List<String>,
    selected: String,
    enabled: Boolean,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    onSelected: (String) -> Unit,
) {
    val lang = canonicalLanguage(language)
    val context = LocalContext.current
    val optionContext = remember(context, language) { context.bundledOnboardingOptions(language) }
    val descriptions = when (lang) {
        "uz" -> listOf("Biroz xitoycha bilaman", "Asosiy suhbat", "Kundalik muloqot", "Erkin muloqot")
        "tg" -> listOf("Каме забони чинӣ медонам", "Муоширати асосӣ", "Муоширати ҳаррӯза", "Муоширати озод")
        else -> listOf("Уже немного знаю китайский", "Базовое общение", "Повседневное общение", "Свободное общение")
    }
    val levels = if (track == "hsk30") {
        val hsk30Descriptions = when (lang) {
            "uz" -> listOf("Yangi standart · 1-daraja", "Yangi standart · 2-daraja", "Yangi standart · 3-daraja")
            "tg" -> listOf("Стандарти нав · сатҳи 1", "Стандарти нав · сатҳи 2", "Стандарти нав · сатҳи 3")
            else -> listOf("Новый стандарт · уровень 1", "Новый стандарт · уровень 2", "Новый стандарт · уровень 3")
        }
        listOf(
            LevelOption("nhsk1", "HSK 1", hsk30Descriptions[0]),
            LevelOption("nhsk2", "HSK 2", hsk30Descriptions[1]),
            LevelOption("nhsk3", "HSK 3", hsk30Descriptions[2]),
        ).filter { it.key in liveHsk30Levels }
    } else {
        listOf(
            LevelOption("beginner", copy.beginner, copy.beginnerSub),
            LevelOption("hsk1", "HSK 1", descriptions[0]),
            LevelOption("hsk2", "HSK 2", descriptions[1]),
            LevelOption("hsk3", "HSK 3", descriptions[2]),
            LevelOption("hsk4", "HSK 4", descriptions[3]),
        )
    }
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        levels.forEachIndexed { index, option ->
            ChoiceCard(
                selected = selected == option.key,
                enabled = enabled,
                motionEnabled = motionEnabled,
                layoutSpec = layoutSpec,
                title = option.title,
                subtitle = onboardingLevelSubtitleIds[option.key]?.let { resourceId ->
                    runCatching { optionContext?.getString(resourceId) }.getOrNull()
                } ?: option.subtitle,
                leading = { LevelBars(active = index) },
                onClick = { onSelected(option.key) },
                badge = null,
            )
        }
    }
}

@Composable
internal fun LevelBars(active: Int) {
    Row(
        modifier = Modifier.width(42.dp).height(30.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.Bottom,
    ) {
        repeat(5) { index ->
            Box(
                Modifier
                    .padding(horizontal = 1.5.dp)
                    .width(5.dp)
                    .height((9 + index * 5).dp)
                    .clip(RoundedCornerShape(3.dp))
                    .background(if (index <= active) PompColors.Cinnabar else PompColors.Divider),
            )
        }
    }
}

@Composable
private fun GoalChoices(
    language: String,
    selected: String,
    enabled: Boolean,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    onSelected: (String) -> Unit,
) {
    val lang = canonicalLanguage(language)
    val context = LocalContext.current
    val optionContext = remember(context, language) { context.bundledOnboardingOptions(language) }
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        goals.forEach { goal ->
            ChoiceCard(
                selected = selected == goal.key,
                enabled = enabled,
                motionEnabled = motionEnabled,
                layoutSpec = layoutSpec,
                title = onboardingGoalTextIds[goal.key]?.first?.let { resourceId ->
                    runCatching { optionContext?.getString(resourceId) }.getOrNull()
                } ?: (goal.titles[lang] ?: goal.titles.getValue("ru")),
                subtitle = onboardingGoalTextIds[goal.key]?.second?.let { resourceId ->
                    runCatching { optionContext?.getString(resourceId) }.getOrNull()
                } ?: (goal.subtitles[lang] ?: goal.subtitles.getValue("ru")),
                leading = {
                    Box(Modifier.size(36.dp), contentAlignment = Alignment.Center) {
                        MiniAppOnboardingIcon(
                            kind = goal.icon,
                            tint = if (selected == goal.key) PompColors.CinnabarDark else PompColors.InkSecondary,
                            size = 25.dp,
                            strokeWidth = 1.6f,
                        )
                    }
                },
                onClick = { onSelected(goal.key) },
            )
        }
    }
}

@Composable
internal fun ChoiceCard(
    selected: Boolean,
    enabled: Boolean,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    title: String,
    subtitle: String,
    leading: (@Composable () -> Unit)?,
    onClick: () -> Unit,
    badge: String? = null,
    minHeight: Dp = 72.dp,
    nativeLi: Boolean = false,
    multiple: Boolean = false,
    aside: String? = null,
    showCheck: Boolean = true,
) {
    val interactionSource = remember { MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    val cardScale by animateFloatAsState(
        targetValue = if (pressed && enabled) 0.99f else 1f,
        animationSpec = tween(durationMillis = if (motionEnabled) 150 else 0),
        label = "onboarding-choice-press",
    )
    val checkScale = remember { Animatable(1f) }
    LaunchedEffect(selected, motionEnabled) {
        if (selected && motionEnabled) {
            checkScale.snapTo(0.65f)
            checkScale.animateTo(
                targetValue = 1f,
                animationSpec = keyframes {
                    durationMillis = 250
                    0.65f at 0
                    1.14f at 162
                    1f at 250
                },
            )
        } else {
            checkScale.snapTo(1f)
        }
    }
    Surface(
        color = if (selected) {
            if (PompColors.IsDark) PompColors.CinnabarSoft else Color(0xFFFFF3EF)
        } else {
            PompColors.PaperRaised
        },
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, if (selected) PompColors.Cinnabar else PompColors.Divider),
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = minHeight)
            .graphicsLayer {
                scaleX = cardScale
                scaleY = cardScale
            }
            .then(if (multiple) Modifier.toggleable(
                value = selected, enabled = enabled, role = Role.Checkbox,
                interactionSource = interactionSource, indication = null,
                onValueChange = { onClick() },
            ) else Modifier.selectable(
                selected = selected,
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled,
                role = Role.RadioButton,
                onClick = onClick,
            )),
    ) {
        Row(
            modifier = Modifier.padding(layoutSpec.cardPadding.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (leading != null) {
                Box(Modifier.size(if (subtitle.isBlank()) 32.dp else 42.dp), contentAlignment = Alignment.Center) { leading() }
                Spacer(Modifier.width(layoutSpec.cardGap.dp))
            }
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        title,
                        color = if (selected) {
                            if (nativeLi) PompColors.CinnabarInk else PompColors.CinnabarDark
                        } else PompColors.Ink,
                        fontSize = 15.sp,
                        lineHeight = 21.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.weight(1f, fill = false),
                    )
                    if (badge != null) {
                        Spacer(Modifier.width(6.dp))
                        NewBadge(badge)
                    }
                }
                if (subtitle.isNotBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Text(subtitle, color = PompColors.InkSecondary, fontSize = if (nativeLi) 14.sp else 12.sp, lineHeight = if (nativeLi) 20.sp else 17.sp)
                }
            }
            if (aside != null) {
                Spacer(Modifier.width(12.dp))
                Text(aside, color = if (selected) PompColors.CinnabarInk else PompColors.InkSecondary,
                    style = MaterialTheme.typography.bodyMedium)
            }
            if (showCheck) {
            Spacer(Modifier.width(if (nativeLi) 12.dp else 10.dp))
            Surface(
                modifier = Modifier
                    .size(20.dp)
                    .graphicsLayer {
                        scaleX = if (selected) checkScale.value else 1f
                        scaleY = if (selected) checkScale.value else 1f
                    },
                shape = if (multiple) RoundedCornerShape(6.dp) else CircleShape,
                color = if (selected) PompColors.Cinnabar else Color.Transparent,
                border = BorderStroke(1.dp, if (selected) PompColors.Cinnabar else PompColors.Divider),
            ) {
                if (selected) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        MiniAppOnboardingIcon(
                            kind = OnboardingIconKind.Check,
                            tint = if (nativeLi && !PompColors.IsDark) PompColors.PaperRaised else PompColors.OnCinnabar,
                            size = 14.dp,
                        )
                    }
                }
            }
            }
        }
    }
}

@Composable
private fun SelectedLevelSummary(copy: OnboardingCopy, level: String, track: String) {
    val title = when (level) {
        "beginner" -> copy.beginner
        "hsk1" -> "HSK 1"
        "hsk2" -> "HSK 2"
        "hsk3" -> "HSK 3"
        "hsk4" -> "HSK 4"
        "nhsk1" -> "HSK 1"
        "nhsk2" -> "HSK 2"
        "nhsk3" -> "HSK 3"
        else -> level.uppercase()
    }
    Row(
        modifier = Modifier.fillMaxWidth().padding(bottom = 17.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        MiniAppOnboardingIcon(
            kind = OnboardingIconKind.Check,
            tint = PompColors.Jade,
            size = 16.dp,
        )
        Spacer(Modifier.width(7.dp))
        Text("${copy.selected}:", color = PompColors.InkSecondary, fontSize = 12.sp, lineHeight = 18.sp)
        Spacer(Modifier.width(4.dp))
        Text(title, color = PompColors.Ink, fontSize = 12.sp, lineHeight = 18.sp)
    }
}

@Composable
private fun NewBadge(label: String) {
    Text(
        label,
        color = PompColors.CinnabarDark,
        fontSize = 8.sp,
        lineHeight = 10.sp,
        fontWeight = FontWeight.Bold,
        modifier = Modifier
            .background(PompColors.Cinnabar.copy(alpha = 0.12f), RoundedCornerShape(5.dp))
            .padding(horizontal = 4.dp, vertical = 1.dp),
    )
}

@Composable
internal fun OnboardingFooter(
    copy: OnboardingCopy,
    state: OnboardingUiState,
    onNext: () -> Unit,
    motionEnabled: Boolean,
    layoutSpec: OnboardingLayoutSpec,
    labelOverride: String? = null,
) {
    val label = when {
        state.submitting -> copy.saving
        state.error -> copy.retry
        state.step == 0 -> copy.start
        state.step < 3 -> copy.continueLabel
        else -> labelOverride ?: copy.firstLesson
    }
    val interactionSource = remember { MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    val pressOffset by animateFloatAsState(
        targetValue = if (pressed && !state.submitting) 2f else 0f,
        animationSpec = tween(durationMillis = if (motionEnabled) 150 else 0),
        label = "onboarding-cta-press",
    )
    val buttonAlpha = if (state.submitting) 0.65f else 1f
    val ctaContent = PompColors.OnCinnabar
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(PompColors.Paper),
    ) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(PompColors.Divider))
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(
                    start = layoutSpec.footerHorizontalPadding.dp,
                    end = layoutSpec.footerHorizontalPadding.dp,
                    top = layoutSpec.footerTopPadding.dp,
                    bottom = layoutSpec.footerBottomPadding.dp,
                ),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (state.step == 0 && copy.welcomeNote.isNotBlank()) {
                Text(
                    copy.welcomeNote,
                    color = PompColors.InkSecondary,
                    fontSize = 12.sp,
                    lineHeight = 18.sp,
                    textAlign = TextAlign.Center,
                )
                Spacer(Modifier.height(12.dp))
            }
            if (state.error) {
                Text(
                    copy.saveError,
                    color = PompColors.FlameInk,
                    fontSize = 13.sp,
                    lineHeight = 19.sp,
                    textAlign = TextAlign.Center,
                )
                Spacer(Modifier.height(12.dp))
            }
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(54.dp),
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(2.dp)
                        .align(Alignment.BottomCenter)
                        .graphicsLayer {
                            translationY = 2.dp.toPx()
                            alpha = buttonAlpha
                        }
                        .background(
                            if (pressed && !state.submitting) Color.Transparent else PompColors.CinnabarDark,
                            RoundedCornerShape(bottomStart = 13.dp, bottomEnd = 13.dp),
                        ),
                )
                Surface(
                    color = PompColors.Cinnabar,
                    shape = RoundedCornerShape(13.dp),
                    shadowElevation = 0.dp,
                    modifier = Modifier
                        .fillMaxSize()
                        .graphicsLayer {
                            translationY = pressOffset.dp.toPx()
                            alpha = buttonAlpha
                        }
                        .clickable(
                            interactionSource = interactionSource,
                            indication = null,
                            enabled = !state.submitting,
                            role = Role.Button,
                            onClick = onNext,
                        ),
                ) {
                    Row(
                        modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.Center,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(label, color = ctaContent, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                        if (!state.submitting && state.step > 0) {
                            Spacer(Modifier.width(10.dp))
                            MiniAppOnboardingIcon(
                                kind = OnboardingIconKind.Arrow,
                                tint = ctaContent,
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun canonicalLanguage(language: String): String = when (language.lowercase()) {
    "uz" -> "uz"
    "tg", "tj" -> "tg"
    else -> "ru"
}
