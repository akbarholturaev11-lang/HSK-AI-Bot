from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CourseAdCreative(Base):
    __tablename__ = "course_ad_creatives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    media_path: Mapped[str] = mapped_column(String(512), nullable=False)
    media_type: Mapped[str] = mapped_column(String(16), default="video", nullable=False)
    media_blob: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True, deferred=True)
    media_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    media_checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    # Reklama tili: "all" (barcha tillar), "uz", "ru", "tj".
    language: Mapped[str] = mapped_column(String(8), default="all", index=True, nullable=False)
    link_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    # Reklama turi: "odiy" (oddiy reklama), "hamkorlik" (hamkorlik uchun),
    # "bot" (boshqa botni reklama qilish), "dars_yakuni" (dars tugagach bepul
    # userga ko'rsatiladigan blok — ostida obuna knopkasi va ixtiyoriy tashqi
    # CTA, mashq bo'limlarida CHIQMAYDI).
    # Turga qarab mini app'da knopka farq qiladi.
    #
    # ESKI QIYMAT: "app" (ilova reklamasi) olib tashlangan. Ilovani endi faqat
    # `desktop_app_promo` reklama qiladi. Bazadagi eski "app" qatorlari
    # `normalize_ad_type` orqali "odiy" ga tushadi — ko'rsatilaveradi, lekin
    # platforma tugmalarisiz.
    ad_type: Mapped[str] = mapped_column(String(16), default="odiy", nullable=False)
    # Reklama QAYERDA chiqadi. Vergul bilan ajratilgan to'plam, chunki bitta
    # reklama ikkala joyda ham bo'lishi mumkin.
    #
    # Ilgari joyni `ad_type` ning O'ZI belgilardi (`dars_yakuni` faqat dars
    # oxirida, qolgani mashqlarda). Endi tur va joy ajratilgan: admin turini
    # bir marta, joyini alohida tanlaydi.
    placements: Mapped[str] = mapped_column(
        String(64), default="screen_center", nullable=False
    )
    # Per-creative 3-leaf platform mask (§6.2.3 / C10):
    # NULL inherits the placement rule (historical behavior); "" is an
    # explicit empty set (never serves); otherwise canonical subset of
    # miniapp,pwa,android. Never reuses retired platform_links.
    target_clients: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True
    )
    # Universal knopka nomi (hamkorlik/bot/dars_yakuni tashqi CTA uchun).
    # Bo'sh bo'lsa — turga mos default nom.
    button_text: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    # "all" reklamalar: bir marta AI bilan tarjima qilingan tj/uz/ru title + CTA.
    # Eski reklamalarda NULL: original matn barcha til uchun fallback.
    localized_copy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    # ESKIRGAN uchta ustun — hech narsani boshqarmaydi, eski qatorlar uchun
    # qoldi. Ularni hech kim yozmaydi ham, o'qimaydi ham:
    #
    # * `skip_after_seconds` — yopish (X) tugmasi vaqti. Server reklamani
    #   berishdan oldin uni joy qoidasidan (`ad_placements_v1`) qo'yadi, ya'ni
    #   bu yerdagi qiymat har doim ustidan yozilardi.
    # * `daily_limit` — rolik bo'yicha kunlik chegara. Na server, na Mini App,
    #   na Android uni tekshirardi; ishlaydigan chegara joy qoidasiniki.
    # * `platform_links` — `app` turidagi platforma tugmalari. Tur olib
    #   tashlandi.
    skip_after_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    daily_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    platform_links: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    created_by_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CourseAdView(Base):
    __tablename__ = "course_ad_views"
    __table_args__ = (
        Index(
            "ix_course_ad_views_user_lesson_placement",
            "user_telegram_id",
            "level",
            "lesson_order",
            "placement",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ad_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("course_ad_creatives.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True, nullable=True)
    level: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    lesson_order: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    placement: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    watched_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    # NXT-019: server-verified platform of the view (miniapp, pwa, android,
    # desktop). NULL for rows written before the split: unknown, never guessed.
    client: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
        nullable=False,
    )
