from __future__ import annotations

import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html

from .models import StudentRegistration

admin.site.site_header = "Sputnik Academy — «Young Coder»"
admin.site.site_title = "Young Coder Admin"
admin.site.index_title = "Contest boshqaruv paneli"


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
        "ticket_badge",
        "full_name",
        "samcoding_account",
        "age",
        "league_badge",
        "tg_username",
        "created_at",
    )
    list_display_links = ("ticket_badge", "full_name")
    search_fields = ("full_name", "samcoding_account", "phone", "tg_username", "school")
    list_filter = ("age", "created_at")
    readonly_fields = ("ticket_code", "created_at", "updated_at")
    actions = [export_as_csv]

    @admin.display(description="Chipta kodi", ordering="id")
    def ticket_badge(self, obj: StudentRegistration) -> str:
        return format_html('<span class="yc-ticket-badge">{}</span>', obj.ticket_code)

    @admin.display(description="Liga")
    def league_badge(self, obj: StudentRegistration) -> str:
        league = "O‘smirlar" if obj.age <= 16 else "Katta yosh"
        return format_html('<span class="yc-league-pill">{}</span>', league)
