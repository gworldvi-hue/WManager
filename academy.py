# Все игроки продаются, предложения ИИ, расширенная академия. Выполняется после extra.py
TRAITS = {"Трудяга": "растёт быстрее", "Самородок": "высокий потенциал", "Лидер": "помогает команде U19",
          "Хрупкая": "на усиленном плане бывают травмы", "Обычная": "без особенностей"}

def asking(g, club, p):
    i = ranked(g, club).index(p)
    k = (2.5 if i < 5 else 1.5 if i < 11 else 1.1) * (.95 + zlib.crc32(p["name"].encode()) % 20 / 100)
    if not spare(g["squads"][club], p): k *= 1.3
    return int(value(p) * k)

def refill(g, club):  # ИИ-клуб закрывает дыры молодыми
    sq = g["squads"][club]
    for pos, need in zip("ВЗПН", (2, 4, 4, 2)):
        while sum(x["pos"] == pos for x in sq) < need:
            sq.append(newgen(g, pos, 64, 18, 76))

def trait(g, p):
    if "trait" in p: return p
    p["trait"] = random.choice(list(TRAITS)); p.setdefault("st", [0, 0]); p["hist"] = [p["r"]]
    if p["trait"] == "Самородок": p["pot"] = min(96, p["pot"] + 6)
    return p

def bids(g):
    g["bids"] = [b for b in g.get("bids", []) if b["till"] > g["round"] and window(g)
                 and any(p["name"] == b["name"] and not p.get("loan") for p in g["squads"][g["club"]])]
    return g["bids"]
def new_bid(g):
    mine_ = [p for p in g["squads"][g["club"]] if not p.get("loan")]
    if len(mine_) <= 14 or len(bids(g)) >= 3 or not window(g) or random.random() > .45: return
    p = random.choices(mine_, [max(1, p["r"] - 65) ** 2 for p in mine_])[0]
    if any(b["name"] == p["name"] for b in g["bids"]): return
    club = random.choice([n for n in CLUBS if n != g["club"]])
    top = int(value(p) * random.uniform(1.05, 1.8))
    g["bids"].append({"club": club, "name": p["name"], "sum": int(top * random.uniform(.65, .85)),
                      "top": top, "till": g["round"] + 3, "note": ""})
    news(g, f"📨 {club} предлагает €{g['bids'][-1]['sum']}K за {p['name']}")
def sell_to(g, b):
    sq = g["squads"][g["club"]]
    p = next(x for x in sq if x["name"] == b["name"])
    if len(sq) <= 14: g["reply"] = "В составе должно остаться минимум 14 игроков."; return
    sq.remove(p); g["squads"][b["club"]].append(p); money(g); g["money"] += b["sum"]; g["bids"].remove(b)
    g.setdefault("deals", []).insert(0, [g.get("season", 1), "Продажа", p["name"], b["sum"]])
    g["reply"] = f"{p['name']} продана в {b['club']} за €{b['sum']}K."

def youth_match(g):
    team = [trait(g, p) for p in g["acad"] if not p.get("away") and not p.get("hurt")]
    for p in g["acad"]:
        if p.get("hurt"): p["hurt"] -= 1
    if len(team) < 3: return
    lv = lv_of(g)["academy"]
    power = sum(p["r"] for p in team) / len(team) + lv + sum(p["trait"] == "Лидер" for p in team)
    a = sum(random.random() < .25 + (power - 62) / 100 for _ in range(6)); b = sum(random.random() < .28 for _ in range(6))
    for p in team: p["st"][0] += 1
    for _ in range(a):
        random.choices(team, [{"В": .01, "З": 1, "П": 3, "Н": 6}[p["pos"]] for p in team])[0]["st"][1] += 1
    g["youth_log"] = ([f"Тур {g['round']}: U19 {a}:{b} соперник"] + g.get("youth_log", []))[:5]
    for p in team:
        hard = p.get("plan") == "hard"
        chance = (.12 if a > b else .06) + (.15 if hard else 0) + (.12 if p["trait"] == "Трудяга" else 0)
        if p["r"] < p["pot"] and random.random() < chance: p["r"] += 1
        if hard and random.random() < (.12 if p["trait"] == "Хрупкая" else .03): p["hurt"] = 3
        p["hist"] = (p["hist"] + [p["r"]])[-6:]

_round2 = main.play_round
def play_round(g):
    euro_match = g["match"].get("euro")
    _round2(g)
    if not euro_match:
        ensure(g); youth_match(g); new_bid(g); g.pop("counter", None)
main.play_round = play_round

_a2, _v2 = act, view
def act(ud, cmd, arg):
    g = ud.get("g")
    if not g: return _a2(ud, cmd, arg)
    ensure(g); g.setdefault("bids", [])
    if cmd in ("take", "reject", "ask", "scout", "plan", "aloan", "promote", "release") and g["match"]: return
    a = arg.split("|")
    if cmd in ("take", "reject", "ask"):
        if not a[0].isdigit() or int(a[0]) >= len(bids(g)): return
        b = g["bids"][int(a[0])]
        if cmd == "take": sell_to(g, b)
        elif cmd == "reject": g["bids"].remove(b)
        else:
            want = b["sum"] * int(a[1]) // 100
            if want <= b["top"]: b["sum"] = want; sell_to(g, b)
            elif b["sum"] < b["top"]: b["sum"] = b["top"]; b["note"] = "Это окончательная цена."
            else: g["bids"].remove(b); g["reply"] = f"{b['club']} отказывается от сделки."
        return
    if cmd == "scout":
        pos, deep = (a + ["", ""])[:2]
        cost, bonus = (500, 12) if deep == "2" else (200, 3)
        money(g); key = [g.get("season", 1), g["round"]]
        if pos in ("В", "З", "П", "Н") and g.get("scout") != key and g["money"] >= cost and len(g["acad"]) < 12:
            g["money"] -= cost; g["scout"] = key
            p = prospect(g, bonus); p["pos"] = pos; g["acad"].append(trait(g, p))
            g["reply"] = f"Скаут нашёл: {p['name']}, {p['age']} лет."
        return
    if cmd in ("plan", "aloan", "promote"):
        if not arg.isdigit() or int(arg) >= len(g["acad"]): return
        p = trait(g, g["acad"][int(arg)])
        if p.get("away"): return
        if cmd == "plan": p["plan"] = "" if p.get("plan") == "hard" else "hard"; return
        if cmd == "aloan":
            if p["age"] >= 17: p["away"] = random.choice([n for n in CLUBS if n != g["club"]])
            return
    if cmd in ("offer", "loan"):
        club = a[0]
        if club in g["squads"] and club != g["club"]:
            had = len(g["squads"][club])
            _a2(ud, cmd, arg)
            if len(g["squads"][club]) < had: refill(g, club)
            p = next((x for x in g["squads"][club] if len(a) > 2 and x["name"] == a[1]), None)
            g["counter"] = [club, a[1], asking(g, club, p)] if p and "готовы говорить" in g.get("reply", "") else None
            return
    if cmd == "season" and g["round"] >= len(g["rounds"]) and not g["match"]:
        for p in g["acad"]:
            if p.pop("away", None): p["r"] = min(p["pot"], p["r"] + random.randint(3, 7))
        g["bids"] = []; g["youth_log"] = []
    _a2(ud, cmd, arg)
def view(ud):
    g = ud.get("g")
    if g:
        ensure(g)
        for p in g["acad"]: trait(g, p)
    out = _v2(ud)
    if g:
        v = out["g"]
        v["market"] = [row[:5] + [len(g["squads"][g["club"]]) < 28] for row in v["market"]]
        spread = max(0, 4 - lv_of(g)["academy"])
        for p in v["acad"]:
            p["why"] = TRAITS[p["trait"]]
            p["range"] = f"{max(p['r'], p['pot'] - spread * 2)}–{min(96, p['pot'] + spread * 2)}"
        v.update(bids=bids(g), counter=g.get("counter"), youth_log=g.get("youth_log", []))
    return out
