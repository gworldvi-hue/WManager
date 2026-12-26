# Еврокубки, переговоры и аренды. Выполняется после career.py
AT = [5, 12, 19]                       # после каких туров играются матчи еврокубка
PAY = {"Лига чемпионов": [400, 600, 1500], "Кубок Европы": [200, 300, 700]}
STAGE = ["1/4 финала", "1/2 финала", "Финал"]

def euro(g):
    s = g.get("season", 1)
    if g.get("euro", {}).get("season") == s: return g["euro"]
    pos = g["past"][-1][1] if g.get("past") else target(g)
    name = "Лига чемпионов" if pos <= 3 else "Кубок Европы" if pos <= 6 else None
    alive = []
    if name and g["round"] <= AT[0]:
        for lg in ("Суперлига", "Бундеслига"):
            r = sorted((n for n in CLUBS if LEAGUE[n] == lg and n != g["club"]), key=lambda n: power_now(g, n), reverse=True)
            alive += r[:4] if name == "Лига чемпионов" else r[4:8]
        alive[3 if LEAGUE[g["club"]] == "Суперлига" else 7] = g["club"]
        random.shuffle(alive)
    g["euro"] = {"season": s, "name": name if alive else None, "stage": 0, "alive": alive, "log": []}
    return g["euro"]
def due(g):
    e = euro(g)
    return bool(e["name"]) and e["stage"] < 3 and g["club"] in e["alive"] and g["round"] >= AT[e["stage"]]
def pair(g):
    a = g["euro"]["alive"]; i = a.index(g["club"]) // 2 * 2
    return a[i:i + 2]

def euro_end(g):
    e, m, win = g["euro"], g["match"], []
    for i in range(0, len(e["alive"]), 2):
        h, a = e["alive"][i:i + 2]
        if g["club"] in (h, a): t = m
        else:
            t = main.new_match(g, h, a)
            while t["min"] < 90: main.minute(g, t, [])
        x, y = t["s"][0]["goals"], t["s"][1]["goals"]
        w = h if x > y else a if y > x else random.choice((h, a))
        win.append(w)
        if t is m:
            e["log"].append(f"{STAGE[e['stage']]}: {h} {x}:{y} {a}" + (f" (по пенальти {w})" if x == y else ""))
            if w == g["club"]: money(g); g["money"] += PAY[e["name"]][e["stage"]]
    if e["stage"] == 2 and win[0] == g["club"]: news(g, f"🏆 {g['club']}: победа в турнире «{e['name']}»!")
    e["alive"], e["stage"] = win, e["stage"] + 1
    for p in g["squads"][g["club"]]: p["fit"] = min(100, p["fit"] + 20)
    g["last"]["round"] = g["round"]; g["match"] = None

_pr = main.play_round
def play_round(g):
    if g["match"].get("euro"): euro_end(g)
    else: _pr(g)
main.play_round = play_round

def ranked(g, club): return sorted(g["squads"][club], key=lambda p: -p["r"])
def asking(g, club, p):  # None — игрок не продаётся
    i = ranked(g, club).index(p)
    if i < 5 or not spare(g["squads"][club], p): return None
    k = (1.5 if i < 11 else 1.1) * (.95 + zlib.crc32(p["name"].encode()) % 20 / 100)
    if power_now(g, club) - power_now(g, g["club"]) > 4: k *= 1.2
    return int(value(p) * k)

def deal(g, cmd, arg):
    squad, me = g["squads"][g["club"]], g["club"]
    money(g)
    if not window(g): g["reply"] = "Трансферное окно закрыто."; return
    if cmd == "loanout":
        if not arg.isdigit() or int(arg) >= len(squad): return
        p = squad[int(arg)]
        if p.get("loan") or not spare(squad, p): g["reply"] = "Этого игрока отдать нельзя."; return
        club = random.choice([n for n in CLUBS if n != me])
        squad.remove(p); g["squads"][club].append(p); p["loan"] = me
        g["money"] += value(p) // 10; g["reply"] = f"{p['name']} уходит в аренду: {club}."
        return
    part = arg.split("|")
    if len(part) < 2 or part[0] == me or part[0] not in g["squads"]: return
    club, name = part[:2]
    src = g["squads"][club]
    p = next((x for x in src if x["name"] == name), None)
    if not p or p.get("loan") or len(squad) >= 28: g["reply"] = "Сделка невозможна."; return
    if cmd == "loan":
        fee = value(p) * 15 // 100
        if ranked(g, club).index(p) < 13 or not spare(src, p): g["reply"] = f"{club}: в аренду не отдаём, она нужна нам самим."
        elif g["money"] < fee: g["reply"] = f"Не хватает денег: аренда стоит €{fee}K."
        else:
            g["money"] -= fee; src.remove(p); squad.append(p); p["loan"] = club
            g["reply"] = f"{p['name']} в аренде до конца сезона (€{fee}K)."
        return
    if len(part) < 3 or not part[2].isdigit(): return
    offer, ask = int(part[2]), asking(g, club, p)
    key = f"{g.get('season', 1)}|{name}"
    no = g.setdefault("refused", {})
    if ask is None: g["reply"] = f"{club}: {name} не продаётся."
    elif no.get(key, 0) >= 3: g["reply"] = f"{club} прекратил переговоры до следующего сезона."
    elif offer > g["money"]: g["reply"] = "Столько денег в клубе нет."
    elif offer >= ask:
        g["money"] -= offer; src.remove(p); squad.append(p); g["reply"] = f"Сделка! {name} переходит за €{offer}K."
        g.setdefault("deals", []).insert(0, [g.get("season", 1), "Покупка", name, offer])
    else:
        no[key] = no.get(key, 0) + 1
        g["reply"] = f"{club}: готовы говорить о €{ask}K." if offer >= ask * .8 else f"{club}: предложение слишком низкое."

_a, _v = act, view
def act(ud, cmd, arg):
    g = ud.get("g")
    if not g: return _a(ud, cmd, arg)
    ensure(g)
    if cmd in ("offer", "loan", "loanout"):
        if not g["match"]: deal(g, cmd, arg)
        return
    if cmd == "buy": return
    if cmd == "play" and not g["match"] and due(g):
        g["match"] = main.new_match(g, *pair(g)); g["match"]["euro"] = True
        return
    if cmd == "sell" and arg.isdigit():
        squad = g["squads"][g["club"]]
        if int(arg) < len(squad) and squad[int(arg)].get("loan"): return
    if cmd == "season" and not g["match"] and g["round"] >= len(g["rounds"]):
        for club, sq in g["squads"].items():  # возвращаем арендованных
            for p in list(sq):
                if p.get("loan"): sq.remove(p); g["squads"][p.pop("loan")].append(p)
    _a(ud, cmd, arg)
def view(ud):
    out = _v(ud); g = ud.get("g")
    if g:
        e = euro(g)
        out["g"].update(reply=g.get("reply", ""), euro={"name": e["name"], "log": e["log"], "due": not g["match"] and due(g),
                        "next": pair(g) if e["name"] and e["stage"] < 3 and g["club"] in e["alive"] else None,
                        "after": AT[min(e["stage"], 2)]})
    return out
