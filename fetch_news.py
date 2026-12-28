import os, json, time, calendar, re, hashlib, concurrent.futures
import feedparser, requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta

HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache"
}

SYRIA_RE = re.compile(r"سوريا|سوري|دمشق|حلب|حمص|حماة|اللاذقية|طرطوس|إدلب|درعا|السويداء|دير الزور|الحسكة|الرقة|القنيطرة|تدمر|منبج|عفرين|الليرة السورية|سانا")

# كلمات التصنيف الرياضي الصريحة (لتحويل أي خبر رياضي من مصدر سياسي إلى رياضة)
SPORT_KEYWORDS_RE = re.compile(
    r"كرة القدم|الدوري الإنجليزي|الدوري الإسباني|الدوري الإيطالي|الدوري الألماني|الدوري الفرنسي|"
    r"دوري أبطال أوروبا|الدوري السعودي|دوري روشن|الدوري السوري|كأس العالم|كأس أمم|المنتخب|"
    r"ريال مدريد|برشلونة|ليفربول|مانشستر|أرسنال|تشيلسي|بايرن ميونخ|باريس سان جيرمان|يوفنتوس|إنتر ميلان|ميلان|"
    r"الهلال|النصر|الاتحاد|الأهلي|محمد صلاح|كريستيانو رونالدو|ميسي|مبابي|هالاند|فينيسيوس|بيلينغهام|"
    r"فورمولا\s*1|formula\s*1|\bf1\b|فيرستابن|هاميلتون|فيراري|مكلارين|ريد بول|"
    r"\bnba\b|كرة السلة|ليكرز|غولدن ستايت|ليبرون|كوري|تنس|tennis|ألكاراز|ديوكوفيتش|سينر|ويمبلدون|رولان غاروس|"
    r"مباراة|مباريات|هدف|أهداف|مدرب|لاعب|ملعب|بطولة|كأس|الميركاتو|انتقالات اللاعبين|ركلة جزاء|تسلل|حكم المباراة",
    re.I
)

# الكلمات ذات الأولوية القصوى داخل قسم الرياضة (كرة القدم + NBA + F1 + تنس)
PRIORITY_SPORT_RE = re.compile(
    r"كرة القدم|دوري|مباراة|مباريات|منتخب|هدف|كأس|ملعب|مدرب|لاعب|بطولة|ميركاتو|انتقالات|"
    r"ريال مدريد|برشلونة|ليفربول|مانشستر|أرسنال|تشيلسي|بايرن|باريس|يوفنتوس|ميلان|إنتر|الهلال|النصر|الاتحاد|الأهلي|"
    r"صلاح|رونالدو|ميسي|مبابي|هالاند|فينيسيوس|football|soccer|premier league|la liga|champions league|serie a|bundesliga|"
    r"فورمولا|formula\s*1|\bf1\b|فيرستابن|هاميلتون|فيراري|مكلارين|لوكلير|نوريس|بياستري|grand prix|"
    r"\bnba\b|كرة السلة|basketball|ليكرز|lakers|warriors|celtics|nuggets|ليبرون|curry|jokic|"
    r"تنس|tennis|atp|wta|ألكاراز|ديوكوفيتش|سينر|ويمبلدون|grand slam",
    re.I
)

FEEDS = [
    ("beIN SPORTS", "https://www.beinsports.com/ar-mena/rss.xml", "رياضة"),
    ("في الجول", "https://www.filgoal.com/rss/News.aspx", "رياضة"),
    ("كووورة", "https://www.kooora.com/rss.aspx", "رياضة"),
    ("يلا كورة", "https://www.yallakora.com/rss/News.aspx", "رياضة"),
    ("العربية رياضة", "https://www.alarabiya.net/sport/rss.xml", "رياضة"),
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "رياضة"),
    ("Autosport F1", "https://www.autosport.com/rss/f1/news/", "رياضة"),
    ("ESPN NBA", "https://www.espn.com/espn/rss/nba/news", "رياضة"),
    ("ATP Tennis", "https://www.atptour.com/en/media/rss-feed/xml-feed", "رياضة"),

    ("تلفزيون سوريا", "https://www.syria.tv/rss", "أخبار سوريا"),
    ("عنب بلدي", "https://www.enabbaladi.net/feed", "أخبار سوريا"),
    ("وكالة سانا", "https://sana.sy/?feed=rss2", "أخبار سوريا"),
    ("سوريا على طول", "https://syriadirect.org/ar/feed/", "أخبار سوريا"),
    ("نورث برس", "https://npasyria.com/feed/", "أخبار سوريا"),
    ("حلب اليوم", "https://halabtodaytv.net/feed", "أخبار سوريا"),

    ("الجزيرة نت", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9", "سياسة"),
    ("الجزيرة عاجل", "https://www.aljazeera.net/xml/rss/all.xml", "سياسة"),
    ("العربية", "https://www.alarabiya.net/tools/mrss", "سياسة"),
    ("سكاي نيوز عربية", "https://www.skynewsarabia.com/rss.xml", "سياسة"),
    ("العربي الجديد", "https://www.alaraby.co.uk/rss", "سياسة"),
    ("الشرق الأوسط", "https://aawsat.com/feed", "سياسة"),
    ("القدس العربي", "https://www.alquds.co.uk/feed/", "سياسة"),

    ("BBC عربي", "https://feeds.bbci.co.uk/arabic/rss.xml", "عالمي"),
    ("فرانس 24", "https://www.france24.com/ar/rss", "عالمي"),
    ("DW عربية", "https://rss.dw.com/rdf/rss-ar-all", "عالمي"),
    ("روسيا اليوم RT", "https://arabic.rt.com/rss/", "عالمي"),
    ("The Guardian", "https://www.theguardian.com/world/rss", "عالمي"),
    ("NY Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "عالمي"),

    ("الشرق بلومبرغ", "https://asharqbusiness.com/rss.xml", "اقتصاد"),
    ("CNBC عربية", "https://www.cnbcarabia.com/rss", "اقتصاد"),
    ("الاقتصادية", "https://www.aleqt.com/rss.xml", "اقتصاد"),
    ("العربية أسواق", "https://www.alarabiya.net/aswaq/rss.xml", "اقتصاد"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "اقتصاد"),
    ("Forbes", "https://www.forbes.com/business/feed/", "اقتصاد"),

    ("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml", "طب وصحة"),
    ("Medical News Today", "https://www.medicalnewstoday.com/rss", "طب وصحة"),
    ("ScienceDaily Health", "https://www.sciencedaily.com/rss/top/health.xml", "طب وصحة"),
    ("WHO News", "https://www.who.int/rss-feeds/news-english.xml", "طب وصحة"),
    ("NIH Health", "https://www.nih.gov/news-events/news-releases/feed.xml", "طب وصحة"),
    ("CNN Health", "http://rss.cnn.com/rss/edition_health.rss", "طب وصحة"),

    ("التقنية بلا حدود", "https://www.unlimit-tech.com/feed/", "تكنولوجيا"),
    ("البوابة التقنية", "https://aitnews.com/feed/", "تكنولوجيا"),
    ("عالم التقنية", "https://www.tech-wd.com/wd/feed/", "تكنولوجيا"),
    ("عرب هاردوير", "https://arabhardware.net/feed", "تكنولوجيا"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", "تكنولوجيا"),
    ("TechCrunch", "https://techcrunch.com/feed/", "تكنولوجيا"),

    ("عربي بوست", "https://arabicpost.net/feed/", "تريندات منوعات"),
    ("سيدتي", "https://www.sayidaty.net/rss.xml", "تريندات منوعات"),
    ("أراجيك", "https://www.arageek.com/feed", "تريندات منوعات"),
    ("رصيف 22", "https://raseef22.net/rss", "تريندات منوعات"),
    ("العربية منوعات", "https://www.alarabiya.net/last-page/rss.xml", "تريندات منوعات"),
    ("BBC Culture", "https://www.bbc.com/culture/feed.rss", "تريندات منوعات"),
]

# الدوريات المعتمدة لجدول مباريات اليوم
LEAGUES_CONFIG = [
    ("UEFA Champions League", "uefa.champions", "🏆 دوري أبطال أوروبا"),
    ("UEFA Europa League", "uefa.europa", "🏆 الدوري الأوروبي"),
    ("Premier League", "eng.1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 الدوري الإنجليزي الممتاز"),
    ("La Liga", "esp.1", "🇪🇸 الدوري الإسباني"),
    ("Serie A", "ita.1", "🇮🇹 الدوري الإيطالي"),
    ("Bundesliga", "ger.1", "🇩🇪 الدوري الألماني"),
    ("Ligue 1", "fra.1", "🇫🇷 الدوري الفرنسي"),
    ("Saudi Pro League", "ksa.1", "🇸🇦 دوري روشن السعودي"),
    ("FIFA World Cup / Int", "fifa.world", "🌍 بطولات دولية وعالمية"),
    ("AFC Champions League", "afc.champions", "🌏 دوري أبطال آسيا"),
    ("CAF Champions League", "caf.champions", "🌍 دوري أبطال أفريقيا"),
]

TEAM_AR = {
    "Real Madrid": "ريال مدريد", "Barcelona": "برشلونة", "Atletico Madrid": "أتلتيكو مدريد",
    "Manchester City": "مانشستر سيتي", "Manchester United": "مانشستر يونايتد",
    "Liverpool": "ليفربول", "Arsenal": "أرسنال", "Chelsea": "تشيلسي", "Tottenham Hotspur": "توتنهام",
    "Newcastle United": "نيوكاسل", "Aston Villa": "أستون فيلا", "West Ham United": "وست هام",
    "Bayern Munich": "بايرن ميونخ", "Borussia Dortmund": "بوروسيا دورتموند", "Bayer Leverkusen": "باير ليفركوزن",
    "Paris Saint-Germain": "باريس سان جيرمان", "Marseille": "مارسيليا", "Monaco": "موناكو", "Lyon": "ليون",
    "Juventus": "يوفنتوس", "Inter Milan": "إنتر ميلان", "Internazionale": "إنتر ميلان",
    "AC Milan": "ميلان", "Napoli": "نابولي", "AS Roma": "روما", "Lazio": "لاتسيو", "Atalanta": "أتالانتا",
    "Al Hilal": "الهلال", "Al Nassr": "النصر", "Al Ittihad": "الاتحاد", "Al Ahli": "الأهلي",
    "Al Shabab": "الشباب", "Al Ettifaq": "الاتفاق", "Al Fateh": "الفتح", "Al Taawoun": "التعاون",
}

def ar_team(name):
    return TEAM_AR.get(name, name)

def update_matches():
    damascus_now = datetime.now(timezone(timedelta(hours=3)))
    date_str = damascus_now.strftime("%Y%m%d")
    matches_by_league = []

    for _, code, ar_name in LEAGUES_CONFIG:
        try:
            url = f"https://espn.com{code}/scoreboard?dates={date_str}"
            r = requests.get(url, headers=HDR, timeout=7)
            if not r.ok:
                continue
            data = r.json()
            events = data.get("events", [])
            if not events:
                continue
            league_games = []
            for ev in events:
                comp = (ev.get("competitions") or [{}])[0]
                competitors = comp.get("competitors") or []
                if len(competitors) < 2:
                    continue
                home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
                h_name = ar_team(home.get("team", {}).get("shortDisplayName") or home.get("team", {}).get("displayName", ""))
                a_name = ar_team(away.get("team", {}).get("shortDisplayName") or away.get("team", {}).get("displayName", ""))
                h_logo = home.get("team", {}).get("logo", "")
                a_logo = away.get("team", {}).get("logo", "")
                h_score = home.get("score", "0")
                a_score = away.get("score", "0")

                status_obj = ev.get("status", {}).get("type", {})
                state = status_obj.get("state", "pre")
                short_detail = status_obj.get("shortDetail", "")

                iso_date = ev.get("date", "")
                time_damascus = ""
                if iso_date:
                    try:
                        dt_utc = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
                        dt_dam = dt_utc.astimezone(timezone(timedelta(hours=3)))
                        time_damascus = dt_dam.strftime("%I:%M %p").replace("AM", "ص").replace("PM", "م")
                    except Exception:
                        pass

                if state == "in":
                    status_ar = f"🔴 مباشر ({short_detail})"
                elif state == "post":
