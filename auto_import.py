"""Автоимпорт с soccerdonna.de: скачивает страницы в pages/ и запускает import_soccerdonna.py.
Соблюдает robots.txt и делает паузу между запросами. Запуск: python auto_import.py"""
import json, pathlib, re, subprocess, sys, time, urllib.request, urllib.robotparser
from urllib.parse import urljoin
import import_soccerdonna as imp

BASE = "https://www.soccerdonna.de"
AGENT = "wfm-personal-import/1.0"
DELAY = 5  # секунд между запросами
LEAGUES = ["/de/bundesliga/startseite/wettbewerb_BL1.html",
           "/de/womens-super-league/startseite/wettbewerb_ENG1.html"]
# номера клубов на сайте. Если скрипт не нашёл клуб сам, впишите номер из адреса .../verein_N.html
IDS = {"arsenal": 36, "chelsea": 87, "bayern": 57, "leverkusen": 56, "werder": 421,
       "leipzig": 6053, "union": 11, "koln": 5, "nurnberg": 8, "mainz": 10785}
# как клуб называется в ссылках сайта
WORDS = dict(x.split(":") for x in """chelsea:chelsea arsenal:arsenal man-city:manchester-city man-united:manchester-united
tottenham:tottenham aston-villa:aston-villa birmingham:birmingham brighton:brighton charlton:charlton crystal-palace:crystal-palace
everton:everton liverpool:liverpool london-city:london-city west-ham:west-ham bayern:bayern wolfsburg:wolfsburg frankfurt:frankfurt
leverkusen:leverkusen hoffenheim:hoffenheim freiburg:freiburg koln:koeln werder:werder leipzig:leipzig union:union-berlin
hsv:hamburger nurnberg:nuernberg stuttgart:stuttgart mainz:mainz""".split())

robots = urllib.robotparser.RobotFileParser()

def get(url, path, max_age_days=None):
    """Скачивает страницу, если её нет в кэше или она устарела. Возвращает текст или None."""
    path = pathlib.Path(path)
    if path.exists() and (max_age_days is None or time.time() - path.stat().st_mtime < max_age_days * 86400):
        return path.read_text(encoding="utf-8", errors="replace")
    url = urljoin(BASE, url)
    if not robots.can_fetch(AGENT, url):
        print("запрещено robots.txt:", url); return None
    time.sleep(DELAY)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as r:
            raw = r.read()
            try:
                html = raw.decode(r.headers.get_content_charset() or "utf-8")
            except (UnicodeDecodeError, LookupError):
                html = raw.decode("iso-8859-1")
    except OSError as e:
        print("не скачано:", url, e)
        if getattr(e, "code", None) in (403, 429): sys.exit("Сайт отклоняет запросы, останавливаюсь.")
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return html

def find_clubs():
    urls = {slug: f"/de/{WORDS[slug]}/startseite/verein_{n}.html" for slug, n in IDS.items()}
    for i, league in enumerate(LEAGUES):
        html = get(league, f"pages/cache/league{i}.html", 7) or ""
        for href, name, n in re.findall(r'href="(/de/([^/"]+)/startseite/verein_(\d+)\.html)"', html):
            for slug, word in WORDS.items():
                if word in name and not re.search(r"-(ii|u\d\d|jugend)\b", name): urls.setdefault(slug, href)
    return urls

def main():
    robots.set_url(BASE + "/robots.txt")
    robots.read()
    urls = find_clubs()
    for slug in imp.CLUBS:
        if slug not in urls: print("не найден клуб, впишите номер в IDS:", slug); continue
        squad = get(urls[slug], f"pages/{slug}.html", 6)
        detail = get(urls[slug].replace("/startseite/", "/kader/"), f"pages/kader/{slug}.html", 6)
        for href, n in set(re.findall(r'href="(/de/[^"]+/profil/spieler_(\d+)\.html)"', (squad or "") + (detail or ""))):
            get(href, f"pages/players/{n}.html", 90)  # профиль меняется редко
    out = pathlib.Path("soccerdonna.json")
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    subprocess.run([sys.executable, "import_soccerdonna.py"], check=True)
    new = json.loads(out.read_text(encoding="utf-8"))
    # клуб, который в этот раз не скачался, не пропадает из игры
    out.write_text(json.dumps({**old, **new}, ensure_ascii=False), encoding="utf-8")
    print(f"Готово: {len({**old, **new})} клубов из {len(imp.CLUBS)}, обновлено {len(new)}")
    if not new: sys.exit("Ни один клуб не разобран.")

if __name__ == "__main__":
    main()
