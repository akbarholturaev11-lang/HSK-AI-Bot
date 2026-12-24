package com.pomp.hskai.core.hanzi

/** The marks and spaces a phrase may lose, the same ones as in `pinyin_syllables.py`. */
private val MARKS = Regex("[\\s\u3000，。！？、；：,.?!;:“”\"‘’'（）()《》…—·-]")

/** What was typed or said, without its marks. */
fun phraseCharacters(text: String): String = text.replace(MARKS, "")

fun Char.isHanzi(): Boolean = code in 0x4E00..0x9FFF
