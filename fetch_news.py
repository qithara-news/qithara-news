import os, json, time, calendar, re, hashlib, concurrent.futures
import feedparser, requests
import random
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta

HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache"
}

SYRIA_RE = re.compile(r"سوريا|سوري|دمشق|حلب|حمص|حماة|اللاذقية|طرطوس|إدلب|درعا|السويداء|دير الزور|الحسكة|الرقة|القنيطرة|تدمر|منبج|عفرين|الليرة السورية|سانا")

# كلمات رياضية حصرية لا تتداخل أبداً مع السياسة أو الاقتصاد
SPORT_KEYWORDS_RE = re.compile(
    r"كرة القدم|كرة السلة|كرة اليد|كرة الطائرة|الكرة الذهبية|غلوب سوكر|"
    r"الدوري الإنجليزي|الدوري الإسباني|الدوري الإيطالي|الدوري الألماني|الدوري الفرنسي|"
    r"دوري أبطال أوروبا|الدوري الأوروبي|الدوري السعودي|دوري روشن|الدوري السوري|كأس العالم|كأس أمم|كأس الملك|كأس السوبر|"
    r"المنتخب الوطني|منتخب سوريا|منتخب مصر|منتخب المغرب|منتخب الجزائر|منتخب تونس|منتخب السعودية|منتخب الأردن|منتخب العراق|"
    r"ريال مدريد|برشلونة|أتلتيكو مدريد|ليفربول|مانشستر سيتي|مانشستر يونايتد|أرسنال|تشيلسي|توتنهام|"
    r"بايرن ميونخ|بوروسيا دورتموند|باريس سان جيرمان|يوفنتوس|إنتر ميلان|إي سي ميلان|نابولي|روما|"
    r"نادي الهلال|نادي النصر|نادي الاتحاد|نادي الأهلي|أهلي جدة|الاتحاد السعودي|الاتحاد الحلبي|نادي الكرامة|نادي تشرين|نادي الجيش|نادي الوحدة|"
    r"محمد صلاح|كريستيانو رونالدو|ليونيل ميسي|كيليان مبابي|مبابي|هالاند|فينيسيوس|بيلينغهام|لامين يامال|مودريتش|أنشيلوتي|غوارديولا|كلوب|"
    r"فورمولا\s*1|formula\s*1|\bf1\b|فيرستابن|هاميلتون|فيراري|مكلارين|ريد بول|لوكلير|"
    r"\bnba\b|ليكرز|غولدن ستايت|ليبرون جيمس|ستيفن كوري|يوكيتش|"
    r"\batp\b|\bwta\b|تنس|tennis|ألكاراز|ديوكوفيتش|يانيك سينر|ويمبلدون|رولان غاروس|"
    r"مباراة كرة|مباريات اليوم|أهداف المباراة|المدير الفني|مدرب المنتخب|الميركاتو|انتقالات اللاعبين|ركلة جزاء|حكم المباراة|بطاقة حمراء",
    re.I
)

# الكلمات ذات الأولوية القصوى داخل قسم الرياضة (كرة القدم + NBA + F1 + تنس)
PRIORITY_SPORT_RE = re.compile(
    r"كرة القدم|دوري|مباراة|مباريات|منتخب|هدف|كأس|ملعب|مدرب|لاعب|بطولة|ميركاتو|انتقالات|"
    r"ريال مدريد|برشلونة|ليفربول|مانشستر|أرسنال|تشيلسي|بايرن|باريس|يوفنتوس|ميلان|إنتر|الهلال|النصر|الاتحاد|الأهلي|"
    r"صلاح|رونالدو|ميسي|مبابي|هالاند|فينيسيوس|غلوب سوكر|football|soccer|premier league|la liga|champions league|serie a|bundesliga|"
    r"فورمولا|formula\s*1|\bf1\b|فيرستابن|هاميلتون|فيراري|مكلارين|لوكلير|نوريس|بياستري|grand prix|"
    r"\bnba\b|كرة السلة|basketball|ليكرز|lakers|warriors|celtics|nuggets|ليبرون|curry|jokic|"
    r"تنس|tennis|atp|wta|ألكاراز|ديوكوفيتش|سينر|ويمبلدون|grand slam",
    re.I
)

# كلمات دقيقة للأقسام الأخرى (تُستخدم فقط لإعادة تصنيف الأخبار القادمة من قنوات عامة)
TECH_RE = re.compile(r"الذكاء الاصطناعي|روبوت|هواتف ذكية|آيفون|سامسونغ|أبل|غوغل|مايكروسوفت|ميتا|إيلون ماسك|هجوم سيبراني|اختراق إلكتروني|برمجيات|رقائق إلكترونية|تطبيق واتساب|تطبيق تيليغرام", re.I)
ECON_RE = re.compile(r"سعر الذهب|أسعار الذهب|سعر الدولار|أسعار النفط|أوبك|البورصة|الأسهم|التضخم|الفائدة|البنك المركزي|صندوق النقد|الناتج المحلي|العملات الرقمية|بيتكوين", re.I)
HEALTH_RE = re.compile(r"دراسة طبية|منظمة الصحة العالمية|سرطان|السكري|ضغط الدم|لقاح|فيروس|علاج جديد|أعراض مرض|الوقاية من|التغذية الصحية|صحة القلب|الزهايمر", re.I)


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

def fetch_day_matches(target_dt):
    date_str = target_dt.strftime("%Y%m%d")
    leagues_out = []

    for _, code, ar_name in LEAGUES_CONFIG:
        try:
            url = "https://site.api." + "espn" + f".com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={date_str}"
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
                h_score = str(home.get("score", "0"))
                a_score = str(away.get("score", "0"))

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
                    status_ar = "انتهت"
                else:
                    status_ar = f"⏰ {time_damascus}" if time_damascus else "مجدولة"

                league_games.append({
                    "home": h_name,
                    "away": a_name,
                    "homeLogo": h_logo,
                    "awayLogo": a_logo,
                    "homeScore": h_score,
                    "awayScore": a_score,
                    "state": state,
                    "statusText": status_ar,
                    "timeDamascus": time_damascus
                })

            if league_games:
                leagues_out.append({
                    "league": ar_name,
                    "matches": league_games
                })
        except Exception as e:
            print(f"Matches error ({code}):", e)

    return leagues_out

def update_matches():
    damascus_now = datetime.now(timezone(timedelta(hours=3)))
    yesterday_dt = damascus_now - timedelta(days=1)
    tomorrow_dt = damascus_now + timedelta(days=1)

    yesterday_leagues = fetch_day_matches(yesterday_dt)
    today_leagues = fetch_day_matches(damascus_now)
    tomorrow_leagues = fetch_day_matches(tomorrow_dt)

    # جلب مباريات الدوري السوري الممتاز لليوم إن وجدت
    try:
        r_sy = requests.get("https://kooora.com", headers=HDR, timeout=7)
        if r_sy.ok:
            txt = BeautifulSoup(r_sy.text, "html.parser").get_text(" ", strip=True)
            sy_clubs = ["الكرامة", "الاتحاد", "تشرين", "حطين", "الوحدة", "الجيش", "الفتوة", "جبلة", "الطليعة", "الوثبة", "أهلي حلب", "الساحل", "الشعلة"]
            found_pairs = []
            for i in range(len(sy_clubs)):
                for j in range(len(sy_clubs)):
                    if i != j:
                        pat = re.search(rf"{sy_clubs[i]}\s*[-–vs×]\s*{sy_clubs[j]}", txt)
                        if pat and (sy_clubs[i], sy_clubs[j]) not in found_pairs:
                            found_pairs.append((sy_clubs[i], sy_clubs[j]))
            if found_pairs:
                today_leagues.insert(0, {
                    "league": "🇸🇾 الدوري السوري الممتاز",
                    "matches": [{
                        "home": h, "away": a, "homeLogo": "", "awayLogo": "",
                        "homeScore": "-", "awayScore": "-", "state": "pre",
                        "statusText": "⏰ اليوم", "timeDamascus": ""
                    } for h, a in found_pairs[:8]]
                })
    except Exception:
        pass

    payload = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "yesterday": {"date": yesterday_dt.strftime("%Y-%m-%d"), "leagues": yesterday_leagues},
        "today": {"date": damascus_now.strftime("%Y-%m-%d"), "leagues": today_leagues},
        "tomorrow": {"date": tomorrow_dt.strftime("%Y-%m-%d"), "leagues": tomorrow_leagues}
    }

    json.dump(payload, open("matches.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # حفظ أرشيف يومي دائم للنتائج والمباريات
    os.makedirs("archive", exist_ok=True)
    today_str = damascus_now.strftime("%Y-%m-%d")
    yest_str = yesterday_dt.strftime("%Y-%m-%d")
    json.dump(payload["today"], open(f"archive/matches-{today_str}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if yesterday_leagues:
        json.dump(payload["yesterday"], open(f"archive/matches-{yest_str}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("Updated matches.json and daily match archive")

def fmt_pair(val_str):
    try:
        val = float(val_str.replace(",", ""))
        if val >= 1000:
            new_val = val / 100.0
            old_val = int(round(val))
        else:
            new_val = val
            old_val = int(round(val * 100))
        return f"{new_val:,.2f} جديدة | {old_val:,} قديمة"
    except Exception:
        return f"{val_str} ل.س"

def update_rates():
    rates = {"usd": "غير متاح", "eur": "غير متاح", "gold": "غير متاح"}
    if os.path.exists("rates.json"):
        try:
            rates.update(json.load(open("rates.json", encoding="utf-8")))
        except Exception:
            pass

    usd_found = False
    eur_found = False
    gold_found = False

    try:
        r = requests.get("https://syfatora.com", headers=HDR, timeout=10)
        if r.ok:
            txt = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
            m_usd = re.search(r"(\d[\d,.]*)\s*ل\.س\s*لكل\s*دولار\s*أمريكي", txt)
            if not m_usd:
                m_usd = re.search(r"الدولار\s*الأمريكي\s*=\s*(\d[\d,.]*)\s*ل\.س\s*\(جديدة\)", txt)
            if m_usd:
                rates["usd"] = fmt_pair(m_usd.group(1))
                usd_found = True

            m_eur = re.search(r"اليورو\s*(\d[\d,.]*)\s*ل\.س", txt)
            if m_eur:
                rates["eur"] = fmt_pair(m_eur.group(1))
                eur_found = True
    except Exception as e:
        print("syfatora currency error:", e)

    if not usd_found:
        try:
            r2 = requests.get("https://syfatora.com", headers=HDR, timeout=10)
            if r2.ok:
                txt2 = BeautifulSoup(r2.text, "html.parser").get_text(" ", strip=True)
                m_u2 = re.search(r"1\s*الدولار\s*الأمريكي\s*=\s*(\d[\d,.]*)\s*ل\.س\s*\(جديدة\)", txt2)
                if m_u2:
                    rates["usd"] = fmt_pair(m_u2.group(1))
                    usd_found = True
        except Exception:
            pass

    try:
        rg = requests.get("https://syfatora.com", headers=HDR, timeout=10)
        if rg.ok:
            gtxt = BeautifulSoup(rg.text, "html.parser").get_text(" ", strip=True)
            mg = re.search(r"عيار\s*21[^\d]*(\d[\d,.]+)\s*ل\.س", gtxt)
            if mg:
                rates["gold"] = f"{mg.group(1)} ل.س"
                gold_found = True
    except Exception as e:
        print("syfatora gold error:", e)

    if not (usd_found and eur_found):
        try:
            sp = requests.get("https://sp-today.com", headers=HDR, timeout=10)
            if sp.ok:
                sptxt = BeautifulSoup(sp.text, "html.parser").get_text(" ", strip=True)
                if not usd_found:
                    mu = re.search(r"الدولار\s*الأمريكي[^\d]*(\d[\d,.]+)[^\d]+(\d[\d,.]+)", sptxt)
                    if mu:
                        rates["usd"] = fmt_pair(mu.group(2))
                        usd_found = True
                if not eur_found:
                    me = re.search(r"اليورو[^\d]*(\d[\d,.]+)[^\d]+(\d[\d,.]+)", sptxt)
                    if me:
                        rates["eur"] = fmt_pair(me.group(2))
                        eur_found = True
        except Exception:
            pass

    if not gold_found:
        try:
            spg = requests.get("https://sp-today.com", headers=HDR, timeout=10)
            if spg.ok:
                gtxt = BeautifulSoup(spg.text, "html.parser").get_text(" ", strip=True)
                mg = re.search(r"عيار\s*21[^\d]*(\d{1,3}(?:,\d{3})+)", gtxt)
                if mg:
                    rates["gold"] = f"{mg.group(1)} ل.س"
                    gold_found = True
        except Exception:
            pass

    if not gold_found:
        try:
            pma = requests.get("https://pma.gov.sy", headers=HDR, timeout=10)
            if pma.ok:
                ptxt = BeautifulSoup(pma.text, "html.parser").get_text(" ", strip=True)
                mg = re.search(r"21[^\d]*(\d{1,3}(?:,\d{3})+)", ptxt)
                if mg:
                    rates["gold"] = f"{mg.group(1)} ل.س"
        except Exception:
            pass

    rates["updated"] = datetime.now(timezone.utc).isoformat()
    json.dump(rates, open("rates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Updated rates:", rates)

def translate_ar(text):
    if not text or not re.search(r"[A-Za-zÀ-ÿА-Яа-я]{4,}", text):
        return text

    chunks = [text[i:i+1200] for i in range(0, min(len(text), 3600), 1200)]
    out_parts = []
    g_api = "https://translate." + "googleapis." + "com/translate_a/single"
    m_api = "https://api.mymemory." + "translated.net/get"

    for ch in chunks:
        translated_chunk = None
        for attempt in range(3):
            try:
                time.sleep(0.5)
                res = requests.get(
                    g_api,
                    params={"client": "gtx", "sl": "auto", "tl": "ar", "dt": "t", "q": ch},
                    headers=HDR,
                    timeout=10
                )
                if res.ok:
                    data = res.json()
                    translated_chunk = "".join(part[0] for part in data[0] if part[0])
                    if translated_chunk and translated_chunk.strip() != ch.strip():
                        break
                elif res.status_code == 429:
                    time.sleep(3 * (attempt + 1))
            except Exception:
                time.sleep(1)

        if not translated_chunk or translated_chunk.strip() == ch.strip():
            try:
                mm = requests.get(
                    m_api,
                    params={"q": ch[:490], "langpair": "en|ar"},
                    timeout=10
                ).json()
                t_txt = mm.get("responseData", {}).get("translatedText")
                if t_txt and "MYMEMORY WARNING" not in t_txt.upper():
                    translated_chunk = t_txt
            except Exception:
                pass

        out_parts.append(translated_chunk if translated_chunk else ch)

    return "".join(out_parts)

def get_img(entry):
    if entry.get("media_content"):
        u = entry.media_content[0].get("url", "")
        if u.startswith("http"):
            return u
    if entry.get("media_thumbnail"):
        u = entry.media_thumbnail[0].get("url", "")
        if u.startswith("http"):
            return u
    for lk in entry.get("links", []):
        if str(lk.get("type", "")).startswith("image/") and str(lk.get("href", "")).startswith("http"):
            return lk["href"]
    soup = BeautifulSoup(entry.get("summary", "") + entry.get("description", ""), "html.parser")
    im = soup.find("img")
    if im and im.get("src", "").startswith("http"):
        return im["src"]
    return ""

def fetch_article_page(url, fallback_text):
    if len(fallback_text) >= 600 or not url:
        return fallback_text
    try:
        r = requests.get(url, headers=HDR, timeout=5)
        if not r.ok:
            return fallback_text
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "iframe"]):
            tag.decompose()
        container = soup.find("article") or soup.find("main") or soup.body
        if not container:
            return fallback_text
        paras = []
        for p in container.find_all("p"):
            txt = p.get_text(" ", strip=True)
            if len(txt) > 45 and not re.search(r"(اشترك|تابعنا|حقوق النشر|جميع الحقوق|اقرأ أيضاً|مواضيع ذات صلة|cookies|privacy policy|subscribe)", txt, re.I):
                paras.append(txt)
        sep = chr(10) + chr(10)
        scraped = sep.join(paras[:15]).strip()
        if len(scraped) > len(fallback_text):
            return scraped[:4000]
    except Exception:
        pass
    return fallback_text

def extract_full_text(row):
    parts = []
    sep = chr(10)
    if row.get("content"):
        for c in row.get("content", []):
            val = c.get("value", "")
            if val:
                parts.append(BeautifulSoup(val, "html.parser").get_text(sep, strip=True))
    raw_sum = row.get("summary", row.get("description", ""))
    if raw_sum:
        parts.append(BeautifulSoup(raw_sum, "html.parser").get_text(sep, strip=True))
    best = max(parts, key=len) if parts else ""
    clean = re.sub(r"\n{3,}", sep + sep, best).strip()
    return clean

def smart_classify(title, summary, default_cat):
    combined = f"{title} {summary}"

    # 1. الرياضة الصريحة: الأولوية لها إذا ذُكرت رياضة أو نادٍ أو لاعب صريح
    if SPORT_KEYWORDS_RE.search(combined):
        return "رياضة"

    # 2. إذا كان المصدر أصلاً رياضياً لكن الخبر لا يحمل أي كلمة رياضية (خبر عام من موقع رياضي)
    if default_cat == "رياضة":
        if TECH_RE.search(combined):
            return "تكنولوجيا"
        if HEALTH_RE.search(combined):
            return "طب وصحة"
        if SYRIA_RE.search(combined):
            return "أخبار سوريا"
        return "رياضة"

    # 3. القنوات الإخبارية العامة (الجزيرة، العربية، سكاي نيوز، BBC، RT...) تُوزع بدقة حسب الموضوع
    if default_cat in ("سياسة", "عالمي", "أخبار سوريا"):
        if TECH_RE.search(combined):
            return "تكنولوجيا"
        if ECON_RE.search(combined):
            return "اقتصاد"
        if HEALTH_RE.search(combined):
            return "طب وصحة"
        if SYRIA_RE.search(combined):
            return "أخبار سوريا"

    return default_cat


def grab_feed(item):
    src, url, cat = item
    out = []
    try:
        sep = "&" if "?" in url else "?"
        fresh_url = f"{url}{sep}_t={int(time.time())}"
        resp = requests.get(fresh_url, headers=HDR, timeout=7)
        parsed = feedparser.parse(resp.content)
        if not parsed.entries:
            parsed = feedparser.parse(url)
        entries = list(parsed.entries)
        entries.sort(key=lambda r: calendar.timegm(r.get("published_parsed") or r.get("updated_parsed") or time.gmtime(0)), reverse=True)
        limit = 6 if cat == "رياضة" else (5 if cat == "طب وصحة" else 4)
        other_sports_kept = 0
        for row in entries[:limit + 4]:
            if len(out) >= limit:
                break
            t = row.get("title", "").strip()
            u = row.get("link", "").strip()
            if not t or not u:
                continue
            rss_text = extract_full_text(row)
            short_summary = rss_text.replace(chr(10), " ")[:220]
            st = row.get("published_parsed") or row.get("updated_parsed")
            ep = int(calendar.timegm(st)) if st else int(time.time())
            rc = smart_classify(t, short_summary, cat)

            if rc == "رياضة":
                if not PRIORITY_SPORT_RE.search(t + " " + short_summary):
                    if other_sports_kept >= 1:
                        continue
                    other_sports_kept += 1

            out.append({
                "id": hashlib.md5(u.encode()).hexdigest()[:12],
                "title": t,
                "summary": short_summary,
                "content": rss_text,
                "url": u,
                "image": get_img(row),
                "source": src,
                "category": rc,
                "ts": ep
            })
    except Exception as e:
        print(f"Error in {src}: {e}")
    return out
FALLBACK_CW_BANK = [
    ("دمشق", "أقدم عاصمة مأهولة في التاريخ وعاصمة سوريا"),
    ("تدمر", "لؤلؤة البادية السورية ومملكة زنوبيا"),
    ("اوغاريت", "مملكة أثرية على الساحل السوري اكتُشفت فيها أقدم أبجدية"),
    ("المريخ", "يُعرف بالكوكب الأحمر في مجموعتنا الشمسية"),
    ("المتنبي", "شاعر العرب الأكبر وصاحب الخيل والليل والبيداء"),
    ("المعري", "شاعر وفيلسوف سوري لُقّب برهين المحبسين"),
    ("الخوارزمي", "عالم مسلم مؤسس علم الجبر ومنه اشتُق اسم الخوارزمية"),
    ("الزئبق", "المعدن الوحيد السائل في درجة حرارة الغرفة"),
    ("ايفرست", "أعلى قمة جبلية في العالم ضمن سلسلة الهملايا"),
    ("ماريانا", "أعمق خندق محيطي معروف في القشرة الأرضية"),
    ("البوصلة", "أداة ملاحية لتحديد الاتجاهات الجغرافية الأربعة"),
    ("الاسطرلاب", "آلة فلكية قديمة طورها المسلمون لرصد مواقع النجوم"),
    ("الاندلس", "الاسم التاريخي لشبه الجزيرة الإيبيرية في العصر الإسلامي"),
    ("الشطرنج", "لعبة ذهنية تُعرف بلعبة الملوك وتُلعب على 64 مربعاً"),
    ("نبتون", "أبعد كواكب المجموعة الشمسية عن الشمس"),
    ("قرطبة", "عاصمة الخلافة الأموية في الأندلس"),
    ("البيروني", "عالم موسوعي قاس محيط الأرض بدقة مذهلة قديماً"),
    ("النيتروجين", "الغاز الأكثر وفرة في الغلاف الجوي للأرض بنسبة 78%"),
    ("الماراثون", "سباق جري طويل تبلغ مسافته 42.195 كيلومتراً"),
    ("اثينا", "عاصمة اليونان ومهد الفلسفة والألعاب الأولمبية القديمة"),
    ("القيروان", "أول مدينة إسلامية شُيدت في بلاد المغرب العربي"),
    ("الزهرة", "أشد كواكب المجموعة الشمسية حرارة ويدور عكس اتجاه الأرض"),
    ("انجل", "أعلى شلالات غير متقطعة في العالم وتقع في فنزويلا"),
    ("عطارد", "أقرب الكواكب إلى الشمس وأصغرها حجماً"),
    ("الفرات", "أطول نهر في غرب آسيا وينبع من مرتفعات أرمينيا")
]

def normalize_ar_word(w):
    w = re.sub(r"[^ء-ي]", "", w)
    w = re.sub(r"[أإآ]", "ا", w)
    w = w.replace("ة", "ه").replace("ى", "ي")
    return w

def fetch_wikipedia_clues(target_count=180, excluded_words=None):
    if excluded_words is None:
        excluded_words = set()
    wiki_items = []
    seen_words = set(excluded_words)
    api_url = "https://ar.wikipedia." + "org/w/api.php"
    headers = {"User-Agent": "QitharaNewsBot/1.0 (https://github.io)"}

    for _ in range(10):
        if len(wiki_items) >= target_count:
            break
        try:
            params = {
                "action": "query",
                "format": "json",
                "generator": "random",
                "grnnamespace": 0,
                "grnlimit": 45,
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "exsentences": 2
            }
            res = requests.get(api_url, params=params, headers=headers, timeout=10)
            if not res.ok:
                continue
            pages = res.json().get("query", {}).get("pages", {})
            for page in pages.values():
                raw_title = page.get("title", "").strip()
                extract = page.get("extract", "").strip()

                if "(" in raw_title or ":" in raw_title or any(ch.isdigit() for ch in raw_title):
                    continue
                if " " in raw_title:
                    continue

                nw = normalize_ar_word(raw_title)
                if not (2 <= len(nw) <= 9) or nw in seen_words:
                    continue

                if not extract or len(extract) < 35:
                    continue
                first_sentence = extract.split(".")[0].strip()
                clue_text = re.sub(re.escape(raw_title), "___", first_sentence)
                clue_text = re.sub(r"\([^)]*\)", "", clue_text).strip()
                clue_text = re.sub(r"\s+", " ", clue_text)

                if 28 <= len(clue_text) <= 135 and "قد يشير" not in clue_text and "توضيح" not in clue_text:
                    seen_words.add(nw)
                    wiki_items.append((nw, raw_title, clue_text))
        except Exception:
            pass

    for raw_w, clue in FALLBACK_CW_BANK:
        nw = normalize_ar_word(raw_w)
        if nw not in seen_words:
            seen_words.add(nw)
            wiki_items.append((nw, raw_w, clue))

    return wiki_items

def generate_valid_crossword(size=10, excluded_words=None):
    words_pool = fetch_wikipedia_clues(180, excluded_words)
    best_puzzle = None
    best_score = -999999

    for _ in range(1500):
        grid = [["#" for _ in range(size)] for _ in range(size)]
        placed = []
        pool = words_pool[:]
        random.shuffle(pool)
        long_w = [w for w in pool if len(w[0]) >= 5]
        short_w = [w for w in pool if len(w[0]) < 5]
        pool = long_w + short_w

        first_nw, first_raw, first_clue = pool.pop(0)
        start_r = random.choice([0, 1])
        start_c = (size - len(first_nw)) // 2
        for i, ch in enumerate(first_nw):
            grid[start_r][start_c + i] = ch
        placed.append({"word": first_nw, "dir": "across", "r": start_r, "c": start_c, "clue": first_clue})

        for _pass in range(3):
            for nw, raw_w, clue in pool:
                if len(placed) >= 20:
                    break
                if any(p["word"] == nw for p in placed):
                    continue
                placed_flag = False
                random.shuffle(placed)
                for p in placed:
                    if placed_flag:
                        break
                    new_dir = "down" if p["dir"] == "across" else "across"
                    for i, ch_existing in enumerate(p["word"]):
                        if placed_flag:
                            break
                        er = p["r"] + (i if p["dir"] == "down" else 0)
                        ec = p["c"] + (i if p["dir"] == "across" else 0)

                        for j, ch_new in enumerate(nw):
                            if ch_existing != ch_new:
                                continue
                            nr = er - (j if new_dir == "down" else 0)
                            nc = ec - (j if new_dir == "across" else 0)

                            if nr < 0 or nc < 0:
                                continue
                            if new_dir == "across" and nc + len(nw) > size:
                                continue
                            if new_dir == "down" and nr + len(nw) > size:
                                continue

                            if new_dir == "across":
                                if nc > 0 and grid[nr][nc - 1] != "#":
                                    continue
                                if nc + len(nw) < size and grid[nr][nc + len(nw)] != "#":
                                    continue
                            else:
                                if nr > 0 and grid[nr - 1][nc] != "#":
                                    continue
                                if nr + len(nw) < size and grid[nr + len(nw)][nc] != "#":
                                    continue

                            can_place = True
                            intersections = 0
                            for k, c_char in enumerate(nw):
                                cr = nr + (k if new_dir == "down" else 0)
                                cc = nc + (k if new_dir == "across" else 0)
                                curr = grid[cr][cc]
                                if curr != "#":
                                    if curr != c_char:
                                        can_place = False
                                        break
                                    intersections += 1
                                else:
                                    if new_dir == "across":
                                        if (cr > 0 and grid[cr - 1][cc] != "#") or (cr + 1 < size and grid[cr + 1][cc] != "#"):
                                            can_place = False
                                            break
                                    else:
                                        if (cc > 0 and grid[cr][cc - 1] != "#") or (cc + 1 < size and grid[cr][cc + 1] != "#"):
                                            can_place = False
                                            break

                            if can_place and intersections >= 1:
                                for k, c_char in enumerate(nw):
                                    cr = nr + (k if new_dir == "down" else 0)
                                    cc = nc + (k if new_dir == "across" else 0)
                                    grid[cr][cc] = c_char
                                placed.append({"word": nw, "dir": new_dir, "r": nr, "c": nc, "clue": clue})
                                placed_flag = True
                                break

        black_cells = sum(row.count("#") for row in grid)
        black_ratio = black_cells / (size * size)
        ratio_penalty = abs(black_ratio - 0.225) * 100
        score = (len(placed) * 15) - ratio_penalty

        if score > best_score:
            best_score = score
            best_puzzle = (grid, placed)

        if len(placed) == 20 and 0.20 <= black_ratio <= 0.25:
            break

    grid, placed = best_puzzle
    starts = sorted(list({(p["r"], p["c"]) for p in placed}))
    num_lookup = {pos: idx + 1 for idx, pos in enumerate(starts)}

    clues_out = []
    for p in sorted(placed, key=lambda x: (num_lookup[(x["r"], x["c"])], 0 if x["dir"] == "across" else 1)):
        clues_out.append({
            "num": num_lookup[(p["r"], p["c"])],
            "dir": p["dir"],
            "r": p["r"],
            "c": p["c"],
            "text": p["clue"]
        })

    return {
        "title": "تحدي قيثارة اليومي الشامل",
        "rows": size,
        "cols": size,
        "grid": ["".join(row) for row in grid],
        "clues": clues_out,
        "words": [p["word"] for p in placed]
    }

def update_daily_crossword():
    damascus_now = datetime.now(timezone.utc) + timedelta(hours=3)
    today_str = damascus_now.strftime("%Y-%m-%d")

    existing = {}
    if os.path.exists("crossword.json"):
        try:
                        existing = json.load(open("crossword.json", "r", encoding="utf-8"))
        except Exception:
            existing = {}

    if existing.get("date") == today_str and existing.get("today"):
        return

    used_words = list(existing.get("used_words", []))
    excluded_set = set(used_words)

    yesterday_puzzle = existing.get("today")
    if not yesterday_puzzle:
        yesterday_puzzle = generate_valid_crossword(10, excluded_set)
        excluded_set.update(yesterday_puzzle.get("words", []))
        used_words.extend(yesterday_puzzle.get("words", []))

    today_puzzle = generate_valid_crossword(10, excluded_set)
    used_words.extend(today_puzzle.get("words", []))
    used_words = used_words[-1500:]

    out_data = {
        "date": today_str,
        "today": today_puzzle,
        "yesterday": yesterday_puzzle,
        "used_words": used_words
    }
    json.dump(out_data, open("crossword.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Generated unique daily crossword for {today_str} with {len(today_puzzle['clues'])} clues")

if __name__ == "__main__":
    update_rates()
    update_matches()
    batches = list(concurrent.futures.ThreadPoolExecutor(max_workers=40).map(grab_feed, FEEDS))
    all_arts = [art for b in batches for art in b]
    all_arts.sort(key=lambda x: x["ts"], reverse=True)
    seen = set()
    unique = [x for x in all_arts if not (x["id"] in seen or seen.add(x["id"]))][:250]
    print(f"Fetched {len(unique)} unique articles")
    update_daily_crossword()

    if len(unique) > 0:
        def enrich_and_tr(x):
            x["content"] = fetch_article_page(x["url"], x["content"])
            x["title"] = translate_ar(x["title"])
            x["content"] = translate_ar(x["content"])
            if x["content"]:
                x["summary"] = x["content"].replace("\n", " ")[:220]
            else:
                x["summary"] = translate_ar(x["summary"])
            x["category"] = smart_classify(x["title"], x["summary"], x["category"])
            return x

        unique = list(concurrent.futures.ThreadPoolExecutor(max_workers=3).map(enrich_and_tr, unique))
        os.makedirs("archive", exist_ok=True)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        json.dump(unique, open("news.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(unique, open(f"archive/{day}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        days = sorted([f[:-5] for f in os.listdir("archive") if f.endswith(".json") and f != "index.json"], reverse=True)
        json.dump(days, open("archive/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    else:
        print("Warning: 0 articles fetched, keeping existing news.json")
