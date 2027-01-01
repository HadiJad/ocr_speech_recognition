# TinyASR + خط‌خوان روی Django (نسخهٔ محلی)

پیاده‌سازی محلی و رابط وب [پروژهٔ tinyasr](https://github.com/dkaraush/tinyasr) با **Django** برای رونویسی گفتار،
به‌همراه صفحهٔ **خط‌خوان** برای تشخیص متن چاپی فارسی از تصویر و PDF بر پایهٔ پروژهٔ
[خط‌خوان (Khatkhan)](https://github.com/RezaRoustaei/khatkhan).
همه‌چیز به‌صورت کاملاً محلی (روی CPU همین دستگاه، بدون ارسال داده به اینترنت) انجام می‌شود.

**مخزن پروژه:** <https://github.com/HadiJad/ocr_speech_recognition>

- کتابخانهٔ بومی Rust (`upstream/`) ساخته شده و به‌صورت `libtinyasr.so` در دسترس است.
- چهار مدل گفتار پرکاربرد (`fa`, `en-fa`, `fr-de`, `en-ru-uk`) به‌همراه فایل‌های پایه (Silero VAD، tinypar، tinylid) در `models/` نصب‌اند؛ **بقیهٔ مدل‌های زبانی از صفحهٔ «تنظیمات» (`/settings/`) یا «مدل‌ها»** با یک کلیک دانلود و نصب می‌شوند (کاتالوگ کامل ۳۸ مدل/۷۵ زبان حفظ شده است).
- سورس کامل Khatkhan (کد پایتون، مجوز Apache-2.0) در `khatkhan/` قرار دارد و مدل `khatkhan-k8` (حدود ۲۹ مگابایت، شامل مدل نستعلیق، خوانندهٔ اعداد و فونت‌ها) در `models/khatkhan/` نصب است.
- **ورود اجباری**: همهٔ صفحات و APIها پشت صفحهٔ لاگین‌اند. کاربر پیش‌فرض ادمین `admin` / `admin123` است (پس از اولین ورود رمز را عوض کنید). کاربران جدید را ادمین در پنل `/admin/` می‌سازد.
- **زبان رابط**: فارسی (RTL)، English، Deutsch، Русский — با انتخابگر در هدر و ذخیره در کوکی؛ همراه با **حالت روشن/تاریک** و دکمهٔ خروج از حساب.
- رابط وب پیش‌فرض فارسی و راست‌به‌چپ: رونویسی صوت و ضبط با میکروفون در یک صفحه، تشخیص متن چاپی فارسی از تصویر/PDF با علامت‌گذاری موارد نامطمئن، و صفحهٔ تنظیمات برای نصب زبان دلخواه گفتار.

---

## راه‌اندازی سریع

### نصب روی سرور (VPS) با سرویس systemd و اجرای خودکار پس از ری‌ستارت

```bash
cd /path/to/tinyASR
./install.sh --systemd      # نصب کامل + ساخت سرویس tinyasr.service (نیاز به sudo/root)
# یا بدون systemd:
./install.sh                # یا ./install.sh --no-models / --all-models / --port 8004
```

`install.sh` این کارها را انجام می‌دهد: ساخت `.venv` و نصب وابستگی‌ها، **نصب خودکار پیش‌نیازهای ساخت در صورت نبودن**
(ابزار `uv`، کامپایلر C مثل `gcc`/`build-essential` از طریق apt/dnf/yum/apk و زنجیرهٔ ابزار Rust با `rustup` به‌صورت
کاربرمحلی بدون نیاز به sudo)، ساخت `libtinyasr.so`، مایگریشن دیتابیس، ساخت کاربر ادمین پیش‌فرض (`admin` / `admin123`)،
دانلود مدل‌های پیش‌فرض گفتار و مدل خط‌خوان، ایجاد فایل `.env` (کلید مخفی، هاست/پورت) و در صورت `--systemd` نوشتن
`/etc/systemd/system/tinyasr.service` با `Restart=always` و `systemctl enable --now` تا پس از هر ری‌ستارت
سرور خودکار بالا بیاید.

مدیریت سرویس در پس‌زمینه (PID و لاگ در `data/run/`):

```bash
./start.sh [port] [host]    # اجرا در پس‌زمینه (پیش‌فرض 0.0.0.0:8004)
./stop.sh                   # توقف
./restart.sh                # راه‌اندازی مجدد
./run.sh [port]             # اجرای مستقیم در ترمینال (پیش‌فرض 127.0.0.1:8004)
```

با systemd: `systemctl status|restart|stop tinyasr` و لاگ با `journalctl -u tinyasr -f`.

### اجرای محلی

```bash
cd /home/diha/Desktop/tinyASR
./start.sh 8004 127.0.0.1    # پس‌زمینه
# یا
./run.sh              # روی http://127.0.0.1:8004
./run.sh 9000         # پورت دلخواه
HOST=0.0.0.0 ./run.sh 8004   # در دسترس برای دستگاه‌های دیگر شبکهٔ محلی
```

سپس در مرورگر `http://127.0.0.1:8004` را باز کنید و با `admin` / `admin123` وارد شوید.
صفحهٔ رونویسی گفتار در `/`، صفحهٔ **خط‌خوان (تشخیص متن فارسی)** در `/ocr/`،
**تنظیمات زبان‌های گفتار** در `/settings/`، **مدل‌ها** در `/models/` و **پنل ادمین** در `/admin/` در دسترس است.

> در صورت گم‌شدن/تغییر رمز ادمین: `.venv/bin/python tinyasr_project/manage.py ensure_admin --reset-password`
> (یا با متغیرهای `TINYASR_ADMIN_USER` / `TINYASR_ADMIN_PASSWORD`).

> برای ضبط صدا از میکروفون، مرورگرها فقط روی `localhost` یا `https` اجازهٔ دسترسی می‌دهند؛ `127.0.0.1` یا `localhost` مناسب است.

اگر روی ماشین دیگری می‌خواهید از صفر بسازید (نصب وابستگی‌ها، ساخت کتابخانهٔ بومی، مایگریشن دیتابیس، آماده‌سازی مدل‌ها):

```bash
./scripts/setup.sh
./scripts/build_lib.sh     # فقط ساخت مجدد libtinyasr.so / libtinyasr.a
```

---

## امکانات

| بخش | توضیح |
|---|---|
| **رونویسی فایل** | WAV، MP3، M4A، OGG، OPUS، WEBM، FLAC، AAC، MP4 و … (تبدیل با ffmpeg) |
| **ضبط صدا** | ضبط مستقیم در مرورگر (MediaRecorder) و رونویسی خودکار پس از توقف |
| **تشخیص خودکار زبان** | با `tinylid` + Silero VAD؛ زبان از میان زبان‌های مدل‌های نصب‌شده تشخیص داده و مدل مناسب انتخاب می‌شود |
| **انتخاب مدل/زبان** | ۳۸ مدل رسمی برای ۷۵ زبان؛ فهرست مدل‌های نصب‌شده به‌صورت خودکار از پوشهٔ `models/` خوانده می‌شود |
| **کیفیت/سرعت** | انتخاب `beam` (۱ سریع، ۴ متعادل، ۸ دقیق) |
| **راهنمای متنی (Context biasing)** | عنوان/توضیح/کپشن برای تشخیص بهتر نام‌ها و اصطلاحات خاص |
| **پاراگراف‌بندی** | با `tinypar` برای متن‌های بلند (خط و پاراگراف خودکار) |
| **خروجی‌ها** | متن، کلمات با زمان‌بندی، دانلود TXT و SRT، پخش صوت، صفحهٔ جزئیات |
| **تاریخچه** | ذخیره در SQLite با صفحه‌بندی، جست‌وجو در ادمین، حذف |
| **مدیریت مدل‌ها** | صفحهٔ «مدل‌ها»: وضعیت نصب، دانلود مدل‌های غایب با نوار پیشرفت، یا خط فرمان |
| **API** | `POST /api/transcribe/` و دیگر endpointهای JSON |
| **ورود و کاربران** | صفحهٔ `/login/`، خروج با POST؛ ساخت کاربران توسط ادمین در `/admin/`؛ کاربر پیش‌فرض `admin` / `admin123` |
| **تنظیمات زبان گفتار** | صفحهٔ `/settings/`: جست‌وجو و نصب هر زبان دلخواه (فقط برای رونویسی گفتار، بی‌ربط به OCR) با نوار پیشرفت |
| **زبان رابط و تم** | انتخابگر فارسی/English/Deutsch/Русский در هدر (RTL/LTR خودکار) + کلید روشن/تاریک با ذخیره در مرورگر |
| **پنل ادمین** | `http://127.0.0.1:8004/admin/` (ادمین پیش‌فرض: `admin` / `admin123`) |
| **خط‌خوان (OCR فارسی)** | صفحهٔ `/ocr/`: آپلود عکس/اسکن/PDF و تشخیص متن چاپی فارسی روی CPU (حدود ۱ ثانیه برای هر صفحه) |
| **علامت‌گذاری نامطمئن‌ها** | کلمات/اعداد نامطمئن با `⟦…⟧` (در UI به‌صورت هایلایت زرد) و خطوط نامطمئن با `? ` پیشوند مشخص می‌شوند |
| **PDF چندصفحه‌ای** | انتخاب محدودهٔ صفحات (مثلاً `1-3,5`) و تب جداگانه برای هر صفحه |
| **خروجی Word و متن** | دانلود TXT و DOCX راست‌به‌چپ (چیدمان صفحه‌شده با تصاویر و علامت‌ها) + کپی متن |
| **نستعلیق و شکل چاپی** | خواندن خط نستعلیق با مدل مخصوص (همیشه نامطمئن علامت می‌خورد)؛ گزینهٔ «شکل چاپی ک/گ» همراه صورت پیشنهادی |
| **تاریخچهٔ خط‌خوان** | صفحهٔ `/ocr/history/`: فهرست اسناد، صفحهٔ جزئیات با هایلایت نامطمئن‌ها، تصویر اصلی، حذف |

نمونهٔ نتیجه روی همین دستگاه (CPU: Core i9-9900، ۴ ترد): فارسی ≈ **۱۶ برابر سریع‌تر از زمان واقعی**، انگلیسی ≈ **۲۸ برابر**، با دقت کامل روی نمونه‌های آزمایشی.

---

## ساختار پوشه‌ها

```
tinyASR/
├── install.sh                 # نصب کامل (+ --systemd برای سرویس اجرای خودکار پس از ری‌ستارت)
├── run.sh                     # اجرای سرور Django در ترمینال
├── start.sh / stop.sh / restart.sh  # مدیریت اجرای پس‌زمینه (PID/لاگ در data/run/)
├── .env.example               # نمونهٔ فایل تنظیمات محیطی
├── scripts/
│   ├── setup.sh               # راه‌اندازی کامل از صفر
│   └── build_lib.sh           # ساخت کتابخانهٔ بومی از upstream/
├── requirements.txt           # Django + imageio-ffmpeg
├── .venv/                     # پایتون ۳.۱۲ + جنگو ۶.۱ + ffmpeg (imageio-ffmpeg)
├── upstream/                  # سورس کامل tinyasr (Rust) + Cargo.toml (با cdylib) + مدل‌های .gz
│   ├── src/ include/ web/ ...
│   ├── models/                # فایل‌های فشردهٔ اصلی (*.gz) برای نصب آفلاین
│   └── target/release/libtinyasr.so   # کتابخانهٔ بومی ساخته‌شده
├── models/                    # مدل‌های از حالت فشرده خارج‌شده (مصرف‌شده توسط برنامه)
│   ├── fa.tzf, en-fa.tzf, fr-de.tzf, en-ru-uk.tzf (سایر مدل‌ها از /settings/ دانلود می‌شوند)
│   ├── silero_vad.onnx        # لازم برای همهٔ رونویسی‌ها
│   ├── tinypar.tpar           # پاراگراف‌بندی
│   ├── tinylid.bin            # تشخیص زبان گفتار
│   ├── khatkhan/              # مدل از حالت فشرده خارج‌شدهٔ خط‌خوان (rec, det, numbers, nastaliq, fonts, ...)
│   └── khatkhan-k8.zip        # نسخهٔ فشردهٔ مدل خط‌خوان برای نصب آفلاین
├── khatkhan/                  # سورس vendored پروژهٔ Khatkhan (Apache-2.0، پایتون)
├── data/uploads/              # فایل‌های آپلودی (صوت، تصویر/PDF خط‌خوان، خروجی DOCX)
├── data/khatkhan/work/        # پوشهٔ موقت ساخت خروجی Word (خودکار پاک می‌شود)
└── tinyasr_project/           # پروژهٔ Django
    ├── manage.py
    ├── db.sqlite3
    ├── config/                # settings.py, urls.py, wsgi.py, asgi.py
    ├── ocr/                   # اپ خط‌خوان (OCR)
    │   ├── engine.py          # پوشش Khatkhan: کش Reader، خواندن تصویر/PDF، خطوط علامت‌خورده، ساخت DOCX
    │   ├── models.py          # مدل دیتابیس OcrDocument
    │   ├── views.py / urls.py # صفحات و API خط‌خوان
    │   ├── admin.py
    │   ├── templates/ocr/     # index, detail, history
    │   ├── static/ocr/        # ocr.css, ocr.js
    │   ├── templatetags/      # هایلایت ⟦…⟧ و نمایش درصد اطمینان
    │   ├── management/commands/fetch_khatkhan.py
    │   └── tests.py
    └── asr/
        ├── engine.py          # اتصال ctypes به libtinyasr.so (رونویسی، تشخیص زبان، ffmpeg)
        ├── catalog.py / catalog.json   # کاتالوگ ۳۸ مدل و زبان‌ها/برچسب‌های فارسی
        ├── model_store.py     # دانلود و از حالت فشرده درآوردن مدل‌ها
        ├── models.py          # مدل دیتابیس Transcription
        ├── views.py / urls.py # صفحات و API
        ├── admin.py
        ├── i18n.py / translations.py  # ترجمهٔ رابط (fa/en/de/ru) و context processor
        ├── middleware.py      # محافظت لاگین از همهٔ صفحات و APIها
        ├── templates/asr/     # base, index, history, detail, models, settings, login
        ├── static/asr/        # style.css, app.js, models.js, ui.js, settings.js, فونت وزیرمتن
        ├── templatetags/      # فیلترهای قالب (برچسب زبان، اعداد فارسی، مدت)
        ├── management/commands/  # prepare_models, fetch_model, build_catalog, ensure_admin
        └── tests.py
```

---

## معماری

```
مرورگر (HTML/JS فارسی، ضبط با MediaRecorder)
        │  multipart/form-data
        ▼
Django view: asr.views.api_transcribe
        │
        ├─ ffmpeg (imageio-ffmpeg) ──► PCM 16kHz mono float32 (جریانی، تکه‌های ۱ ثانیه‌ای)
        ├─ tinylid_detect (+ VAD) ───► تشخیص زبان در حالت «خودکار»
        ├─ Engine: cache مدل‌ها (LRU، هر مدل ~۱۲۰ مگابایت RAM) → tinyasr_file_*
        ▼
libtinyasr.so (Rust: TinyASR INT4 Zipformer + Silero VAD + tinypar)
        │  JSON: [{"text","start","end","join"}...]
        ▼
متن + کلمات زمان‌بندی‌شده → ذخیره در SQLite → پاسخ JSON به مرورگر
```

- رونویسی فایل با «پاس دوم full-context» و پنجرهٔ لغزان انجام می‌شود؛ مصرف RAM صوتی ثابت (~۲–۳ مگابایت) حتی برای فایل‌های طولانی.
- هر رونویسی دقیقاً یک زبان دارد (طراحی خود tinyasr)؛ زبان خودکار ابتدا با `tinylid` تشخیص داده می‌شود و سپس مدل مناسبِ همان زبان انتخاب می‌شود.
- هیچ چیزی به اینترنت ارسال نمی‌شود؛ تنها درخواست شبکه‌ای اختیاری، دانلود مدل از GitHub در صفحهٔ «مدل‌ها» یا دستور `fetch_model` است.

---

## API

همهٔ پاسخ‌ها JSON هستند. برای درخواست‌های `POST` از مرورگر باید هدر `X-CSRFToken` (از متا تگ صفحه یا کوکی `csrftoken`) فرستاده شود.

### `GET /api/models/`
فهرست مدل‌ها (با وضعیت نصب)، فایل‌های پایه، زبان‌های قابل‌تشخیص و اطلاعات کتابخانه.

### `POST /api/transcribe/` (multipart/form-data)

| فیلد | توضیح |
|---|---|
| `audio` | فایل صوتی (الزامی) |
| `model` | شناسهٔ مدل مثل `fa`، `en-fa` یا `auto` (تشخیص خودکار) |
| `language` | کد زبان مثل `fa`، `en`، `zh-Hans` یا `auto` |
| `beam` | ۱ تا ۱۲ (پیش‌فرض ۴) |
| `context_title`, `context_description`, `context_caption` | اختیاری — راهنمای متنی |

نمونه با curl:

```bash
# 1) گرفتن کوکی و توکن CSRF
curl -s -c cj.txt http://127.0.0.1:8004/ -o index.html
TOKEN=$(grep -o 'csrf-token" content="[^"]*' index.html | sed 's/.*content="//')

# 2) رونویسی با تشخیص خودکار زبان و مدل
curl -s -b cj.txt -H "X-CSRFToken: $TOKEN" -H "Referer: http://127.0.0.1:8004/" \
  -F "audio=@sample.mp3" -F model=auto -F language=auto -F beam=4 \
  http://127.0.0.1:8004/api/transcribe/ | python3 -m json.tool
```

پاسخ موفق:

```json
{
  "ok": true,
  "id": 1,
  "text": "سلام، این یک آزمایش ...",
  "words": [{"text": "سلام،", "start": 0.12, "end": 0.6}, ...],
  "duration": 7.2,
  "processing_time": 0.44,
  "speed": 16.1,
  "model_id": "fa",
  "language": "fa",
  "language_label": "فارسی",
  "detected_language": "fa",
  "language_probability": 0.9655,
  "detail_url": "/t/1/",
  "txt_url": "/api/transcriptions/1/txt/",
  "srt_url": "/api/transcriptions/1/srt/",
  "audio_url": "/media/uploads/2027/01/01/xxxx.mp3"
}
```

### سایر endpointها

| متد و مسیر | کار |
|---|---|
| `GET /api/health/` | سلامت کتابخانهٔ بومی، نسخه، مدل‌های نصب‌شده |
| `GET /api/transcriptions/<id>/` | جزئیات یک رونویسی |
| `DELETE /api/transcriptions/<id>/` | حذف رونویسی و فایل صوتی |
| `GET /api/transcriptions/<id>/txt/` | دانلود متن |
| `GET /api/transcriptions/<id>/srt/` | دانلود زیرنویس SRT |
| `POST /api/models/<id>/download/` | شروع دانلود پس‌زمینهٔ مدل/فایل پایه |
| `GET /api/models/<id>/download/status/` | وضعیت و درصد دانلود |

---

## خط‌خوان (OCR متن چاپی فارسی)

صفحهٔ `/ocr/` تشخیص متن چاپی فارسی را روی CPU انجام می‌دهد: عکس، اسکن یا PDF را می‌گیرد و متن را
با علامت‌گذاری صادقانهٔ موارد نامطمئن برمی‌گرداند. موتور آن [Khatkhan](https://github.com/RezaRoustaei/khatkhan)
است که سورسش در `khatkhan/` قرار دارد و با ONNX Runtime اجرا می‌شود (بدون GPU و بدون اینترنت).

- **ورودی:** PNG، JPG/JPEG، WEBP، BMP، TIFF و PDF (چندصفحه‌ای با محدودهٔ صفحات مثل `1-3,5` یا با ارقام فارسی).
- **خروجی:** متن علامت‌خورده، صفحه‌های جداگانه، دانلود TXT و Word (DOCX راست‌به‌چپ با چیدمان اصلی صفحات و تصاویر).
- **علامت‌ها:** کلمه/عدد نامطمئن با `⟦…⟧` (در رابط وب هایلایت زرد) و خط نامطمئن با `? ` در ابتدای خط.
- **گزینه‌ها:** خواندن خط نستعلیق (`nastaliq`)، نمایش شکل چاپی ک/گ همراه صورت پیشنهادی (`as_printed`) و محدودهٔ صفحات (`pages`).
- **تاریخچه:** اسناد در جدول `OcrDocument` ذخیره می‌شوند؛ صفحهٔ `/ocr/history/` و `/ocr/<id>/` با تب صفحه‌ها، هایلایت نامطمئن‌ها و نمایش تصویر اصلی.

### API خط‌خوان

| متد و مسیر | کار |
|---|---|
| `POST /api/ocr/` (multipart) | تشخیص متن؛ فیلدهای `file` (الزامی)، `nastaliq=1`، `as_printed=1`، `pages=1-3,5` |
| `GET /api/ocr/health/` | آمادگی موتور/مدل، موجودبودن مدل نستعلیق و فونت‌های DOCX |
| `GET /api/ocr/<id>/` | جزئیات سند (صفحه‌ها، خطوط، اطمینان، متن) |
| `DELETE /api/ocr/<id>/` | حذف سند و فایل‌ها |
| `GET /api/ocr/<id>/txt/` | دانلود متن (`text/plain; charset=utf-8`) |
| `GET /api/ocr/<id>/docx/` | ساخت (با کش) و دانلود خروجی Word |

نمونه با curl:

```bash
curl -s -c cj.txt http://127.0.0.1:8004/ocr/ -o ocr.html
TOKEN=$(grep -o 'csrf-token" content="[^"]*' ocr.html | sed 's/.*content="//')
curl -s -b cj.txt -H "X-CSRFToken: $TOKEN" -H "Referer: http://127.0.0.1:8004/ocr/" \
  -F "file=@scan.pdf" -F "pages=1-2" -F "nastaliq=0" -F "as_printed=0" \
  http://127.0.0.1:8004/api/ocr/ | python3 -m json.tool
```

پاسخ موفق همان ساختار پاسخ صوت است به‌اضافهٔ `kind` (`image`/`pdf`)، `pages` (هر صفحه با `lines` که هر خط
`text`، `plain`، `sure`، `conf`، `nastaliq`، `proposed` و `box` دارد)، `page_count`، `processed_pages`،
`unsure_lines` و `unsure_words`؛ آدرس‌های `detail_url`، `txt_url` و `docx_url` هم برگردانده می‌شوند.
خطای موتور (مثلاً PDF خراب یا محدودهٔ نامعتبر) کد `422` با پیام فارسی و `id` سند خطاخورده برمی‌گرداند.

> **نکته:** همین قابلیت‌ها از خط فرمان هم در دسترس‌اند:
> `.venv/bin/khatkhan read scan.png --model models/khatkhan` یا `khatkhan convert scan.pdf out.docx --model models/khatkhan`.

---

## مدیریت مدل‌ها

- **از رابط وب:** صفحهٔ «مدل‌ها» (`/models/`) وضعیت همهٔ مدل‌ها را نشان می‌دهد؛ مدل‌های نصب‌نشده دکمهٔ «دانلود» با نوار پیشرفت دارند (منبع پیش‌فرض: `raw.githubusercontent.com/dkaraush/tinyasr`).
- **از خط فرمان:**

```bash
source .venv/bin/activate
python tinyasr_project/manage.py fetch_model fa en-fa            # دانلود مدل‌های مشخص (+ silero_vad خودکار)
python tinyasr_project/manage.py fetch_model tinylid tinypar     # فایل‌های پایهٔ اختیاری
python tinyasr_project/manage.py fetch_model --all               # همهٔ مدل‌ها
python tinyasr_project/manage.py prepare_models                  # خارج‌کردن *.gz از حالت فشرده (مثلاً از upstream/models)
python tinyasr_project/manage.py build_catalog                   # به‌روزرسانی catalog.json با کدهای دقیق زبان هر مدل
```

- منبع دانلود با متغیر محیطی `TINYASR_MODEL_BASE_URL` قابل تغییر است (مثلاً آینهٔ HuggingFace).
- در حال حاضر همهٔ مدل‌ها در `models/` نصب‌اند و در `upstream/models/*.gz` هم نسخهٔ فشرده برای نصب آفلاین نگه داشته شده است.

### مدل خط‌خوان (Khatkhan)

```bash
.venv/bin/python tinyasr_project/manage.py fetch_khatkhan               # استفاده از khatkhan-k8.zip موجود یا دانلود از GitHub
.venv/bin/python tinyasr_project/manage.py fetch_khatkhan --from khatkhan-k8.zip   # نصب آفلاین از فایل زیپ
.venv/bin/python tinyasr_project/manage.py fetch_khatkhan --force       # خارج‌کردن دوباره از حالت فشرده
```

- مدل در `models/khatkhan/` نصب می‌شود (شناسهٔ انتشار `khatkhan-k8`، نسخهٔ `v1.0.0`، حدود ۲۹ مگابایت).
- اگر مدل نصب نباشد، صفحهٔ `/ocr/` پیام راهنما نشان می‌دهد و بقیهٔ برنامه (رونویسی گفتار) سالم کار می‌کند.
- بستهٔ پایتونی خط‌خوان در `khatkhan/` قرار دارد و با `uv pip install "./khatkhan[convert]"` (در `scripts/setup.sh`) نصب می‌شود.

---

## پیکربندی (متغیرهای محیطی)

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `TINYASR_LIB` | `upstream/target/release/libtinyasr.so` | مسیر کتابخانهٔ بومی |
| `TINYASR_MODELS_DIR` | `models/` | پوشهٔ مدل‌های از حالت فشرده خارج‌شده |
| `TINYASR_THREADS` | `min(4, cpu)` | تعداد تردهای محاسباتی tinyasr |
| `TINYASR_MODEL_CACHE_SIZE` | `2` | تعداد مدل‌های کش‌شده در RAM (هر مدل ~۱۲۰ مگابایت) |
| `TINYASR_MAX_UPLOAD_MB` | `300` | سقف حجم فایل ورودی |
| `TINYASR_MAX_DURATION_SECONDS` | `0` (نامحدود) | سقف مدت‌زمان رونویسی هر فایل |
| `TINYASR_MODEL_BASE_URL` | GitHub raw | منبع دانلود مدل‌ها |
| `FFMPEG_BIN` | تشخیص خودکار (PATH یا imageio-ffmpeg) | مسیر ffmpeg |
| `TINYASR_MEDIA_ROOT` | `data/uploads` | محل ذخیرهٔ فایل‌های آپلودی |
| `KHATKHAN_MODELS_DIR` | `models/khatkhan` | پوشهٔ مدل خط‌خوان (rec, det, numbers, nastaliq, fonts) |
| `KHATKHAN_DATA` | `data/khatkhan` | پوشهٔ دادهٔ Khatkhan (محل پوشهٔ موقت `work/` ساخت DOCX و مدل پیش‌فرض CLI) |
| `KHATKHAN_THREADS` | `min(4, cpu)` | تعداد تردهای ONNX Runtime برای خط‌خوان |
| `KHATKHAN_MODEL_CACHE_SIZE` | `2` | تعداد Readerهای کش‌شده در RAM (عادی/نستعلیق) |
| `KHATKHAN_MAX_UPLOAD_MB` | `100` | سقف حجم فایل ورودی خط‌خوان |
| `KHATKHAN_MAX_PAGES` | `40` | سقف تعداد صفحات پردازش‌شده در هر درخواست |
| `KHATKHAN_RELEASE_URL` | نشانی انتشار `khatkhan-k8.zip` در GitHub | منبع دانلود مدل خط‌خوان در `fetch_khatkhan` |
| `DJANGO_DEBUG` | `1` | حالت دیباگ جنگو |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_TIME_ZONE` | مقادیر توسعه | تنظیمات جنگو |

---

## ابزارهای نصب‌شده روی این دستگاه

این پروژه روی محیطی نصب شد که در ابتدا نه pip، نه Rust و نه کامپایلر C نداشت؛ ابزارها به‌صورت محلی (بدون sudo) نصب شدند:

| ابزار | محل | نقش |
|---|---|---|
| **uv 0.14** + Python 3.12 | `~/.local/bin/uv`, `.venv/` | مدیریت محیط پایتون و بسته‌ها (Django 6.1.4، imageio-ffmpeg) |
| **Rust 1.101** (rustup) | `~/.cargo/bin/` | ساخت `libtinyasr.so` / `libtinyasr.a` |
| **Zig 0.17** (لینکر) | `~/.local/zig/` و اسکریپت `~/.local/bin/zigcc` | لینک کردن کتابخانهٔ مشترک به‌جای gcc |
| **ffmpeg 9.0.2** | داخل بستهٔ `imageio-ffmpeg` در `.venv` | رمزگشایی همهٔ فرمت‌های صوتی |
| **ONNX Runtime 1.32** + OpenCV (headless) | بسته‌های `.venv` | اجرای مدل‌های خط‌خوان روی CPU؛ بدون نیاز به GPU |
| **Khatkhan 1.0.0** | سورس در `khatkhan/`، نصب در `.venv` | موتور تشخیص متن چاپی فارسی (Apache-2.0) |

بازسازی کتابخانهٔ بومی:

```bash
./scripts/build_lib.sh
# خروجی: upstream/target/release/libtinyasr.so و libtinyasr.a
# تغییر نسبت به بالا دست: افزودن "cdylib" به crate-type در upstream/Cargo.toml برای بارگذاری با ctypes
```

---

## تست‌ها

```bash
.venv/bin/python tinyasr_project/manage.py test asr ocr
# تست یکپارچهٔ اختیاری با یک نمونهٔ صوتی واقعی:
TINYASR_TEST_SAMPLE=/path/to/speech.mp3 .venv/bin/python tinyasr_project/manage.py test asr.tests.NativeIntegrationTests
# تست یکپارچهٔ اختیاری خط‌خوان با یک تصویر/PDF فارسی واقعی (نیاز به مدل نصب‌شده):
KHATKHAN_TEST_SAMPLE=/path/to/scan.png .venv/bin/python tinyasr_project/manage.py test ocr.tests.KhatkhanIntegrationTests
```

---

## نکات و عیب‌یابی

- **دسترسی میکروفون:** فقط روی `http://localhost` / `http://127.0.0.1` یا HTTPS کار می‌کند. اگر مرورگر اجازه نداد، از تنظیمات سایت اجازهٔ Microphone را بدهید یا فایل صوتی آپلود کنید.
- **مدل نصب نشده / زبان پشتیبانی‌نشده:** مدل موردنظر را از صفحهٔ «مدل‌ها» دانلود کنید؛ هر مدل فقط زبان‌های خودش را می‌پذیرد (فهرست زبان‌ها زیر هر مدل در همان صفحه).
- **تشخیص خودکار زبان کار نمی‌کند:** فایل‌های `tinylid.bin` و `silero_vad.onnx` باید در `models/` باشند (هستند). اگر گفتار در فایل نباشد (سکوت/موسیقی) پیام مناسب برگردانده می‌شود.
- **RAM:** هر مدل بارگذاری‌شده حدود ۱۲۰ مگابایت RAM می‌گیرد؛ به‌صورت پیش‌فرض حداکثر ۲ مدل کش می‌شود (`TINYASR_MODEL_CACHE_SIZE`).
- **فایل‌های خیلی طولانی:** رونویسی جریانی است و RAM صوتی ثابت می‌ماند؛ زمان پردازش ≈ مدت صوت ÷ سرعت (روی این CPU حدود ۱۵–۳۰ برابر سریع‌تر از زمان واقعی).
- **ورود / رمز ادمین:** کاربر پیش‌فرض `admin` / `admin123` است (از migration 0002 و `manage.py ensure_admin`). برای تغییر رمز: `.venv/bin/python tinyasr_project/manage.py ensure_admin --reset-password --password 'رمزجدید'` یا از `/admin/` اقدام کنید. کاربران دیگر را ادمین در `/admin/` می‌سازد.
- **نبودن Rust یا gcc هنگام نصب:** `install.sh` و `scripts/build_lib.sh` خودشان Rust را با rustup در `~/.cargo` و کامپایلر C را (در صورت دسترسی root/sudo و وجود apt/dnf/yum/apk) نصب می‌کنند؛ اجرای دستی `source $HOME/.cargo/env` فقط وقتی لازم است که بخواهید `cargo` را مستقیم در ترمینال صدا بزنید. اگر بدون root/sudo و بدون gcc هستید، ابتدا `apt-get install -y build-essential` (با root) یا نصب `zig` را انجام دهید.
- **خطای Bad Request (400) / DisallowedHost در مرورگر روی VPS:** نسخهٔ فعلی `settings.py` همیشه `*` را به `ALLOWED_HOSTS` اضافه می‌کند تا سایت با هر IP یا دامنه‌ای باز شود؛ پس از `git pull` و ری‌استارت سرویس (`systemctl restart tinyasr`)، حتی با `.env` قدیمی هم این خطا برطرف می‌شود.  فایل `.env` قدیمی فقط `localhost` و `127.0.0.1` را در `DJANGO_ALLOWED_HOSTS` داشت، در حالی که `DJANGO_DEBUG=0` است؛ با باز کردن سایت از طریق IP یا دامنهٔ سرور این خطا رخ می‌دهد. نسخهٔ جدید `install.sh` هنگام اجرا IPهای سرور، نام میزبان و `*` را خودکار به `.env` اضافه می‌کند. کافی است `git pull` و سپس `./install.sh --no-models` (یا `sudo ./install.sh --systemd --no-models`) را دوباره اجرا کنید و سرویس را ری‌استارت کنید (`systemctl restart tinyasr` یا `./restart.sh`). برای ویرایش دستی، در `.env` مقدار `DJANGO_ALLOWED_HOSTS` را به `localhost,127.0.0.1,[::1],0.0.0.0,<IP-سرور>,*` تغییر دهید.
- **سرویس systemd:** اگر پس از ری‌ستارت بالا نیامد: `systemctl status tinyasr` و `journalctl -u tinyasr -n 50`؛ مسیر پروژه در `/etc/systemd/system/tinyasr.service` (فیلد `WorkingDirectory`) باید همان مسیر واقعی باشد و اگر پروژه را جابه‌جا کردید دوباره `sudo ./install.sh --systemd` را اجرا کنید.
- **زبان رابط:** با انتخابگر زبان در هدر (فارسی / English / Deutsch / Русский) عوض می‌شود و در کوکی ذخیره می‌شود؛ حالت روشن/تاریک هم در `localStorage` مرورگر نگه داشته می‌شود.
- **خارج از حالت DEBUG:** برای استقرار واقعی `DJANGO_DEBUG=0`، `DJANGO_SECRET_KEY` و `DJANGO_ALLOWED_HOSTS` را تنظیم کنید، `collectstatic` بگیرید و فایل‌های `staticfiles/` و `data/uploads/` (media) را با وب‌سرور سرو کنید.
- **بازنشانی کامل:** توقف سرور، حذف `tinyasr_project/db.sqlite3` و `data/uploads/` سپس `manage.py migrate`.
- **خط‌خوان:** اگر پیام «مدل خط‌خوان نصب نیست» دیدید، `manage.py fetch_khatkhan` را اجرا کنید. برای PDFهای اسکن‌شده با کیفیت پایین یا کج، خطوط/کلمات نامطمئن با `⟦…⟧` مشخص می‌شوند؛ متن چاپی را مستقیم و بدون چرخش زیاد اسکن کنید. خطوط نستعلیق همیشه نامطمئن علامت می‌خورند (طبق طراحی Khatkhan). خروجی Word به فونت‌های همراه مدل (`models/khatkhan/fonts/`) نیاز دارد که در بستهٔ `khatkhan-k8` موجودند.

---

## مجوز و اعتبارها

- کد و مدل‌های tinyasr تحت مجوز **Apache License 2.0** هستند (فایل `upstream/LICENSE`). این رابط Django نیز همان مجوز را دنبال می‌کند.
- **خط‌خوان (Khatkhan)** اثر Reza Roustaei، Copyright 2026، تحت مجوز **Apache License 2.0** — سورس آن در `khatkhan/` (فایل‌های `khatkhan/LICENSE` و `khatkhan/NOTICE`) و مدل آن در `models/khatkhan/` قرار دارد.
  طبق `NOTICE` خط‌خوان: مدل بازشناسی آن بر پایهٔ مدل PP-OCRv5 mobile شرکت PaddleOCR تنظیم دقیق شده و از مدل تشخیص متن PP-OCRv6 small استفاده می‌کند (Apache-2.0، Copyright PaddlePaddle Authors)؛ فهرست واژگان و شمارش کلمات همراه مدل از ویکی‌پدیای فارسی (CC BY-SA 4.0) ساخته شده‌اند؛ فونت‌های Vazirmatn و Noto Naskh Arabic همراه مدل با مجوز SIL Open Font License 1.1 هستند.
