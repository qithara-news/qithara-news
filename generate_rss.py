import html
import json
import os
from datetime import datetime, timezone

SITE_URL = "https://" + "qithara-news.github.io/qithara-news/"
LOGO_URL = SITE_URL + "Logo.png"  # تأكد أن اسم ملف الشعار في مستودعك هو logo.png أو عدّله
ALLOWED_CATEGORIES = []
MAX_ITEMS = 15

def clean_summary(text):
  text = " ".join((text or "").split()).strip()
  if not text:
    return ""
  dot_index = text.find(".", 70)
  if dot_index != -1 and dot_index <= 320:
    return text[: dot_index + 1]
  last_dot = text.rfind(".")
  if last_dot != -1:
    return text[: last_dot + 1]
  return text

def build_rss():
  if not os.path.exists("news.json"):
    return

  with open("news.json", "r", encoding="utf-8") as f:
    articles = json.load(f)

  items_xml = []
  count = 0

  for art in articles:
    if count >= MAX_ITEMS:
      break

    category = (art.get("category") or "").strip()
    if ALLOWED_CATEGORIES and category not in ALLOWED_CATEGORIES:
      continue

    title = html.escape((art.get("title") or "").strip())
    short_summary = html.escape(clean_summary(art.get("summary")))
    source = html.escape((art.get("source") or "قيثارة نيوز").strip())
    art_id = html.escape(str(art.get("id") or art.get("url") or title))

    # جلب صورة الخبر إن وُجدت، وإلا استخدام شعار الموقع
    raw_img = (
        art.get("image") or art.get("img") or art.get("image_url") or ""
    ).strip()
    if raw_img and raw_img.startswith("http"):
      img_url = html.escape(raw_img)
    else:
      img_url = html.escape(LOGO_URL)

    parts = []
    if short_summary:
      parts.append(short_summary)
    parts.append(f"📌 المصدر: {source}")
    parts.append(
        "🔗 لمتابعة التفاصيل وقراءة الخبر كاملاً، تفضل بزيارة موقع «قيثارة"
        " نيوز» أدناه 👇"
    )

    description = "\n\n".join(parts)

    item = f"""    <item>
      <title>{title}</title>
      <link>{SITE_URL}?id={art_id}</link>
      <guid isPermaLink="false">{art_id}</guid>
      <description>{description}</description>
      <enclosure url="{img_url}" type="image/jpeg" />
    </item>"""
    items_xml.append(item)
    count += 1

  now_rfc = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
  rss_content = f"""<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0">
  <channel>
    <title>قيثارة نيوز - Qithara News</title>
    <link>{SITE_URL}</link>
    <description>أحدث الأخبار المختارة من موقع قيثارة نيوز</description>
    <lastBuildDate>{now_rfc}</lastBuildDate>
{chr(10).join(items_xml)}
  </channel>
</rss>"""

  with open("feed.xml", "w", encoding="utf-8") as f:
    f.write(rss_content)

if __name__ == "__main__":
  build_rss()
