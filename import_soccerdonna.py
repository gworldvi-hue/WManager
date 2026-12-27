"""Положите в pages/ сохранённые страницы состава soccerdonna (Ctrl+S, .html) или
скопированный текст (.txt). Имя файла = имя клуба из logos/README.txt, например bayern.html.
Нога, рост, гражданство: страницы «Kader im Detail» в pages/kader/ (например bayern.html).
Дата рождения есть только в профилях: сохраните их в pages/players/.
Запуск: python import_soccerdonna.py  ->  soccerdonna.json"""
import json, math, re, pathlib
from html.parser import HTMLParser
CLUBS = dict(zip("chelsea arsenal man-city man-united tottenham aston-villa birmingham brighton charlton crystal-palace everton liverpool london-city west-ham bayern wolfsburg frankfurt leverkusen hoffenheim freiburg koln werder leipzig union hsv nurnberg stuttgart mainz".split(),
 "Челси|Арсенал|Манчестер Сити|Манчестер Юнайтед|Тоттенхэм|Астон Вилла|Бирмингем Сити|Брайтон|Чарльтон|Кристал Пэлас|Эвертон|Ливерпуль|Лондон Сити|Вест Хэм|Бавария|Вольфсбург|Айнтрахт|Байер|Хоффенхайм|Фрайбург|Кёльн|Вердер|РБ Лейпциг|Унион|Гамбург|Нюрнберг|Штутгарт|Майнц".split("|")))
POS = {"Goalkeeper": "В", "Defence": "З", "Midfield": "П", "Striker": "Н", "Tor": "В", "Abwehr": "З", "Mittelfeld": "П", "Sturm": "Н", "Angriff": "Н"}
FOOT = {"rechts": "правая", "right": "правая", "links": "левая", "left": "левая", "beidfüßig": "обе", "both": "обе"}
NAT = dict(x.split(":") for x in "Deutschland:Германия England:Англия Frankreich:Франция Spanien:Испания Italien:Италия Niederlande:Нидерланды Österreich:Австрия Schweiz:Швейцария Schweden:Швеция Norwegen:Норвегия Dänemark:Дания Island:Исландия Finnland:Финляндия Polen:Польша Serbien:Сербия Japan:Япония Brasilien:Бразилия Kanada:Канада USA:США Australien:Австралия Schottland:Шотландия Wales:Уэльс Irland:Ирландия Belgien:Бельгия Portugal:Португалия Kolumbien:Колумбия Nigeria:Нигерия Ghana:Гана Jamaika:Ямайка Tschechien:Чехия Ungarn:Венгрия Slowenien:Словения Kroatien:Хорватия".split())

class Text(HTMLParser):
    def __init__(self): super().__init__(); self.out = []; self.skip = 0
    def handle_starttag(self, t, a):
        self.skip += t in ("script", "style")
        title = dict(a).get("title") or ""
        if t == "img" and title in NAT and not self.skip: self.out.append(title)  # гражданство задано флагом
    def handle_endtag(self, t): self.skip -= t in ("script", "style")
    def handle_data(self, d):
        if not self.skip and d.strip(): self.out.append(" ".join(d.split()))

def details(text):
    """Нога, рост и гражданство из куска страницы. Чего нет на странице, того не будет."""
    d = {}
    if m := re.search(r"\b(rechts|links|beidfüßig|right|left|both)\b", text): d["foot"] = FOOT[m[1]]
    if m := re.search(r"\b([12]),(\d\d)\b", text): d["height"] = int(m[1] + m[2])
    found = [w for w in re.findall(r"[A-ZÄÖÜ][a-zäöüß]+|USA", text) if w in NAT]
    if found: d["nat"] = ", ".join(dict.fromkeys(NAT[w] for w in found))
    return d

def squad_details(lines):
    """Страница «Kader im Detail»: {имя: нога, рост, гражданство}."""
    out = {}
    for i, line in enumerate(lines):
        if i and re.match(r"(Tor|Abwehr|Mittelfeld|Sturm|Angriff)\b", line):
            name = re.sub(r"\s*\^?\d$", "", lines[i - 1])
            twice = re.match(r"(.{4,}?) \1(?!\w)", name)
            out[twice[1] if twice else name] = details(" ".join(lines[i + 1:i + 5]))
    return out

def profile(lines):
    """Профиль игрока: имя и всё, что подписано рядом с «Geburtsdatum»."""
    text = " ".join(lines)
    born = re.search(r"(?:Geburtsdatum|Date of birth):\s*(\d\d\.\d\d\.\d{4})", text)
    if not born: return None
    name = re.search(r"(.+?) (?:- )?(?:Spielerinnenprofil|player profile)", text, re.I) or re.search(r"([^©·|]{3,60}?) ©[^·]*· (?:Geburtsdatum|Date)", text)
    d = {"dob": born[1]}
    for key, pat in (("foot", r"(?:Fuß|Foot):\s*(\S+)"), ("height", r"(?:Gr[oö](?:ss|ß)e|Height):\s*([12],\d\d)"), ("nat", r"(?:Nationalität|Nationality):\s*(.*?)\s*(?:Position|Fuß|$)")):
        if m := re.search(pat, text): d.update(details(m[1]))
    return (name[1].strip() if name else ""), d

def page_lines(path):
    raw = path.read_text(encoding="utf-8", errors="replace")
    if not path.suffix.startswith(".htm"): return raw, [x.strip() for x in raw.splitlines() if x.strip()]
    t = Text(); t.feed(raw)
    return raw, t.out

def parse(lines):
    players, start = [], None
    for i, line in enumerate(lines):
        if re.fullmatch(r"\d{1,2}|-", line): start = i; continue
        m = re.match(r"(Goalkeeper|Defence|Midfield|Striker|Tor|Abwehr|Mittelfeld|Sturm|Angriff)\b", line)
        if not m or start is None or not 0 < i - start <= 4: continue
        name = re.sub(r"\s*\^?\d$", "", lines[start + 1])
        twice = re.match(r"(.{4,}?) \1(?!\w)", name)
        if twice: name = twice[1]
        tail = " ".join(lines[i + 1:i + 8])
        v = re.search(r"\b(1[4-9]|[234]\d)\b\s+(?:([\d.]+) ?€|-)", tail)
        if v:
            mv = int((v[2] or "0").replace(".", "")) // 1000
            r = round(62 + 12.5 * math.log10(max(mv, 10) / 10)) if mv else 58
            players.append({"name": name, "pos": POS[m[1]], "age": int(v[1]), "mv": mv, "r": min(r, 95), **details(" ".join(lines[i:i + 8]))})
        start = None
    return players

if __name__ == "__main__":
    out = {}
    for slug, club in CLUBS.items():
        files = [p for p in pathlib.Path("pages").glob(slug + ".*")]
        if not files: print("нет файла:", slug); continue
        raw, lines = page_lines(files[0])
        season = re.search(r"(?:season|Saison) (\d{4}/\d{4})", raw)
        pl = parse(lines)
        print(f"{club}: {len(pl)} игроков, {sum(p['mv'] for p in pl)} тыс. €, сезон {season[1] if season else '?'}")
        if season and season[1] != "2026/2027": print("  ПРОПУЩЕН: это не сезон 2026/27"); continue
        if len(pl) < 14: print("  ПРОПУЩЕН: слишком мало игроков, проверьте файл"); continue
        out[club] = pl
    # pages/kader/<клуб>.html: нога, рост, гражданство
    for slug, club in CLUBS.items():
        for f in pathlib.Path("pages/kader").glob(slug + ".*"):
            info = squad_details(page_lines(f)[1])
            for p in out.get(club, []): p.update(info.get(p["name"], {}))
    # профили игроков: pages/players/*.html (имя файла любое)
    for f in pathlib.Path("pages/players").glob("*.*"):
        found = profile(page_lines(f)[1])
        if not found: print("не профиль:", f.name); continue
        name, info = found
        match = [p for pl in out.values() for p in pl if p["name"] == name]
        if match: match[0].update(info)
        else: print("нет в составах:", name or f.name)
    everyone = [p for pl in out.values() for p in pl]
    for key, label in (("dob", "дата рождения"), ("height", "рост"), ("foot", "нога"), ("nat", "гражданство")):
        print(f"{label}: {sum(key in p for p in everyone)} из {len(everyone)}")
    pathlib.Path("soccerdonna.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
