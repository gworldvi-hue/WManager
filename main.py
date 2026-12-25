import copy, random
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as M
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, PicklePersistence
import config
from data import CLUBS

TACTICS = {"def": ("Оборона", .75, .7), "bal": ("Баланс", 1, 1), "att": ("Атака", 1.3, 1.3), "press": ("Прессинг", 1.2, 1.05)}
FORMS = {"4-3-3": (4, 3, 3), "4-4-2": (4, 4, 2), "3-5-2": (3, 5, 2), "5-3-2": (5, 3, 2)}
SAY = {
 "goal": ["ГО-О-О-ОЛ! {p}! Какой удар, вы только посмотрите!", "{p}! Есть! Сетка трепещет, трибуны сходят с ума!"],
 "save": ["{p} бьёт — а вратарь тащит! Фантастика!", "Опаснейший удар, {p}! Голкипер на месте!"],
 "miss": ["{p} пробивает… мимо! Эх, какой был момент!", "{p} — выше ворот. Торопиться не надо было!"],
 "pass": ["{p} режет оборону чудесной передачей.", "{p} неторопливо дирижирует игрой."],
 "tackle": ["{p} — чистейший отбор!", "Подкат {p}, мяч отвоёван. Умница!"],
 "corner": ["Угловой! {p} идёт подавать.", "Штрафной в опасной зоне, у мяча {p}."],
}

def best_xi(players, form):
    free = [p for p in players if not p["inj"] and not p["ban"]]
    free.sort(key=lambda p: p["r"] * (.5 + p["fit"] / 200), reverse=True)
    xi = []
    for pos, n in zip("ВЗПН", (1,) + FORMS[form]):
        xi += [p for p in free if p["pos"] == pos][:n]
    xi += [p for p in free if p not in xi][:11 - len(xi)]
    return xi

def new_game(club):
    names = list(CLUBS)
    rot, rounds = names[:], []
    for _ in range(len(names) - 1):
        rounds.append([(rot[i], rot[-1 - i]) for i in range(len(rot) // 2)])
        rot.insert(1, rot.pop())
    rounds += [[(b, a) for a, b in r] for r in rounds]
    return {"club": club, "squads": {n: copy.deepcopy(CLUBS[n]["players"]) for n in names},
            "table": {n: [0, 0, 0, 0] for n in names},  # игры, очки, забито, пропущено
            "rounds": rounds, "round": 0, "morale": 70, "tac": "bal", "form": "4-3-3", "match": None}

def side(g, name):
    mine = name == g["club"]
    return {"name": name, "xi": best_xi(g["squads"][name], g["form"] if mine else "4-3-3"),
            "tac": g["tac"] if mine else random.choice(list(TACTICS)), "goals": 0, "xg": 0.0,
            "shots": 0, "target": 0, "poss": 0, "yellow": [], "off": []}

def new_match(g, home, away):
    return {"min": 0, "s": [side(g, home), side(g, away)], "marks": {}, "subs": 0}

def power(g, m, i):
    s = m["s"][i]
    base = sum(p["r"] * (.7 + .3 * p["fit"] / 100) for p in s["xi"]) / 11  # меньшинство ослабляет
    if i == 0: base *= 1.05  # родные стены
    if s["name"] == g["club"]: base *= .93 + g["morale"] / 1000
    return base

def mark(m, p, d):
    m["marks"][p["name"]] = m["marks"].get(p["name"], 6.0) + d

def pick(xi, weights):
    return random.choices(xi, [weights[p["pos"]] * p["r"] for p in xi])[0]

def injure(g, m, i, p, log):
    s = m["s"][i]
    p["inj"] = random.randint(1, 3)
    s["xi"].remove(p); s["off"].append(p["name"])
    log.append(f"🚑 {p['name']} не может продолжать.")
    bench = [x for x in g["squads"][s["name"]] if x not in s["xi"] and x["name"] not in s["off"] and not x["inj"] and not x["ban"]]
    if bench and (s["name"] != g["club"] or m["subs"] < config.MAX_SUBS):
        new = max(bench, key=lambda x: (x["pos"] == p["pos"], x["r"]))
        s["xi"].append(new)
        if s["name"] == g["club"]: m["subs"] += 1
        log.append(f"🔁 Вместо неё выходит {new['name']}.")

def minute(g, m, log):
    m["min"] += 1
    t = m["min"]
    pw = [power(g, m, 0) ** 6, power(g, m, 1) ** 6]
    i = 0 if random.random() < pw[0] / sum(pw) else 1
    s, o = m["s"][i], m["s"][1 - i]
    s["poss"] += 1
    for side_ in m["s"]:
        for p in side_["xi"]:
            drain = .5 if side_["tac"] == "press" else .3
            p["fit"] = max(30, p["fit"] - drain)
    atk, opp = TACTICS[s["tac"]][1], TACTICS[o["tac"]][2]
    x = random.random()
    say = lambda k, p: log.append(f"{t}' " + random.choice(SAY[k]).format(p=p["name"]) + f" ({s['name']})")
    if x < .13 * atk * opp:
        p = pick(s["xi"], {"В": .01, "З": 1, "П": 3, "Н": 7})
        pen = random.random() < .02
        xg = .76 if pen else random.choice([.04, .07, .1, .15, .3, .45])
        if pen: log.append(f"{t}' 🎯 ПЕНАЛЬТИ! VAR подтверждает фол в штрафной.")
        s["shots"] += 1; s["xg"] += xg
        keeper = next((k for k in o["xi"] if k["pos"] == "В"), o["xi"][0])
        chance = xg * (1 + (p["r"] - keeper["r"]) / 50)
        if random.random() < chance:
            s["target"] += 1; say("goal", p)
            if random.random() < .15:
                log.append("📺 VAR проверяет эпизод…")
                if random.random() < .35:
                    log.append(random.choice(["❌ Офсайд! Гол отменён.", "❌ Игра рукой в атаке. Гола нет!"])); return
                log.append("✅ Всё чисто, гол засчитан!")
            s["goals"] += 1; mark(m, p, 1.2); mark(m, keeper, -.3)
            log.append(f"⚽ {m['s'][0]['name']} {m['s'][0]['goals']}:{m['s'][1]['goals']} {m['s'][1]['name']}")
        elif random.random() < .4:
            s["target"] += 1; say("save", p); mark(m, keeper, .35)
        else:
            say("miss", p); mark(m, p, -.1)
    elif x < .27:
        d = pick(o["xi"], {"В": .05, "З": 5, "П": 3, "Н": 1})
        log.append(f"{t}' Фол, {d['name']} ({o['name']}).")
        c = random.random()
        second = c < .2 and d["name"] in o["yellow"]
        if c > .99 or second:
            d["ban"] = 1; o["xi"].remove(d); o["off"].append(d["name"]); mark(m, d, -1.5)
            log.append(f"🟥 {d['name']} удалена! Команда в меньшинстве!")
        elif c < .2:
            o["yellow"].append(d["name"]); mark(m, d, -.3); log.append(f"🟨 Предупреждение: {d['name']}.")
    elif x < .275:
        injure(g, m, i, random.choice(s["xi"]), log)
    elif x < .40:
        kind = random.choice(["pass", "pass", "tackle", "corner"])
        p = pick(s["xi"], {"В": .1, "З": 3 if kind == "tackle" else 1, "П": 4, "Н": 2})
        say(kind, p); mark(m, p, .1)

def finish(g, m):
    for i in (0, 1):
        s, o = m["s"][i], m["s"][1 - i]
        row = g["table"][s["name"]]
        row[0] += 1; row[2] += s["goals"]; row[3] += o["goals"]
        row[1] += 3 if s["goals"] > o["goals"] else int(s["goals"] == o["goals"])
        if s["name"] == g["club"]:
            diff = s["goals"] - o["goals"]
            g["morale"] = max(30, min(100, g["morale"] + (8 if diff > 0 else -8 if diff < 0 else 0)))

def report(m):
    h, a = m["s"]
    total = h["poss"] + a["poss"]
    hp = round(100 * h["poss"] / total)
    lines = [f"🏁 {h['name']} {h['goals']}:{a['goals']} {a['name']}",
             f"xG: {h['xg']:.2f} — {a['xg']:.2f}", f"Владение: {hp}% — {100 - hp}%",
             f"Удары (в створ): {h['shots']} ({h['target']}) — {a['shots']} ({a['target']})"]
    for s in m["s"]:
        lines.append(f"\n{s['name']}:\n" + "\n".join(
            f"  {p['name']} {min(10, m['marks'].get(p['name'], 6.0)):.1f}" for p in s["xi"]))
    best = max(m["marks"], key=m["marks"].get, default="—")
    lines.append(f"\n⭐ Лучший игрок матча: {best}")
    return "\n".join(lines)

def play_round(g):
    """Завершает тур: остальные матчи, восстановление, травмы и дисквалификации."""
    m = g["match"]
    before = {id(p): (p["inj"], p["ban"]) for sq in g["squads"].values() for p in sq}
    for s in m["s"]:  # травмы и баны этого матча действуют со следующего тура
        for p in g["squads"][s["name"]]:
            if p["name"] in s["off"]: before[id(p)] = (0, 0)
    finish(g, m)
    for home, away in g["rounds"][g["round"]]:
        if g["club"] not in (home, away):
            other = new_match(g, home, away)
            while other["min"] < 90: minute(g, other, [])
            finish(g, other)
    for sq in g["squads"].values():
        for p in sq:
            inj, ban = before[id(p)]
            if inj: p["inj"] -= 1
            if ban: p["ban"] = 0
            p["fit"] = min(100, p["fit"] + 35)
    g["round"] += 1; g["match"] = None

MENU = M([[B("▶️ Матч", callback_data="play"), B("👥 Состав", callback_data="squad")],
          [B("📋 Тактика", callback_data="tac"), B("🏆 Таблица", callback_data="table")]])
LIVE = M([[B("⏩ Дальше", callback_data="next")],
          [B("📋 Тактика", callback_data="tac"), B("🔁 Замена", callback_data="sub")]])

async def start(update, ctx):
    kb = [[B(n, callback_data=f"club:{n}")] for n in CLUBS]
    await update.message.reply_text("⚽ Женский футбольный менеджер\nВыберите клуб (Суперлига Англии). Прежняя карьера будет стёрта.", reply_markup=M(kb))

async def click(update, ctx):
    q = update.callback_query
    await q.answer()
    cmd, _, arg = q.data.partition(":")
    g = ctx.user_data.get("g")
    send = lambda text, kb=None: q.message.reply_text(text[-4000:], reply_markup=kb)
    if cmd == "club":
        g = ctx.user_data["g"] = new_game(arg)
        return await send(f"Вы — главный тренер клуба «{arg}». Стадион: {CLUBS[arg]['stadium']}, {CLUBS[arg]['city']}.", MENU)
    if not g: return await send("Начните с /start")
    m = g["match"]
    back = LIVE if m else MENU
    mine = next(s for s in m["s"] if s["name"] == g["club"]) if m else None
    if cmd == "squad":
        rows = [f"{p['pos']} {p['name']} — {p['r']}, свежесть {p['fit']:.0f}%" + (" 🚑" if p["inj"] else "") + (" 🟥" if p["ban"] else "") for p in g["squads"][g["club"]]]
        await send(f"Мораль: {g['morale']}\n" + "\n".join(rows), back)
    elif cmd == "table":
        rows = sorted(g["table"].items(), key=lambda x: (x[1][1], x[1][2] - x[1][3], x[1][2]), reverse=True)
        await send("Мини-лига: И | О | мячи\n" + "\n".join(f"{i}. {n}: {r[0]} | {r[1]} | {r[2]}-{r[3]}" for i, (n, r) in enumerate(rows, 1)), back)
    elif cmd == "tac":
        kb = [[B(v[0], callback_data=f"set:{k}") for k, v in TACTICS.items()]]
        if not m: kb.append([B(f, callback_data=f"form:{f}") for f in FORMS])
        await send(f"Сейчас: {TACTICS[g['tac']][0]}, {g['form']}", M(kb))
    elif cmd in ("set", "form"):
        g["tac" if cmd == "set" else "form"] = arg
        if m: mine["tac"] = g["tac"]
        await send("Принято!", back)
    elif cmd in ("sub", "out", "in") and m:
        if m["subs"] >= config.MAX_SUBS: return await send("Замены закончились.", LIVE)
        squad_ = g["squads"][g["club"]]
        if cmd == "sub":
            kb = [[B(f"⬇️ {p['name']} {p['fit']:.0f}%", callback_data=f"out:{squad_.index(p)}")] for p in mine["xi"]]
            await send("Кого меняем?", M(kb))
        elif cmd == "out":
            kb = [[B(f"⬆️ {p['pos']} {p['name']} {p['r']}", callback_data=f"in:{arg}.{j}")] for j, p in enumerate(squad_)
                  if p not in mine["xi"] and p["name"] not in mine["off"] and not p["inj"] and not p["ban"]]
            await send("Кто выходит?", M(kb))
        else:
            old, new = (squad_[int(x)] for x in arg.split("."))
            if old not in mine["xi"] or new in mine["xi"] or new["name"] in mine["off"]: return await send("Кнопка устарела.", LIVE)
            mine["xi"][mine["xi"].index(old)] = new
            mine["off"].append(old["name"]); m["subs"] += 1
            await send(f"🔁 {old['name']} ➡️ {new['name']}", LIVE)
    elif cmd == "play":
        if m: return await send("Матч уже идёт.", LIVE)
        if g["round"] >= len(g["rounds"]): return await send("Сезон окончен! Новый — /start", MENU)
        home, away = next(x for x in g["rounds"][g["round"]] if g["club"] in x)
        g["match"] = new_match(g, home, away)
        await send(f"Тур {g['round'] + 1}. {home} — {away}\nСтадион «{CLUBS[home]['stadium']}». Добрый вечер, дорогие друзья футбола!", LIVE)
    elif cmd == "next" and m:
        log, end = [], min(90, m["min"] + config.SEGMENT)
        while m["min"] < end: minute(g, m, log)
        h, a = m["s"]
        log.append(f"\n⏱ {m['min']}' — {h['name']} {h['goals']}:{a['goals']} {a['name']}")
        await send("\n".join(log), LIVE if end < 90 else None)
        if end >= 90:
            text = report(m); play_round(g)
            await send(text, MENU)

def main():
    if not config.TOKEN: raise SystemExit("Задайте переменную окружения BOT_TOKEN")
    app = Application.builder().token(config.TOKEN).persistence(PicklePersistence(config.SAVE_FILE)).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(click))
    app.run_polling()

if __name__ == "__main__":
    main()
