package com.pomp.hskai.feature.practice

import com.pomp.hskai.widget.AndroidWidgetEvent

/**
 * Quests hub, Stage 1: a Practice section was opened, and from where.
 *
 * The keys are the server's (`app/services/practice_section_opens.py`). An
 * opening is not a start or a result; a second tap, a step back, an offline
 * tool or the HSK 3.0 lock is not an opening. The Mini App and the PWA record
 * the same moments in `course-v3.html`.
 */
enum class PracticeSection(val key: String) {
    HUB("hub"),
    DICTIONARY("dictionary"),
    PHRASES("phrases"),
    RECOGNITION("recognition"),
    PRONUNCIATION("pronunciation"),
    TESTS("tests"),
    MISTAKES("mistakes"),
    VOICE("voice"),
    // Not Practice, but the same question: who opens Quests and Friends at all.
    QUESTS("quests"),
    FRIENDS("friends"),
}

enum class PracticeEntry(val key: String) {
    TAB("tab"),
    HUB("hub"),
    COURSE("course"),
    PROFILE("profile"),
    LINK("link"),
    OTHER("other"),
}

const val PRACTICE_OPEN_EVENT = "practice_section_opened"

fun practiceOpenEvent(section: PracticeSection, entry: PracticeEntry): AndroidWidgetEvent =
    AndroidWidgetEvent(PRACTICE_OPEN_EVENT, section = section.key, entry = entry.key)

internal val DrillMode.section: PracticeSection
    get() = when (this) {
        DrillMode.RECOGNITION -> PracticeSection.RECOGNITION
        DrillMode.PRONUNCIATION -> PracticeSection.PRONUNCIATION
    }
