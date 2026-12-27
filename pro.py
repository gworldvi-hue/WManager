# Переговоры, спрос на аренду, академия и женская Лига чемпионов. Выполняется после academy.py
import random, zlib

def move(g, src, dst, p):
    g["squads"][src].remove(p); g["squads"][dst].append(p)
    if src != g["club"]: refill(g, src)
def deal_log(g, kind, name, sum_):
    g.setdefault("deals", []).insert(0, [g.get("season", 1), kind, name, sum_])
def wants(g, club, p):  # клубу нужна такая позиция и уровень
    line = sorted((x["r"] for x in g["squads"][club] if x["pos"] == p["pos"]), reverse=True)
    need = {"В": 1, "З": 4, "П": 4, "Н": 2}[p["pos"]]
    return len(line) < need + 1 or line[need] - 1 <= p["r"] <= line[0] + 6
def suitors(g, p): return [c for c in CLUBS if c != g["club"] and c in g["squads"] and wants(g, c, p)]

# --- переговоры о покупке ---
def offer(g, arg):
    part = arg.split("|")
    if len(part) != 3 or not part[2].isdigit() or part[0] == g["club"] or part[0] not in CLUBS: return
    club, name, cash = part[0], part[1], int(part[2])
    p = next((x for x in g["squads"][club] if x["name"] == name and not x.get("loan")), None)
    if not p or len(g["squads"][g["club"]]) >= 28: g["reply"] = "Сделка невозможна."; return
    if cash > g["money"]: g["reply"] = "Столько денег в клубе нет."; return
    talks = g.setdefault("talks", {})
    t = talks.get(name)
    if not t or t["season"] != g.get("season", 1):
        real = asking(g, club, p)
        t = talks[name] = {"club": club, "season": g.get("season", 1), "ask": int(real * 1.2), "floor": int(real * random.uniform(.88, 1.02)), "patience": 4, "last": 0}
    if t["patience"] <= 0: g["reply"] = f"{club} закрыл переговоры до следующего сезона."; return
    if cash >= t["ask"] or (cash >= t["floor"] and (t["patience"] <= 2 or random.random() < .4)):
        g["money"] -= cash; move(g, club, g["club"], p); talks.pop(name); deal_log(g, "Покупка", name, cash)
        g["reply"] = f"Сделка: {name} переходит за €{cash}K."; return
    if cash < t["floor"] * .6:
        t["patience"] -= 2; g["reply"] = f"{club}: это несерьёзно."
    else:
        t["patience"] -= 1 if cash > t["last"] else 2
        t["ask"] = max(t["floor"], (t["ask"] * 2 + max(cash, t["floor"])) // 3)
        g["reply"] = f"{club}: уступим за €{t['ask']}K." if t["patience"] > 0 else f"{club} прекратил переговоры."
    t["last"] = cash

# --- предложения ИИ ---
def new_bid(g):
    mine_ = [p for p in g["squads"][g["club"]] if not p.get("loan")]
    if len(mine_) <= 14 or len(bids(g)) >= 3 or not window(g) or random.random() > .6: return
    p = random.choices(mine_, [max(1, p["r"] - 65) ** 2 for p in mine_])[0]
    clubs = suitors(g, p)
    if not clubs or any(b["name"] == p["name"] for b in g["bids"]): return
    club, top = random.choice(clubs), int(value(p) * random.uniform(1.0, 1.7))
    g["bids"].append({"club": club, "name": p["name"], "sum": int(top * random.uniform(.6, .85)), "top": top, "till": g["round"] + 3, "note": "", "tries": 0})
    news(g, f"{club} предлагает €{g['bids'][-1]['sum']}K за {p['name']}")
def answer(g, cmd, arg):
    a = arg.split("|")
    if not a[0].isdigit() or int(a[0]) >= len(bids(g)): return
    b = g["bids"][int(a[0])]
    if cmd == "accept": sell_to(g, b)
    elif cmd == "decline": g["bids"].remove(b)
    elif len(a) == 2 and a[1].isdigit():
        want = int(a[1]); b["tries"] = b.get("tries", 0) + 1
        if want <= b["sum"] or want <= b["top"] * random.uniform(.9, 1): b["sum"] = want; sell_to(g, b)
        elif want > b["top"] * 1.5 or b["tries"] >= 3: g["bids"].remove(b); g["reply"] = f"{b['club']} выходит из переговоров."
        else: b["sum"] = (b["sum"] + min(want, b["top"])) // 2; b["note"] = f"Новое предложение клуба: €{b['sum']}K."

def market_round(g):
    me, r = g["club"], g["round"]
    for key in ("loanbids", "pitch"): g[key] = [x for x in g.get(key, []) if x["till"] > r and window(g)]
    if not window(g): return
    for name in list(g.get("talks", {})):  # соперники могут перехватить игрока
        t = g["talks"][name]; p = next((x for x in g["squads"].get(t["club"], []) if x["name"] == name), None)
        rivals = [c for c in suitors(g, p) if c != t["club"]] if p else []
        if rivals and random.random() < .2:
            c = random.choice(rivals); move(g, t["club"], c, p); g["talks"].pop(name); news(g, f"{c} опередил вас: {name} уже там")
    for _ in range(2):  # трансферы между клубами ИИ
        src, dst = random.sample([c for c in CLUBS if c != me and c in g["squads"]], 2)
        p = random.choice(g["squads"][src])
        if not p.get("loan") and spare(g["squads"][src], p) and wants(g, dst, p) and len(g["squads"][dst]) < 27 and random.random() < .5:
            move(g, src, dst, p); news(g, f"Трансфер: {p['name']}, {src} → {dst}")
    for name in g.get("loanlist", []):
        p = next((x for x in g["squads"][me] if x["name"] == name), None)
        clubs = suitors(g, p) if p else []
        if clubs and random.random() < .4 and not any(x["name"] == name for x in g["loanbids"]):
            g["loanbids"].append({"name": name, "club": random.choice(clubs), "fee": max(5, value(p) // 10), "till": r + 3})
    if len(g["pitch"]) < 2 and random.random() < .4:  # клубы сами предлагают игроков
        c = random.choice([c for c in CLUBS if c != me and c in g["squads"]])
        low = sorted(g["squads"][c], key=lambda p: -p["r"])[11:]
        if low:
            p = random.choice(low)
            g["pitch"].append({"name": p["name"], "club": c, "fee": int(value(p) * random.uniform(.85, 1.1)), "r": p["r"], "till": r + 3})

def market_act(g, cmd, arg):
    me = g["club"]; squad = g["squads"][me]; money(g)
    if cmd == "loanout":
        if arg.isdigit() and int(arg) < len(squad):
            name = squad[int(arg)]["name"]; lst = g.setdefault("loanlist", [])
            if name in lst: lst.remove(name); g["reply"] = f"{name} снята с аренды."
            else: lst.append(name); g["reply"] = f"{name} выставлена на аренду. Ждите предложений от клубов."
        return
    if not window(g): g["reply"] = "Трансферное окно закрыто."; return
    if cmd == "offer": offer(g, arg)
    elif cmd in ("accept", "decline", "counter"): answer(g, cmd, arg)
    else:
        key = "loanbids" if cmd.startswith("l") else "pitch"
        if not arg.isdigit() or int(arg) >= len(g.get(key, [])): return
        x = g[key].pop(int(arg))
        if cmd.endswith("no"): return
        if key == "loanbids":
            p = next((q for q in squad if q["name"] == x["name"]), None)
            if p and spare(squad, p):
                move(g, me, x["club"], p); p["loan"] = me; g["money"] += x["fee"]; g["loanlist"].remove(p["name"]); g["reply"] = f"{p['name']} в аренде: {x['club']}."
            else: g["reply"] = "Отпустить некого заменить."
        else:
            p = next((q for q in g["squads"][x["club"]] if q["name"] == x["name"]), None)
            if p and g["money"] >= x["fee"] and len(squad) < 28:
                g["money"] -= x["fee"]; move(g, x["club"], me, p); deal_log(g, "Покупка", p["name"], x["fee"]); g["reply"] = f"{p['name']} в вашей команде."
            else: g["reply"] = "Не хватает денег или мест."

# --- женская Лига чемпионов: общий этап 18 клубов, стыки, 1/4, 1/2, финал ---
FOREIGN = {"Барселона": (90, "es"), "Лион": (89, "fr"), "Реал Мадрид": (83, "es"), "ПСЖ": (82, "fr"), "Ювентус": (79, "it"), "Рома": (79, "it"),
           "Пари ФК": (78, "fr"), "Бенфика": (77, "pt"), "Хеккен": (76, "se"), "Аякс": (74, "nl"), "Аустрия Вена": (70, "at"), "Серветт": (70, "ch"),
           "Лёвен": (70, "be"), "Кёге": (68, "dk"), "Славия Прага": (70, "cz")}
AT = [3, 5, 9, 11, 13, 15, 18, 19, 20, 21, 22, 23, 25]  # после какого тура лиги идёт матч
FIRST = ["Арсенал", "Манчестер Сити", "Челси", "Бавария", "Вольфсбург", "Барселона", "Реал Мадрид", "Лион", "ПСЖ", "Пари ФК"]

# --- Лига F и Première Ligue (сезон 2026/27). Рейтинги оценочные ---
# клуб: город, стадион, сила, известные игроки (позиции В|З|П|Н); недостающие места занимают «№»
ES = "Лига F"; FR = "Премьер-лига Франции"
NEW = {
"Барселона":(ES,"Барселона","Йохан Кройф",88,"Колль 90,Х. Фонт 80,Ч. Фонт 70|Паредес 85,Алейшандри 85,Торрехон 80,Камара 74,Льорелья 70|Бонмати 95,Гихарро 92,В. Лопес 85,Кика 83,Серрахорди 79,Шертенляйб 82,Брюгтс 84|Грэм Хансен 93,Пайор 92,Пина 90"),
"Реал Мадрид":(ES,"Мадрид","Альфредо Ди Стефано",83,"Фромс 82|Андерссон 81,Лакрар 82,О. Эрнандес 78|Толетти 83,Абельейра 83,Андрея 76,Ангельдаль 82|Кайседо 88,Атенеа 84,Шрёдер 84,Беренстейн 80,Кёкелар 73"),
"Атлетико":(ES,"Мадрид","Ванда Алькала",79,"Гальярдо 80|||Фиамма 80,Луани 80|Й. Сюнне 80,Жио 79"),
"Атлетик":(ES,"Бильбао","Лесама",76,"Нанкларес 79|Огиса 74,Ландалусе 74|С. Ортега 75|Аскона 79"),
"Реал Сосьедад":(ES,"Сан-Себастьян","Субьета",76,"||Эйсагирре 80,С. Маркос 74|А. Марин 77"),
"Тенерифе":(ES,"Санта-Крус","Элиодоро Родригес Лопес",75,"|П. Гавира 75|Заманян 76,Заремба 74|Падилья 77"),
"Мадрид КФФ":(ES,"Фуэнлабрада","Фернандо Торрес",74,"||М. Ривас 73,А. Гонсалес 72|Узрауи 76"),
"Эспаньол":(ES,"Барселона","Дани Харке",72,"|Л. Вальехо 72|П. Охеда 71|"),
"Логроньо":(ES,"Логроньо","Лас-Гаунас",70,"|Корте 70||"),
"Депортиво":(ES,"Ла-Корунья","Риасор",72,"|О. Родригес 70|Апостоль 74|Милене 78"),
"Эйбар":(ES,"Эйбар","Ипуруа",70,"Вельман 76|Альтонага 70||"),
"Гранада":(ES,"Гранада","Сьюдад Депортива",71,"|Лаури 72|Кодзима 72|"),
"Алавес":(ES,"Витория","Мендисорроса",69,"|Гасте 70||"),
"Севилья":(ES,"Севилья","Хесус Навас",72,"Сульястрес 74|||Канте 73"),
"Бадалона":(ES,"Паламос","Коста Брава",68,"|Мажарин 69|Жульве 71|"),
"Валенсия":(ES,"Патерна","Сьюдад Депортива Патерны",70,"|Саэс 72|Паулета 70,Тамарит 71|"),
"Лион":(FR,"Лион","Лу-дромская арена",88,"Эндлер 90,Грос 80,Мика 76|Ренар 88,Баша 87,Тарсиани 82,Лоуренс 84,Энген 84,Свава 81|Дюморне 92,Бранд 86,Уир 87,Йоханнес 83|Паралуэло 89,Хегерберг 86,Диани 87,Катото 88,Чавинга 89"),
"ПСЖ":(FR,"Париж","Кампус ПСЖ",80,"Кедржинек 79|Мбок 84||"),
"Пари ФК":(FR,"Париж","Шарлети",77,"|||"),
"Нант":(FR,"Нант","Марсель-Сопен",73,"|||"),
"Флёри":(FR,"Флёри-Мерожис","Робер Бобен",73,"|||"),
"Гавр":(FR,"Гавр","Осеан",70,"|||"),
"Монпелье":(FR,"Монпелье","Бернар Гассе",72,"|||"),
"Страсбур":(FR,"Страсбур","Мено",71,"|||"),
"Марсель":(FR,"Марсель","ОМ Кампус",72,"|||"),
"Ланс":(FR,"Ланс","Ла Гайет",69,"|||"),
"Тулуза":(FR,"Тулуза","Эрнест Валлон",68,"|||"),
"Сент-Этьен":(FR,"Сент-Этьен","Салиф Кейта",69,"|||"),
}
taken = {p["name"] for c in CLUBS.values() for p in c["players"]}
for club, (lg, city, stadium, power, squad) in NEW.items():
    rnd = random.Random(zlib.crc32(club.encode())); players = []
    for pos, part, need in zip("ВЗПН", squad.split("|"), (2, 7, 7, 4)):
        for x in filter(None, part.split(",")):
            name, r = x.rsplit(" ", 1)
            while name in taken: name += f" ({club[:3]}.)"
            players.append({"name": name, "pos": pos, "r": int(r)}); taken.add(name)
        while sum(p["pos"] == pos for p in players) < need:
            name = f"{club} №{len(players) + 1}"
            players.append({"name": name, "pos": pos, "r": power - rnd.randint(2, 10)}); taken.add(name)
    for p in players: p.update(fit=100, inj=0, ban=0); complete(p)
    CLUBS[club] = {"city": city, "stadium": stadium, "players": players}; LEAGUE[club] = lg
PRIZE[:] = [max(100, 1100 - 100 * i) for i in range(20)]
NATION = {"Суперлига": "en", "Бундеслига": "de", ES: "es", FR: "fr"}

def at(g):  # календарь еврокубка под длину лиги
    n = len(g["rounds"]); return [max(1, round(a * n / 26)) for a in AT]

def draw(names, info):
    for _ in range(3000):
        rank = sorted(names, key=lambda n: -info[n][0])
        pots = [random.sample(rank[i:i + 6], 6) for i in (0, 6, 12)]
        games = []
        for i, a in enumerate(pots):
            games += [(a[k], a[(k + 1) % 6]) for k in range(6)]
            for b in pots[i + 1:]:
                for k in range(6): games += [(a[k], b[k]), (b[k], a[(k + 1) % 6])]
        if any(info[h][1] == info[a][1] for h, a in games) and _ < 2000: continue
        left, days = games[:], []
        def match(free):
            if not free: return []
            t = min(free, key=lambda n: sum(n in x and set(x) <= free for x in left))
            opts = [x for x in left if t in x and set(x) <= free]
            random.shuffle(opts)
            for x in opts:
                rest = match(free - set(x))
                if rest is not None: return [x] + rest
        for d in range(6):
            day = match(set(names))
            if day is None: break
            days.append(day); left = [x for x in left if x not in day]
        if len(days) == 6: return days

def ucl(g):
    s = g.get("season", 1)
    u = g.get("ucl")
    if u and u["season"] == s: return u
    ranked_ = lambda lg: sorted((n for n in CLUBS if LEAGUE[n] == lg), key=lambda n: power_now(g, n), reverse=True)[:3]
    if s == 1: ours = FIRST
    else:
        mine3 = ranked_(LEAGUE[g["club"]])[:2]
        if g["past"] and g["past"][-1][1] <= 3 and g["club"] not in mine3: mine3.append(g["club"])
        elif g["past"] and g["past"][-1][1] > 3 and g["club"] in mine3: mine3.remove(g["club"])
        ours = mine3 + [n for lg in NATION if lg != LEAGUE[g["club"]] for n in ranked_(lg)]
    if g["round"] > at(g)[0]: ours = []  # карьера началась раньше: турнир со следующего сезона
    info = {n: [power_now(g, n), NATION[LEAGUE[n]]] for n in ours}
    for n, v in FOREIGN.items():
        if n not in CLUBS and len(info) < 18: info[n] = list(v)
    u = g["ucl"] = {"season": s, "on": bool(ours), "step": 0, "info": info, "log": [], "ties": [], "seeds": [], "winner": None,
                    "days": draw(list(info), info) if ours else [], "tab": {n: [0, 0, 0, 0, 0] for n in info}}
    if g["club"] in info: money(g); g["money"] += 500
    return u
def standings(u):
    return sorted(u["tab"], key=lambda n: (u["tab"][n][1], u["tab"][n][2] - u["tab"][n][3], u["tab"][n][2], u["tab"][n][4]), reverse=True)
def stage(step): return f"тур {step + 1} общего этапа" if step < 6 else ["стыки", "1/4 финала", "1/2 финала"][(step - 6) // 2] + f", матч {(step - 6) % 2 + 1}" if step < 12 else "финал"
def fixtures(u):
    step = u["step"]
    if step < 6: return u["days"][step]
    if step == 12: return [tuple(u["ties"][0][:2])]
    return [(t[0], t[1]) if step % 2 == 0 else (t[1], t[0]) for t in u["ties"]]
def pending(g):
    u = ucl(g)
    if not u["on"] or u["step"] > 12: return None
    return next((f for f in fixtures(u) if g["club"] in f), None)
def quick(u, h, a):
    k = (u["info"][h][0] + 1.5) / u["info"][a][0]
    return (sum(random.random() < .16 * k ** 8 for _ in range(8)), sum(random.random() < .16 / k ** 8 for _ in range(8)))
def advance(g, result=None):
    u = g["ucl"]; step, me = u["step"], g["club"]; win = []
    for h, a in fixtures(u):
        x, y = result if result and me in (h, a) else quick(u, h, a)
        if me in (h, a):
            u["log"].append(f"{stage(step).capitalize()}: {h} {x}:{y} {a}")
        if step < 6:
            for n, gf, ga, away in ((h, x, y, 0), (a, y, x, y)):
                r = u["tab"][n]; r[0] += 1; r[1] += 3 if gf > ga else gf == ga; r[2] += gf; r[3] += ga; r[4] += away
                if n == me: money(g); g["money"] += 200 if gf > ga else 70 if gf == ga else 0
        else:
            t = next(t for t in u["ties"] if h in t[:2])
            t[2] += x if h == t[0] else y; t[3] += y if h == t[0] else x
            if step % 2 == 1 or step == 12:
                w = t[0] if t[2] > t[3] else t[1] if t[3] > t[2] else random.choice(t[:2])
                if t[2] == t[3] and me in t[:2]: u["log"].append(f"Дополнительное время и пенальти: дальше {w}")
                win.append(w)
    u["step"] += 1
    def pairs(lst, prize):
        if me in [n for p in lst for n in p]: money(g); g["money"] += prize
        u["ties"] = [[a, b, 0, 0] for a, b in lst]
    if step == 5:
        t = standings(u); u["seeds"] = t[:4]
        low = random.sample(t[10:12], 2) + random.sample(t[8:10], 2); high = t[4:8]
        pairs([(low[i], high[i]) for i in range(4)], 300)  # ответный матч дома у посеянных
    elif step == 7: pairs([(win[i], u["seeds"][i]) for i in (0, 3, 1, 2)], 500)
    elif step == 9: pairs([(win[0], win[1]), (win[2], win[3])], 700)
    elif step == 11: pairs([(win[0], win[1])], 1000)
    elif step == 12:
        u["winner"] = win[0]; news(g, f"Лигу чемпионов выигрывает {win[0]}")
        if win[0] == me: money(g); g["money"] += 1500
def catch_up(g):
    u = ucl(g)
    while u["on"] and u["step"] <= 12 and g["round"] >= at(g)[u["step"]] and not pending(g): advance(g)
def due_ucl(g):
    u = ucl(g)
    return bool(pending(g)) and g["round"] >= at(g)[u["step"]]

def guests(g, on):  # составы зарубежных соперников существуют только во время матча
    for n in [n for n in g["squads"] if n in FOREIGN and n not in CLUBS]: del g["squads"][n]
    if on:
        for n in on:
            if n in FOREIGN and n not in CLUBS:
                sq = []
                for i, pos in enumerate("ВВЗЗЗЗЗППППППННН"):
                    p = {"name": f"{n} №{i + 1}", "pos": pos, "r": FOREIGN[n][0] + random.randint(-4, 3), "fit": 100, "inj": 0, "ban": 0}
                    complete(p); sq.append(p)
                g["squads"][n] = sq

due = lambda g: False  # старый кубок выключен
def euro(g): return {"name": None, "stage": 0, "alive": [], "log": [], "season": g.get("season", 1)}

_pr3 = main.play_round
def play_round(g):
    m = g["match"]
    if m.get("uwcl"):
        h, a = m["s"]; res = (h["goals"], a["goals"])
        advance(g, res); g["last"]["round"] = g["round"]; g["match"] = None; guests(g, None)
        for p in g["squads"][g["club"]]: p["fit"] = min(100, p["fit"] + 20)
    else:
        g["reply"] = ""; _pr3(g); market_round(g)
    catch_up(g)
main.play_round = play_round

_a3, _v3 = act, view
def act(ud, cmd, arg):
    g = ud.get("g")
    if not g: return _a3(ud, cmd, arg)
    ensure(g); g.setdefault("bids", [])
    if cmd in ("scout", "youth", "take", "reject", "ask", "buy"): return
    if cmd in ("offer", "loanout", "accept", "decline", "counter", "lyes", "lno", "pyes", "pno"):
        if not g["match"]: market_act(g, cmd, arg)
        return
    if cmd == "aloan" and not g["match"] and arg.isdigit() and int(arg) < len(g["acad"]):
        p = g["acad"][int(arg)]
        clubs = [c for c in CLUBS if c != g["club"] and min((x["r"] for x in g["squads"][c] if x["pos"] == p["pos"]), default=99) - 8 <= p["r"]]
        if p["age"] >= 17 and clubs: p["away"] = random.choice(clubs); g["reply"] = f"{p['away']} берёт в аренду {p['name']}."
        else: g["reply"] = f"Ни один клуб пока не заинтересован: {p['name']}."
        return
    if cmd == "play" and not g["match"] and g["round"] <= len(g["rounds"]) and due_ucl(g):
        h, a = pending(g); guests(g, (h, a))
        g["match"] = main.new_match(g, h, a); g["match"]["uwcl"] = True
        return
    if cmd == "season" and not g["match"] and g["round"] >= len(g["rounds"]):
        if due_ucl(g): g["reply"] = "Сначала доиграйте Лигу чемпионов."; return
        g["loanlist"], g["talks"], g["loanbids"], g["pitch"] = [], {}, [], []
    _a3(ud, cmd, arg)
def view(ud):
    out = _v3(ud); g = ud.get("g")
    out["leagues"] = LEAGUE
    if not g: return out
    v = out["g"]; u = ucl(g); catch_up(g)
    v["market"] = [r for r in v["market"] if r[0] in CLUBS]
    nxt = pending(g)
    v.update(counter=None, inbox=bids(g), bids=[], loanbids=g.get("loanbids", []), pitch=g.get("pitch", []), loanlist=g.get("loanlist", []),
             talks=[[t["club"], n, t["ask"], t["patience"]] for n, t in g.get("talks", {}).items() if t["patience"] > 0 and t["season"] == g.get("season", 1)],
             ucl={"on": u["on"], "due": not g["match"] and due_ucl(g), "next": nxt, "stage": stage(min(u["step"], 12)), "after": at(g)[min(u["step"], 12)],
                  "table": [[n, *u["tab"][n]] for n in standings(u)] if u["on"] else [], "ties": u["ties"] if u["step"] >= 6 else [], "log": u["log"], "winner": u["winner"]})
    return out
