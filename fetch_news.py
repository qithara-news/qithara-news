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
import json
import os
import random
import re
import urllib.request
import urllib.parse
from collections import deque
from datetime import datetime, timezone, timedelta

# ==============================================================================
# مولّد الكلمات المتقاطعة التلقائي الشامل (100% من ويكيبيديا + قوالب متغيرة يومياً)
# ==============================================================================

WIKI_API = "https://" + "ar" + ".wikipedia.org/w/api.php"
HEADERS = {'User-Agent': 'QitharaNewsCrosswordBot/4.0 (https://github.io)'}

LIFE_TOPICS = [
    "تصنيف:كرة_القدم", "تصنيف:ألعاب_أولمبية", "تصنيف:رياضات",
    "تصنيف:موسيقى", "تصنيف:سينما", "تصنيف:مسرح", "تصنيف:فنون",
    "تصنيف:مطبخ", "تصنيف:أطعمة", "تصنيف:مشروبات",
    "تصنيف:تقانة", "تصنيف:حواسيب", "تصنيف:اختراعات", "تصنيف:إنترنت",
    "تصنيف:حيوانات", "تصنيف:طيور", "تصنيف:نباتات", "تصنيف:طبيعة",
    "تصنيف:عواصم", "تصنيف:أنهار", "تصنيف:جبال", "تصنيف:بحار",
    "تصنيف:فلك", "تصنيف:كيمياء", "تصنيف:فيزياء", "تصنيف:طب",
    "تصنيف:أدب", "تصنيف:شعر", "تصنيف:فلسفة", "تصنيف:اقتصاد"
]

BAD_CLUE_WORDS = [
    'بلدية', 'قرية', 'ناحية', 'مقاطعة', 'مديرية', 'عزلة', 'توضيح',
    'قائمة', 'أرخبيل', 'كويكب', 'نجم متغير', 'تصنيف', 'قالب', 'بوابة'
]

def normalize_ar_word(w):
    w = re.sub(r'[^\u0621-\u064A]', '', w)
    w = w.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
    return w

def clean_wiki_clue(title, extract):
    if not extract:
        return None
    first_sent = extract.split('.')[0].strip()
    first_sent = re.sub(r'\([^)]*\)', '', first_sent)
    first_sent = re.sub(r'\s+', ' ', first_sent).strip()

    if any(bw in first_sent for bw in BAD_CLUE_WORDS):
        return None
    if len(first_sent) < 14 or len(first_sent) > 95:
        return None

    clue = re.sub(re.escape(title), '___', first_sent, flags=re.IGNORECASE).strip()
    clue = re.sub(r'^___\s*(هو|هي|هم|تعد|يعد|تعتبر|يعتبر)\s+', '', clue).strip()
    if not clue or clue == '___' or len(clue) < 10:
        return None
    return clue

def fetch_random_wiki_batch(batches=12):
    results = {}
    for _ in range(batches):
        try:
            params = {
                'action': 'query',
                'generator': 'random',
                'grnnamespace': 0,
                'grnfilterredir': 'nonredirects',
                'grnlimit': 50,
                'prop': 'extracts',
                'exintro': 1,
                'explaintext': 1,
                'exsentences': 1,
                'format': 'json'
            }
            url = f"{WIKI_API}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            pages = data.get('query', {}).get('pages', {})
            for page in pages.values():
                title = page.get('title', '').strip()
                if ' ' in title or '(' in title or ':' in title or '-' in title:
                    continue
                norm = normalize_ar_word(title)
                if not (2 <= len(norm) <= 10):
                    continue
                clue = clean_wiki_clue(title, page.get('extract', ''))
                if clue and norm not in results:
                    results[norm] = clue
        except Exception:
            continue
    return results

def fetch_topic_wiki_batch(topics_count=8):
    results = {}
    chosen = random.sample(LIFE_TOPICS, min(topics_count, len(LIFE_TOPICS)))
    for cat in chosen:
        try:
            params = {
                'action': 'query',
                'generator': 'categorymembers',
                'gcmtitle': cat,
                'gcmtype': 'page',
                'gcmlimit': 40,
                'prop': 'extracts',
                'exintro': 1,
                'explaintext': 1,
                'exsentences': 1,
                'format': 'json'
            }
            url = f"{WIKI_API}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            pages = data.get('query', {}).get('pages', {})
            for page in pages.values():
                title = page.get('title', '').strip()
                if ' ' in title or '(' in title or ':' in title or '-' in title:
                    continue
                norm = normalize_ar_word(title)
                if not (2 <= len(norm) <= 10):
                    continue
                clue = clean_wiki_clue(title, page.get('extract', ''))
                if clue and norm not in results:
                    results[norm] = clue
        except Exception:
            continue
    return results

def is_connected(grid):
    rows, cols = len(grid), len(grid[0])
    white_cells = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] != '#']
    if not white_cells:
        return False
    visited = {white_cells[0]}
    q = deque([white_cells[0]])
    while q:
        r, c = q.popleft()
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] != '#' and (nr, nc) not in visited:
                visited.add((nr, nc))
                q.append((nr, nc))
    return len(visited) == len(white_cells)

def has_single_letter_runs(grid):
    rows, cols = len(grid), len(grid[0])
    for r in range(rows):
        run = 0
        for c in range(cols):
            if grid[r][c] != '#':
                run += 1
            else:
                if run == 1:
                    return True
                run = 0
        if run == 1:
            return True
    for c in range(cols):
        run = 0
        for r in range(rows):
            if grid[r][c] != '#':
                run += 1
            else:
                if run == 1:
                    return True
                run = 0
        if run == 1:
            return True
    return False

def extract_slots(grid):
    rows, cols = len(grid), len(grid[0])
    slots = []
    for r in range(rows):
        c = 0
        while c < cols:
            if grid[r][c] != '#':
                start = c
                while c < cols and grid[r][c] != '#':
                    c += 1
                if c - start >= 2:
                    slots.append({'dir': 'across', 'r': r, 'c': start, 'len': c - start})
            else:
                c += 1
    for c in range(cols):
        r = 0
        while r < rows:
            if grid[r][c] != '#':
                start = r
                while r < rows and grid[r][c] != '#':
                    r += 1
                if r - start >= 2:
                    slots.append({'dir': 'down', 'r': start, 'c': c, 'len': r - start})
            else:
                r += 1
    return slots

def generate_dynamic_grid(rows=10, cols=10, max_black_ratio=0.25, min_across=10, min_down=10):
    total_cells = rows * cols
    max_blacks = int(total_cells * max_black_ratio)
    min_blacks = int(total_cells * 0.16)

    for _ in range(5000):
        grid = [['.' for _ in range(cols)] for _ in range(rows)]
        target_blacks = random.randint(min_blacks, max_blacks)
        placed_blacks = 0

        attempts = 0
        while placed_blacks < target_blacks and attempts < 100:
            attempts += 1
            r = random.randint(0, rows - 1)
            c = random.randint(0, cols - 1)
            sr, sc = rows - 1 - r, cols - 1 - c

            if grid[r][c] == '#':
                continue

            added = 1 if (r == sr and c == sc) else 2
            if placed_blacks + added > max_blacks:
                continue

            grid[r][c] = '#'
            grid[sr][sc] = '#'

            if has_single_letter_runs(grid) or not is_connected(grid):
                grid[r][c] = '.'
                grid[sr][sc] = '.'
            else:
                placed_blacks += added

        if placed_blacks < min_blacks:
            continue

        slots = extract_slots(grid)
        across_cnt = sum(1 for s in slots if s['dir'] == 'across')
        down_cnt = sum(1 for s in slots if s['dir'] == 'down')

        if across_cnt >= min_across and down_cnt >= min_down:
            return [''.join(row) for row in grid], slots

    return None, None

def build_dynamic_crossword(word_dict, used_words):
    by_len = {i: [] for i in range(2, 11)}
    for w, clue in word_dict.items():
        if 2 <= len(w) <= 10 and w not in used_words:
            by_len[len(w)].append((w, clue))

    # فهرسة سريعة حسب (الطول، الموضع، الحرف) لتسريع التقاطع 100 مرة
    index_map = {}
    for length, items in by_len.items():
        for w, clue in items:
            for pos, ch in enumerate(w):
                index_map.setdefault((length, pos, ch), []).append((w, clue))

    for _ in range(150):
        template, slots = generate_dynamic_grid(
            rows=10, cols=10, max_black_ratio=0.25, min_across=10, min_down=10
        )
        if not template:
            continue

        board = [['#' if ch == '#' else '' for ch in row] for row in template]
        placed = []
        used_in_puzzle = set()
        remaining = list(slots)
        steps = [0]

        def get_candidates(s):
            constraints = []
            for i in range(s['len']):
                rr = s['r'] + (i if s['dir'] == 'down' else 0)
                cc = s['c'] + (i if s['dir'] == 'across' else 0)
                if board[rr][cc] != '':
                    constraints.append((i, board[rr][cc]))
            if not constraints:
                cands = list(by_len.get(s['len'], []))
                random.shuffle(cands)
                return cands[:40]
            # البدء بأصغر قائمة تطابق
            sets = [set(index_map.get((s['len'], pos, ch), [])) for pos, ch in constraints]
            sets.sort(key=len)
            valid = [item for item in sets[0] if all(item in st for st in sets[1:])]
            random.shuffle(valid)
            return valid

        def solve():
            steps[0] += 1
            if steps[0] > 8000:
                return False
            if not remaining:
                return True

            # اختيار الخانة الأكثر تقييداً أولاً (MRV)
            best_idx = -1
            best_cands = None
            for idx, s in enumerate(remaining):
                cands = get_candidates(s)
                if not cands:
                    return False
                if best_cands is None or len(cands) < len(best_cands):
                    best_cands = cands
                    best_idx = idx
                    if len(best_cands) <= 2:
                        break

            s = remaining.pop(best_idx)
            for w, clue in best_cands:
                if w in used_in_puzzle:
                    continue
                changed = []
                for i, ch in enumerate(w):
                    rr = s['r'] + (i if s['dir'] == 'down' else 0)
                    cc = s['c'] + (i if s['dir'] == 'across' else 0)
                    if board[rr][cc] == '':
                        board[rr][cc] = ch
                        changed.append((rr, cc))
                used_in_puzzle.add(w)
                placed.append((s, w, clue))
                if solve():
                    return True
                placed.pop()
                used_in_puzzle.remove(w)
                for rr, cc in changed:
                    board[rr][cc] = ''

            remaining.insert(best_idx, s)
            return False

        if solve():
            return board, placed

    return None, None

import concurrent.futures

def _fetch_wiki_query(params):
    res = {}
    try:
        url = f"{WIKI_API}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        for page in data.get('query', {}).get('pages', {}).values():
            title = page.get('title', '').strip()
            if '(' in title or ':' in title or '-' in title or '،' in title:
                continue
            norm = normalize_ar_word(title)
            if 2 <= len(norm) <= 10:
                clue = clean_wiki_clue(title, page.get('extract', ''))
                if clue:
                    res[norm] = clue
    except Exception:
        pass
    return res

def fetch_wiki_massive_parallel():
    tasks = []
    # 30 دفعة عشوائية من كل مجالات ويكيبيديا
    for _ in range(30):
        tasks.append({
            'action': 'query', 'generator': 'random', 'grnnamespace': 0,
            'grnfilterredir': 'nonredirects', 'grnlimit': 50,
            'prop': 'extracts', 'exintro': 1, 'explaintext': 1,
            'exsentences': 1, 'format': 'json'
        })
    # 20 تصنيفاً متنوعاً من مجالات الحياة
    for cat in random.sample(LIFE_TOPICS, min(20, len(LIFE_TOPICS))):
        tasks.append({
            'action': 'query', 'generator': 'categorymembers',
            'gcmtitle': cat, 'gcmtype': 'page', 'gcmlimit': 50,
            'prop': 'extracts', 'exintro': 1, 'explaintext': 1,
            'exsentences': 1, 'format': 'json'
        })

    combined = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as ex:
        futures = [ex.submit(_fetch_wiki_query, p) for p in tasks]
        for fut in concurrent.futures.as_completed(futures, timeout=20):
            try:
                combined.update(fut.result())
            except Exception:
                pass
    return combined
    def is_connected(grid):
    rows, cols = len(grid), len(grid[0])
    white_cells = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] != '#']
    if not white_cells:
        return False
    visited = {white_cells[0]}
    q = deque([white_cells[0]])
    while q:
        r, c = q.popleft()
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] != '#' and (nr, nc) not in visited:
                visited.add((nr, nc))
                q.append((nr, nc))
    return len(visited) == len(white_cells)

def has_single_letter_runs(grid):
    rows, cols = len(grid), len(grid[0])
    for r in range(rows):
        run = 0
        for c in range(cols):
            if grid[r][c] != '#':
                run += 1
            else:
                if run == 1:
                    return True
                run = 0
        if run == 1:
            return True
    for c in range(cols):
        run = 0
        for r in range(rows):
            if grid[r][c] != '#':
                run += 1
            else:
                if run == 1:
                    return True
                run = 0
        if run == 1:
            return True
    return False

def extract_slots(grid):
    rows, cols = len(grid), len(grid[0])
    slots = []
    for r in range(rows):
        c = 0
        while c < cols:
            if grid[r][c] != '#':
                start = c
                while c < cols and grid[r][c] != '#':
                    c += 1
                if c - start >= 2:
                    slots.append({'dir': 'across', 'r': r, 'c': start, 'len': c - start})
            else:
                c += 1
    for c in range(cols):
        r = 0
        while r < rows:
            if grid[r][c] != '#':
                start = r
                while r < rows and grid[r][c] != '#':
                    r += 1
                if r - start >= 2:
                    slots.append({'dir': 'down', 'r': start, 'c': c, 'len': r - start})
            else:
                r += 1
    return slots

def generate_dynamic_grid(rows=10, cols=10, max_black_ratio=0.25, min_across=10, min_down=10):
    total_cells = rows * cols
    max_blacks = int(total_cells * max_black_ratio)
    min_blacks = int(total_cells * 0.16)

    for _ in range(5000):
        grid = [['.' for _ in range(cols)] for _ in range(rows)]
        target_blacks = random.randint(min_blacks, max_blacks)
        placed_blacks = 0

        attempts = 0
        while placed_blacks < target_blacks and attempts < 100:
            attempts += 1
            r = random.randint(0, rows - 1)
            c = random.randint(0, cols - 1)
            sr, sc = rows - 1 - r, cols - 1 - c

            if grid[r][c] == '#':
                continue

            added = 1 if (r == sr and c == sc) else 2
            if placed_blacks + added > max_blacks:
                continue

            grid[r][c] = '#'
            grid[sr][sc] = '#'

            if has_single_letter_runs(grid) or not is_connected(grid):
                grid[r][c] = '.'
                grid[sr][sc] = '.'
            else:
                placed_blacks += added

        if placed_blacks < min_blacks:
            continue

        slots = extract_slots(grid)
        across_cnt = sum(1 for s in slots if s['dir'] == 'across')
        down_cnt = sum(1 for s in slots if s['dir'] == 'down')

        if across_cnt >= min_across and down_cnt >= min_down:
            return [''.join(row) for row in grid], slots

    return None, None

def build_dynamic_crossword(word_dict, used_words):
    by_len = {i: [] for i in range(2, 11)}
    for w, clue in word_dict.items():
        if 2 <= len(w) <= 10 and w not in used_words:
            by_len[len(w)].append((w, clue))

    index_map = {}
    for length, items in by_len.items():
        for w, clue in items:
            for pos, ch in enumerate(w):
                index_map.setdefault((length, pos, ch), []).append((w, clue))

    for _ in range(150):
        template, slots = generate_dynamic_grid(
            rows=10, cols=10, max_black_ratio=0.25, min_across=10, min_down=10
        )
        if not template:
            continue

        board = [['#' if ch == '#' else '' for ch in row] for row in template]
        placed = []
        used_in_puzzle = set()
        remaining = list(slots)
        steps = [0]

        def get_candidates(s):
            constraints = []
            for i in range(s['len']):
                rr = s['r'] + (i if s['dir'] == 'down' else 0)
                cc = s['c'] + (i if s['dir'] == 'across' else 0)
                if board[rr][cc] != '':
                    constraints.append((i, board[rr][cc]))
            if not constraints:
                cands = list(by_len.get(s['len'], []))
                random.shuffle(cands)
                return cands[:40]
            sets = [set(index_map.get((s['len'], pos, ch), [])) for pos, ch in constraints]
            sets.sort(key=len)
            valid = [item for item in sets[0] if all(item in st for st in sets[1:])]
            random.shuffle(valid)
            return valid

        def solve():
            steps[0] += 1
            if steps[0] > 8000:
                return False
            if not remaining:
                return True

            best_idx = -1
            best_cands = None
            for idx, s in enumerate(remaining):
                cands = get_candidates(s)
                if not cands:
                    return False
                if best_cands is None or len(cands) < len(best_cands):
                    best_cands = cands
                    best_idx = idx
                    if len(best_cands) <= 2:
                        break

            s = remaining.pop(best_idx)
            for w, clue in best_cands:
                if w in used_in_puzzle:
                    continue
                changed = []
                for i, ch in enumerate(w):
                    rr = s['r'] + (i if s['dir'] == 'down' else 0)
                    cc = s['c'] + (i if s['dir'] == 'across' else 0)
                    if board[rr][cc] == '':
                        board[rr][cc] = ch
                        changed.append((rr, cc))
                used_in_puzzle.add(w)
                placed.append((s, w, clue))
                if solve():
                    return True
                placed.pop()
                used_in_puzzle.remove(w)
                for rr, cc in changed:
                    board[rr][cc] = ''

            remaining.insert(best_idx, s)
            return False

        if solve():
            return board, placed

    return None, None

def update_daily_crossword():
    damascus_tz = timezone(timedelta(hours=3))
    today_str = datetime.now(damascus_tz).strftime('%Y-%m-%d')

    existing = {}
    if os.path.exists('crossword.json'):
        try:
            with open('crossword.json', 'r', encoding='utf-8') as f:
                existing = json.load(f)
        except Exception:
            existing = {}

    if existing.get('date') == today_str and existing.get('today'):
        print(f"Crossword for {today_str} already generated.")
        return

    auto_dict = existing.get('auto_dictionary', {})
    auto_dict.update(fetch_wiki_massive_parallel())

    if len(auto_dict) > 5000:
        keys_to_keep = list(auto_dict.keys())[-5000:]
        auto_dict = {k: auto_dict[k] for k in keys_to_keep}

    used_words = set(existing.get('used_words', []))
    board, placed = build_dynamic_crossword(auto_dict, used_words)

    if not board:
        used_words = set()
        board, placed = build_dynamic_crossword(auto_dict, used_words)

    if not board:
        existing['auto_dictionary'] = auto_dict
        with open('crossword.json', 'w', encoding='utf-8') as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        print(f"Saved {len(auto_dict)} wiki words to dictionary; will retry grid next run.")
        return

    rows, cols = len(board), len(board[0])
    start_cells = {(s['r'], s['c']): True for s, w, clue in placed}

    cell_num = {}
    counter = 1
    for r in range(rows):
        for c in range(cols):
            if (r, c) in start_cells:
                cell_num[(r, c)] = counter
                counter += 1

    across_list, down_list = [], []
    for s, w, clue in placed:
        num = cell_num[(s['r'], s['c'])]
        item = {
            'number': num,
            'clue': clue,
            'answer': w,
            'row': s['r'],
            'col': s['c'],
            'length': len(w)
        }
        if s['dir'] == 'across':
            across_list.append(item)
        else:
            down_list.append(item)
        used_words.add(w)

    across_list.sort(key=lambda x: x['number'])
    down_list.sort(key=lambda x: x['number'])

    black_count = sum(row.count('#') for row in board)
    new_today = {
        'title': 'تحدي قيثارة اليومي الشامل',
        'rows': rows,
        'cols': cols,
        'grid': board,
        'across': across_list,
        'down': down_list
    }

    output = {
        'date': today_str,
        'today': new_today,
        'yesterday': existing.get('today') or new_today,
        'used_words': list(used_words)[-1500:],
        'auto_dictionary': auto_dict
    }

    with open('crossword.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Generated 100% auto crossword for {today_str}: {len(across_list)} across, {len(down_list)} down, {black_count}% black cells (dict size: {len(auto_dict)}).")
                    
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
