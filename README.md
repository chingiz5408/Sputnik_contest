# Sputnik_contest

**Sputnik Academy — «Young Coder» Contest** uchun Telegram ro‘yxatga olish boti (`aiogram 3`, Bot API 10.5) va Telegram ichida ochiladigan Django Mini App (WebApp).

## Imkoniyatlar
- **Telegram Mini App (Django):** `/register/` sahifasida Ism-familiya, SamCoding username va yosh (14–20) kiritish, chipta kodi (`YC-2027-XXXX`) generatsiya qilish va bot orqali chipta yuborish.
- **Telegram HTML Widget (`sendWidget`):** To‘g‘ridan-to‘g‘ri xabar ichida interaktiv forma + eski ilovalar uchun inline tugmali zaxira rejim.
- **Admin paneli va bildirishnomalar:** Django Admin (`/admin/`), CSV (Excel) eksport hamda Telegram guruh/adminlarga tezkor xabar yuborish.

## Ishga tushirish
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# .env fayliga BOT_TOKEN, ADMIN_IDS, LOG_CHAT_ID va WEBAPP_URL ni kiriting

# Django migratsiyalari va server
.\.venv\Scripts\python.exe webapp\manage.py migrate
.\.venv\Scripts\python.exe webapp\manage.py runserver 127.0.0.1:8001

# Telegram bot
.\.venv\Scripts\python.exe bot.py
```
