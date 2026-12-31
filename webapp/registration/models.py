from __future__ import annotations

from django.db import models


class StudentRegistration(models.Model):
    telegram_id = models.BigIntegerField(
        unique=True,
        null=True,
        blank=True,
        verbose_name="Telegram ID",
    )
    tg_username = models.CharField(
        max_length=64,
        blank=True,
        default="",
        verbose_name="Telegram username",
    )
    full_name = models.CharField(
        max_length=120,
        verbose_name="Ism va familiya",
    )
    samcoding_account = models.CharField(
        max_length=64,
        verbose_name="SamCoding akkaunt",
    )
    phone = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name="Telefon raqami",
    )
    age = models.PositiveSmallIntegerField(
        verbose_name="Yosh",
    )
    school = models.CharField(
        max_length=160,
        blank=True,
        default="",
        verbose_name="Maktab / O‘quv muassasasi",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Ro‘yxatdan o‘tgan vaqt",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Yangilangan vaqt",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Ishtirokchi"
        verbose_name_plural = "Ishtirokchilar"

    @property
    def ticket_code(self) -> str:
        return f"YC-2027-{self.id or 0:04d}"

    def __str__(self) -> str:
        return f"{self.ticket_code} — {self.full_name} ({self.samcoding_account})"
