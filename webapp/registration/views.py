from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import StudentRegistration
from .telegram_auth import (
    notify_student_ticket,
    notify_telegram_admins,
    sync_to_bot_database,
    verify_telegram_init_data,
)


def _normalize_samcoding(raw: str) -> str:
    value = raw.strip()
    if value.startswith(("http://", "https://")):
        parsed = urlparse(value)
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            value = parts[-1]
    return value.lstrip("@").strip()


def _serialize_student(obj: StudentRegistration) -> dict:
    return {
        "ticket_code": obj.ticket_code,
        "full_name": obj.full_name,
        "samcoding_account": obj.samcoding_account,
        "phone": obj.phone,
        "age": obj.age,
        "school": obj.school,
        "tg_username": obj.tg_username,
        "created_at": obj.created_at.strftime("%d.%m.%Y %H:%M"),
    }


@require_GET
def index(request):
    return render(
        request,
        "registration/index.html",
        {
            "contest_title": settings.CONTEST_TITLE,
        },
    )


@csrf_exempt
@require_POST
def api_me(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Noto‘g‘ri JSON."}, status=400)

    init_data = str(body.get("initData", "")).strip()
    tg_user = verify_telegram_init_data(init_data)
    if not tg_user:
        return JsonResponse({"ok": True, "registered": False, "student": None})

    student = StudentRegistration.objects.filter(telegram_id=tg_user.get("id")).first()
    if not student:
        return JsonResponse({"ok": True, "registered": False, "student": None})

    return JsonResponse(
        {
            "ok": True,
            "registered": True,
            "student": _serialize_student(student),
        }
    )


@csrf_exempt
@require_POST
def api_register(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Noto‘g‘ri so‘rov formati."}, status=400)

    init_data = str(body.get("initData", "")).strip()
    tg_user = verify_telegram_init_data(init_data) if init_data else None
    if init_data and tg_user is None:
        return JsonResponse(
            {"ok": False, "error": "Telegram sessiyasi tasdiqlanmadi. Sahifani qayta oching."},
            status=403,
        )

    full_name = re.sub(r"\s+", " ", str(body.get("full_name", "")).strip())
    samcoding = _normalize_samcoding(str(body.get("samcoding_account", "")))
    phone = re.sub(r"\s+", " ", str(body.get("phone", "")).strip())
    school = re.sub(r"\s+", " ", str(body.get("school", "")).strip())

    try:
        age = int(body.get("age", 0))
    except (TypeError, ValueError):
        age = 0

    if len(full_name) < 3 or len(full_name) > 120 or len(full_name.split(" ")) < 2:
        return JsonResponse(
            {"ok": False, "error": "Ism va familiyangizni to‘liq kiriting (kamida 2 ta so‘z)."},
            status=400,
        )

    if len(samcoding) < 2 or len(samcoding) > 64 or " " in samcoding:
        return JsonResponse(
            {"ok": False, "error": "SamCoding akkaunt (username) noto‘g‘ri kiritildi."},
            status=400,
        )

    if phone:
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 9 or len(digits) > 15:
            return JsonResponse(
                {"ok": False, "error": "Telefon raqamingizni to‘liq kiriting (masalan: +998 90 123-45-67)."},
                status=400,
            )

    if age < 14 or age > 20:
        return JsonResponse(
            {"ok": False, "error": "Tanlovda 14 yoshdan 20 yoshgacha bo‘lgan ishtirokchilar qatnasha oladi."},
            status=400,
        )

    tg_id = tg_user.get("id") if tg_user else None
    tg_username = (tg_user.get("username") or "") if tg_user else ""

    if tg_id is not None:
        student, is_new = StudentRegistration.objects.update_or_create(
            telegram_id=tg_id,
            defaults={
                "tg_username": tg_username,
                "full_name": full_name,
                "samcoding_account": samcoding,
                "phone": phone,
                "age": age,
                "school": school[:160],
            },
        )
    else:
        # Mahalliy brauzer testi uchun (Telegram tashqarisida ochilganda)
        existing = StudentRegistration.objects.filter(
            telegram_id__isnull=True,
            samcoding_account__iexact=samcoding,
        ).first()
        if existing:
            existing.full_name = full_name
            existing.phone = phone
            existing.age = age
            existing.school = school[:160]
            existing.save()
            student, is_new = existing, False
        else:
            student = StudentRegistration.objects.create(
                full_name=full_name,
                samcoding_account=samcoding,
                phone=phone,
                age=age,
                school=school[:160],
            )
            is_new = True

    sync_to_bot_database(tg_id, tg_username, student.full_name, student.samcoding_account)
    total_count = StudentRegistration.objects.count()
    notify_student_ticket(student, is_new=is_new)
    notify_telegram_admins(student, is_new=is_new, total_count=total_count)

    return JsonResponse(
        {
            "ok": True,
            "is_new": is_new,
            "student": _serialize_student(student),
        }
    )
