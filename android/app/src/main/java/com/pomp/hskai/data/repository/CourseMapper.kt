package com.pomp.hskai.data.repository

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseQuestsDto
import com.pomp.hskai.data.api.QuestPersonDto
import com.pomp.hskai.domain.model.CourseFoundation
import com.pomp.hskai.domain.model.CourseHsk30
import com.pomp.hskai.domain.model.CourseHsk30Access
import com.pomp.hskai.domain.model.CourseHsk30Promo
import com.pomp.hskai.domain.model.CourseHsk30NewBadge
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseLessonLimit
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.CourseMilestone
import com.pomp.hskai.domain.model.CourseProgress
import com.pomp.hskai.domain.model.CourseQuests
import com.pomp.hskai.domain.model.CourseStudySetup
import com.pomp.hskai.domain.model.CourseToday
import com.pomp.hskai.domain.model.CourseUnit
import com.pomp.hskai.domain.model.CourseUser
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.LessonStatus
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestDouble
import com.pomp.hskai.domain.model.QuestFriends
import com.pomp.hskai.domain.model.QuestInvite
import com.pomp.hskai.domain.model.QuestMate
import com.pomp.hskai.domain.model.QuestMonth
import com.pomp.hskai.domain.model.QuestPerson
import com.pomp.hskai.domain.model.QuestWeek
import com.pomp.hskai.domain.model.RewardChest
import com.pomp.hskai.domain.model.TodayTask
import com.pomp.hskai.domain.model.TodayTaskAccess

/** Translates the server payload into domain models without re-deciding access. */
object CourseMapper {

    fun toDomain(dto: CourseMapDto): CourseMap {
        val language = AppLanguage.fromBackendCode(dto.user.language)
        return CourseMap(
            level = dto.level,
            units = dto.units.map { unit ->
                CourseUnit(
                    number = unit.number,
                    title = unit.title.forLanguage(language),
                    isLocked = unit.status?.trim()?.lowercase() == "locked",
                    milestone = unit.milestone?.let { milestone ->
                        CourseMilestone(
                            title = milestone.title.forLanguage(language),
                            status = milestone.status,
                        )
                    },
                    lessons = unit.lessons.map { it.toDomain(language) },
                )
            },
            progress = CourseProgress(
                completedLessons = dto.progress.completed,
                xp = dto.progress.xp,
                dailyXp = dto.progress.dailyXp,
                weeklyXp = dto.progress.weeklyXp,
                streak = dto.progress.streak,
                longestStreak = dto.progress.longestStreak,
                league = dto.progress.league,
                weekActivityDates = dto.progress.weekActivityDates,
                localDate = dto.progress.localDate,
                lastActivityDate = dto.progress.lastActivityDate,
                weekStart = dto.progress.weekStart,
                rewardChest = dto.progress.rewardChest?.let { chest ->
                    RewardChest(
                        ready = chest.ready,
                        progress = chest.progress.coerceIn(0, 100),
                        nextXp = chest.nextXp.coerceAtLeast(0),
                    )
                },
                moment = dto.progress.moment,
                recapBadge = dto.progress.recapBadge,
                streakFreezes = dto.progress.streakFreezes,
                streakRepair = dto.progress.streakRepair,
                widgetLooks = dto.progress.widgetLooks,
                widgetSpecial = dto.progress.widgetSpecial,
                recentDays = dto.progress.recentDays,
                streakJourney = dto.progress.streakJourney,
            ),
            user = CourseUser(
                name = dto.user.name,
                initials = dto.user.avatar,
                avatarUrl = dto.user.avatarUrl,
                isPaid = dto.user.isPaid,
                referralCode = dto.user.referralCode,
            ),
            notificationsEnabled = dto.notify.enabled,
            studySetup = dto.studySetup?.let { setup ->
                CourseStudySetup(
                    goal = setup.goal,
                    goalChosen = setup.goalChosen,
                    dailyMinutes = setup.dailyMinutes,
                    preferredFocus = setup.preferredFocus,
                    dailyGoalXp = setup.dailyGoalXp,
                    dailyGoalIsCustom = setup.dailyGoalIsCustom,
                    planSize = setup.planSize,
                    pendingGoal = setup.pendingGoal,
                    pending = setup.pending,
                )
            },
            today = dto.today?.let { today ->
                CourseToday(
                    goalXp = today.goalXp,
                    doneXp = today.doneXp,
                    streak = today.streak,
                    total = today.total,
                    done = today.done,
                    complete = today.complete,
                    tasks = today.tasks.map { task ->
                        TodayTask(
                            type = task.type,
                            ref = task.ref,
                            skill = task.skill,
                            role = task.role,
                            done = task.done,
                            access = when (task.access.trim().lowercase()) {
                                "ad" -> TodayTaskAccess.AD
                                "locked" -> TodayTaskAccess.LOCKED
                                else -> TodayTaskAccess.OPEN
                            },
                            available = task.available,
                        )
                    },
                    level = today.level,
                    localDay = today.localDay,
                )
            },
            quests = dto.quests?.let(::quests),
            foundation = dto.foundation?.let { foundation ->
                CourseFoundation(
                    id = foundation.id,
                    version = foundation.version,
                    required = foundation.required,
                    completed = foundation.completed,
                    status = foundation.status,
                )
            },
            hsk30 = dto.hsk30?.let { hsk30 ->
                CourseHsk30(
                    activeTrack = hsk30.activeTrack,
                    activeLevel = hsk30.activeLevel,
                    savedLevelHsk20 = hsk30.savedLevelHsk20,
                    savedLevelHsk30 = hsk30.savedLevelHsk30,
                    hasSavedHsk30 = hsk30.hasSavedHsk30,
                    access = CourseHsk30Access(
                        featureEnabled = hsk30.access.featureEnabled,
                        paidAccess = hsk30.access.paidAccess,
                        permanentlyUnlocked = hsk30.access.permanentlyUnlocked,
                        paymentPending = hsk30.access.paymentPending,
                        provisionalAccess = hsk30.access.provisionalAccess,
                        paymentRejected = hsk30.access.paymentRejected,
                        allowed = hsk30.access.allowed,
                        reason = hsk30.access.reason,
                    ),
                    liveLevels = hsk30.liveLevels,
                    newBadge = CourseHsk30NewBadge(
                        isNew = hsk30.newBadge.isNew,
                        enabledAt = hsk30.newBadge.enabledAt,
                        newUntil = hsk30.newBadge.newUntil,
                    ),
                    paymentEnabled = hsk30.paymentEnabled,
                    priceTjs = hsk30.priceTjs,
                    priceDisplay = hsk30.priceDisplay,
                    promo = CourseHsk30Promo(
                        eligible = hsk30.promo.eligible,
                        reason = hsk30.promo.reason,
                        recommendedLevel = hsk30.promo.recommendedLevel,
                        shownCount = hsk30.promo.shownCount,
                        maxShows = hsk30.promo.maxShows,
                    ),
                )
            },
            // Passed through untouched: which blocks exist, who sees them and
            // when one comes back are all server decisions.
            hints = dto.hints,
            lessonLimit = dto.lessonLimit?.let { limit ->
                CourseLessonLimit(
                    allowed = limit.allowed,
                    remaining = limit.remaining,
                    limitText = limit.limitText?.takeIf { it.isNotBlank() },
                    resetAt = limit.resetAt?.takeIf { it.isNotBlank() },
                    offer = limit.offer,
                    icon = limit.icon,
                    limit = limit.limit,
                )
            },
            botUsername = dto.botUsername?.trim()?.removePrefix("@")?.takeIf { it.isNotBlank() },
            cardShell = dto.cardShell == 2,
            run = dto.run?.takeIf { dto.cardShell == 2 },
            homePresence = dto.homePresence,
            friends = dto.friends,
            optin = dto.optin,
            proInBrowser = dto.proInBrowser,
        )
    }

    /** A state this build does not know stays locked: it can never be opened by mistake. */
    fun quests(dto: CourseQuestsDto) = CourseQuests(
        localDay = dto.localDay,
        chest = dto.chest?.takeIf { it.day.isNotBlank() && it.chest.isNotBlank() }
            ?.let { QuestChest(day = it.day, kind = it.chest, yesterday = it.yesterday) },
        week = QuestWeek(
            start = dto.week.start,
            goal = dto.week.goal,
            me = dto.week.me,
            panda = dto.week.panda,
            pace = dto.week.pace,
            chest = when (dto.week.chest) {
                "ready" -> QuestChestState.READY
                "opened" -> QuestChestState.OPENED
                else -> QuestChestState.LOCKED
            },
            mate = dto.week.friend?.let { QuestMate(questPerson(it), xp = it.xp, canNudge = it.canNudge) },
            endsAt = dto.week.endsAt,
        ),
        month = QuestMonth(month = dto.month.month, opened = dto.month.opened, goal = dto.month.goal),
        double = when (dto.double?.state) {
            "earn" -> QuestDouble.EARN
            "locked" -> QuestDouble.LOCKED
            "ready" -> QuestDouble.READY
            else -> null
        },
        friends = dto.friends?.let { friends ->
            QuestFriends(
                canOffer = friends.canOffer,
                waiting = friends.waiting?.let(::questPerson),
                invites = friends.invites.map { QuestInvite(questPerson(it), goal = it.goal) },
            )
        },
    )

    fun questPerson(dto: QuestPersonDto) = QuestPerson(
        ref = dto.personRef, name = dto.name, avatarKey = dto.avatarKey, streak = dto.streak, studiedToday = dto.studiedToday)

    private fun CourseLessonDto.toDomain(language: AppLanguage) = CourseLesson(
        order = order,
        sourceLesson = sourceLesson,
        part = part,
        partCount = partCount,
        isCheckpoint = checkpoint,
        status = when (status.trim().lowercase()) {
            "done" -> LessonStatus.DONE
            "current" -> LessonStatus.CURRENT
            else -> LessonStatus.LOCKED
        },
        access = access(),
        hanziPreview = hanzi,
        pinyinPreview = pinyin,
        subtitle = subtitle.forLanguage(language),
    )

    private fun CourseLessonDto.access(): LessonAccess = when {
        completionAllowed -> LessonAccess.Open
        previewHalf -> LessonAccess.HalfPreview
        lockedPremium -> LessonAccess.PremiumLocked
        else -> LessonAccess.NotReached
    }
}
