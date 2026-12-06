# Digital World

نسخه بازطراحی‌شده پروژه Flask قبلی با حفظ دیتابیس SQLite و قابلیت‌های اصلی.

## ساختار
- `app.py`: بک‌اند Flask و مسیرهای عمومی/مدیریت
- `templates/`: قالب‌های Jinja
- `static/css/style.css`: طراحی نئونی بنفش و آبی با تأکید سبز/زرد فقط در افکت کدنویسی
- `static/js/main.js`: افکت باران کد و پیش‌نمایش رسید پرداخت
- دیتابیس: `instance/webswap.db` (همان نام قبلی برای حفظ داده‌ها)

## اجرای محلی
```bash
pip install -r requirements.txt
python app.py
```

## استقرار روی Render
Build Command:
```bash
pip install -r requirements.txt
```
Start Command:
```bash
gunicorn app:app
```

متغیرهای محیطی پیشنهادی:
- `SECRET_KEY`: یک مقدار تصادفی و محرمانه
- `ADMIN_USERNAME`: نام کاربری مدیر
- `ADMIN_PASSWORD`: رمز مدیر قوی
- `PAYMENT_CARD_NUMBER`: شماره کارت پرداخت
- `PAYMENT_CARD_HOLDER`: نام صاحب کارت

برای ورود مدیر، آدرس `/admin` است. اگر `ADMIN_PASSWORD_HASH` تنظیم شود، بر `ADMIN_PASSWORD` اولویت دارد.

## نکته مهم درباره اطلاعات قبلی
جدول‌های `orders`، `tutorials` و `portfolio` حذف یا بازسازی نمی‌شوند. جدول `announcements` با `CREATE TABLE IF NOT EXISTS` اضافه می‌شود. بنابراین اجرای نسخه جدید روی دیتابیس قبلی، رکوردهای قبلی را پاک نمی‌کند.
