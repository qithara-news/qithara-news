import html
import json
import os
from datetime import datetime, timezone

SITE_URL = "https://" + "qithara-news.github.io/qithara-news/"
ALLOWED_CATEGORIES = []  # اتركها فارغة لنشر كل الأقسام، أو ضع ["أخبار سوريا", "سياسة"] للفلترة
MAX_ITEMS = 15

def clean_summary(text):
  text = " ".join((text or "").split()).strip()
  if not text:
    return ""
  # البحث عن نهاية أول جملة مكتملة بنقطة (بعد 70 حرفاً على الأقل لضمان جملة مفيدة)
  dot_index = text.find(".", 70)
  if dot_index != -1 and dot_index <= 320:
    return text[: dot_index + 1]
  # إذا لم توجد نقطة ضمن هذا الحد، نبحث عن آخر نقطة متوفرة في النص
  last_dot = text.rfind(".")
  if last_dot != -1:
    return text[: last_dot + 1]
  # إذا كان النص الأصلي قصيراً أصلاً، نعرضه كاملاً دون قص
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
      <link>{SITE_URL}</link>
      <guid isPermaLink="false">{art_id}</guid>
      <description>{description}</description>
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
