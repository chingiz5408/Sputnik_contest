from __future__ import annotations

import csv

from django.contrib import admin
from django.http import HttpResponse

from .models import StudentRegistration


@admin.action(description="Tanlanganlarni CSV (Excel) qilib yuklab olish")
def export_as_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    response["Content-Disposition"] = 'attachment; filename="sputnik_participants.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "ID",
            "Ism va familiya",
            "SamCoding akkaunt",
            "Telefon",
            "Yosh",
            "Maktab / O‘quv muassasasi",
            "Telegram ID",
            "Telegram username",
            "Sana",
        ]
    )
    for obj in queryset:
        writer.writerow(
            [
                obj.id,
                obj.full_name,
                obj.samcoding_account,
                obj.phone,
                obj.age,
                obj.school,
                obj.telegram_id or "",
                f"@{obj.tg_username}" if obj.tg_username else "",
                obj.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ]
        )
    return response


@admin.register(StudentRegistration)
class StudentRegistrationAdmin(admin.ModelAdmin):
    list_display = (
        "ticket_code",
        "full_name",
        "samcoding_account",
        "age",
        "tg_username",
        "created_at",
    )
    search_fields = ("full_name", "samcoding_account", "phone", "tg_username", "school")
    list_filter = ("age", "created_at")
    readonly_fields = ("created_at", "updated_at")
    actions = [export_as_csv]
