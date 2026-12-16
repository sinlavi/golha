# نمایهٔ گل‌ها (غیررسمی)

فرادادهٔ برنامه‌های گل‌ها از golha.co.uk (پروژهٔ گل‌ها، جین لویسون). صدا، متن شعر، زندگی‌نامه و عکس برداشته نمی‌شود.

## راه‌اندازی
1. یک ریپوی **خصوصی** بسازید و همهٔ فایل‌ها (با پوشهٔ `.github`) را push کنید.
2. Settings → Actions → General → Workflow permissions → Read and write.
3. Actions → crawl → Run workflow. هر اجرا ۳۰۰ صفحه؛ بقیه روزهای بعد ادامه پیدا می‌کند.
4. برای انتشار سایت (بعد از گرفتن اجازه): Settings → Pages → Source: GitHub Actions، و متغیر ریپو `PUBLISH_SITE=true`.

## ساختار
    data/programmes/<series>/<number>-<id>.json
    data/people/<name>.json
    data/index.json
    data/state.json

## اجرای محلی
    pip install -r requirements.txt
    python crawler.py --limit 5
    mkdir -p _site && cp web/index.html _site/ && cp -r data _site/
    python -m http.server -d _site
