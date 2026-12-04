"""
Competitive mode of the colour study: the same two forms, played as a game by one or two players on one keyboard.

Its answers are meant to be the forms' answers, so the game changes how answers are entered and rewarded, never what is
asked or what is stored:
  - the same photographs, outlines, questions and answer choices (Italian or English), asked one step at a time, every
    player on the same step: form 1, the colour, then whether the surface looks real; form 2, each image in turn
    (colour respected, then looks real), then the best, the second and the third image for colour, then for realism
    (the image left over is fourth). As in the forms, no two images share a rank;
  - every answer is stored exactly as the forms store them, under the player's participant code;
  - games add up to whole forms (P-30: only a complete form enters the results). Every game continues where each
    player's code stopped, in the forms' order: each round is the first item that no player of the game has answered,
    so that it is stored for everyone; when there is none (one player is further on), the first item still missing
    for some player, which the others answer for points only (their first answer stays). The three lengths are a
    twelfth, a sixth and a third of form 1 (30, 60, 120 of 360 photographs) and a ninth, a sixth and a third of
    form 2 (6, 9, 18 of 54 requests); the screens show each player's progress towards the whole form;
  - nothing shows anyone's answers during a game, neither the earlier participants' nor the other player's: only points
    and the running score.

Scoring. The questions have no right answer: they ask how people see a photograph. Points follow the peer truth serum
(Radanovic, Faltings and Jurca, 2016, ACM Transactions on Intelligent Systems and Technology 7(4)): an answer is worth
more the more often earlier participants gave it on this photograph COMPARED WITH how often it is given on any
photograph. Answering what one honestly sees is then the best strategy, whereas plain agreement with the majority
would reward guessing what others say (a common answer such as "gray" earns nothing for being common). With s the
ratio of the two frequencies (both smoothed, so that a handful of participants do not decide alone), an answer scores
100 * s / (1 + s): 50 when the photograph is no different from the others, more when the answer is typical of it, less
when it is not. A round scores the mean of its answers. Speed earns nothing.

The counts come from every answer in the private repository, forms and games alike, read again every five minutes, so
the scores follow new answers without anything to publish. Games are kept in <answers path>/competitive/games.json:
players (codes only), rounds, points, times, and the consent given at the start.

Once a game has started, it is played with the keyboard: after each round a one-second bar, then the next round by
itself; Esc twice ends the game, Enter on the last screen goes back to the menu. One player uses the left keys, or
clicks the answers with the mouse.

Leaderboards: the best games of each form, overall and of the day (the Italian day). Codes hidden in the admin part of
the leaderboard window (password ADMIN_PASSWORD) are left out of every leaderboard, and the places close up; they can
be shown again. <answers path>/competitive/hidden.json keeps the list and a log; the answers and the games stay as they
are. A game that takes the first place of a leaderboard, overall or of the day, ends with balloons and confetti.
"""
import base64
import io
import json
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import numpy as np
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
GAME = components.declare_component("game", path=str(ROOT / "game"))
COLOURS = ["black", "gray", "white", "red", "brown", "yellow", "blue", "green", "beige", "orange", "other"]
LETTERS = "ABCD"
RANKS = "1234"
ALPHA = 1.0                                   # weight of the overall frequency, in participants
ROUNDS = {1: (30, 60, 120), 2: (6, 9, 18)}    # short, normal, long: 1/12, 1/6, 1/3 of 360 photographs; 1/9, 1/6, 1/3
#                                               of 54 requests
MIN_ROUNDS = {1: 10, 2: 3}                    # to enter the leaderboard
FORM_KEY = {1: "form1", 2: "form2"}
ADMIN_PASSWORD = "fresco"                     # the admin part of the leaderboard window, where codes are hidden
RGBCMY = ["#ff4b4b", "#3ddc6a", "#4d8dff", "#22d3ee", "#f052f5", "#ffd60a"]   # the letters of "Colors"
try:                                          # the leaderboard of the day follows the Italian day
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Rome")
except Exception:                             # no time zone database: Italian winter time
    TZ = timezone(timedelta(hours=1))

TEXT = {
    "it": {
        "title": "Judge the AI with Colors",
        "subtitle": "Due giochi in modalità competitiva. Giocando raccogliete dati per la ricerca e ci aiutate a "
                    "capire se l'IA che ha modificato le foto si comporta bene.",
        "language": "Lingua", "form": "Modulo",
        "form1": "1 · Una foto alla volta: di che colore è la superficie? Sembra vera?",
        "form2": "2 · Quattro modifiche della stessa foto a confronto, con la richiesta",
        "players": "Giocatori", "two": "2 giocatori, sulla stessa tastiera", "one": "1 giocatore",
        "player": "Giocatore {k}", "new": "Nuovo: riceve un codice", "have": "Ha già un codice",
        "code": "Codice del giocatore {k} (6 caratteri)", "bad_code": "Un codice ha 6 lettere e cifre.",
        "codes_note": "Le risposte sono salvate con un codice, mai con il nome. A fine partita annotate il codice per "
                      "continuare un'altra volta.",
        "length": "Durata", "short": "Breve", "normal": "Normale", "long": "Lunga",
        "units": {1: "foto", 2: "richieste"},
        "full": "Il modulo completo ha {n} {u}. Ogni partita riprende da dove ogni giocatore era arrivato: giocando "
                "più partite con lo stesso codice lo si completa.",
        "progress": "{d} di {n} {u} fatte", "complete": "Modulo completato ✓",
        "consent": "Iniziando la partita, i giocatori acconsentono all'uso delle risposte, in forma anonima, per la "
                   "ricerca.",
        "start": "Inizia", "standard": "Modalità standard →",
        "credits": "Fotografie: contributori di Mapillary, CC BY-SA 4.0; le versioni modificate sono condivise con la "
                   "stessa licenza.",
        "same_codes": "I codici devono essere diversi.", "need_codes": "Scrivete il codice di ogni giocatore che ne ha già uno.",
        "nothing_left": "Questi codici hanno già completato il modulo: scegliete l'altro.", "no_code": "Non è stato possibile creare un codice: riprovate.",
        "board_btn": "🏆 Classifica", "board_title": "Classifica delle migliori partite", "form_tab": "Modulo {f}",
        "board_note": "Media dei punti per round, partite di almeno {k} round. ✓ = modulo completato.",
        "board_none": "Nessuna partita in classifica per ora.", "board_na": "La classifica non è disponibile in questo momento.",
        "cols": ["#", "Codice", "Media", "Round", "Data"], "cols_today": ["#", "Codice", "Media", "Round", "Ora"],
        "overall": "Classifica generale", "today": "Classifica di oggi ({d})",
        "today_none": "Nessuna partita in classifica oggi.",
        "admin": "🔒 Admin", "admin_pw": "Password", "admin_bad": "Password errata.",
        "admin_note": "Un codice nascosto non compare in nessuna classifica, e chi lo seguiva sale di un posto. Le "
                      "risposte e le partite restano salvate.",
        "admin_hide": "Codice da nascondere", "admin_place": "modulo {f}: {r}º ({m})", "hide": "Nascondi",
        "hidden_list": "Codici nascosti", "hidden_none": "Nessun codice nascosto.", "show": "Rendi visibile",
        "admin_empty": "Nessun codice in classifica.", "logout": "Esci dalla modalità admin",
        "admin_err": "Non è stato possibile salvare la modifica: riprovate.",
    },
    "en": {
        "title": "Judge the AI with Colors",
        "subtitle": "Two games in competitive mode. By playing you collect data for research and help us understand "
                    "whether the AI that edited the photographs behaves well.",
        "language": "Language", "form": "Form",
        "form1": "1 · One photograph at a time: what colour is the surface? Does it look real?",
        "form2": "2 · Four edits of the same photograph side by side, with the request",
        "players": "Players", "two": "2 players, on the same keyboard", "one": "1 player",
        "player": "Player {k}", "new": "New: gets a code", "have": "Already has a code",
        "code": "Player {k}'s code (6 characters)", "bad_code": "A code has 6 letters and digits.",
        "codes_note": "Answers are saved under a code, never under a name. Note the code at the end of the game to "
                      "continue another time.",
        "length": "Length", "short": "Short", "normal": "Normal", "long": "Long",
        "units": {1: "photographs", 2: "requests"},
        "full": "The whole form has {n} {u}. Each game continues where each player stopped: playing several games "
                "with the same code completes it.",
        "progress": "{d} of {n} {u} done", "complete": "Form complete ✓",
        "consent": "By starting the game, the players agree that the answers are used anonymously for research.",
        "start": "Start", "standard": "Standard mode →",
        "credits": "Photographs: Mapillary contributors, CC BY-SA 4.0; the edited versions are shared under the same "
                   "license.",
        "same_codes": "The codes must differ.", "need_codes": "Type the code of every player who already has one.",
        "nothing_left": "These codes have already completed the form: choose the other one.", "no_code": "No code could be made: try again.",
        "board_btn": "🏆 Leaderboard", "board_title": "Leaderboard of the best games", "form_tab": "Form {f}",
        "board_note": "Mean points per round, games of at least {k} rounds. ✓ = form complete.",
        "board_none": "No game on the leaderboard yet.", "board_na": "The leaderboard is not available right now.",
        "cols": ["#", "Code", "Mean", "Rounds", "Date"], "cols_today": ["#", "Code", "Mean", "Rounds", "Time"],
        "overall": "Overall leaderboard", "today": "Today's leaderboard ({d})",
        "today_none": "No game on the leaderboard today.",
        "admin": "🔒 Admin", "admin_pw": "Password", "admin_bad": "Wrong password.",
        "admin_note": "A hidden code is on no leaderboard, and whoever came after it moves up one place. The answers "
                      "and the games stay saved.",
        "admin_hide": "Code to hide", "admin_place": "form {f}: #{r} ({m})", "hide": "Hide",
        "hidden_list": "Hidden codes", "hidden_none": "No hidden code.", "show": "Show again",
        "admin_empty": "No code on the leaderboards.", "logout": "Leave admin mode",
        "admin_err": "The change could not be saved: try again.",
    },
}


# ------------------------------------------------------------------------------------------------------------ data
REQ_COLOUR = {"black": "black", "gray": "gr[ae]y", "white": "white", "red": "red", "brown": "brown", "yellow": "yellow",
              "blue": "blue", "green": "green", "beige": "beige", "orange": "orange"}


def request_colour(text):
    """The colour a form-2 request names (each of the 54 names exactly one), or None."""
    hits = [c for c, p in REQ_COLOUR.items() if re.search(rf"\b(?:{p})\b", text, re.I)]
    return hits[0] if len(hits) == 1 else None


@st.cache_data
def requests_it():
    return json.loads((DATA / "requests_it.json").read_text(encoding="utf-8"))


@st.cache_data(max_entries=64)
def image_uri(name):
    return "data:image/jpeg;base64," + base64.b64encode((DATA / "img" / name).read_bytes()).decode("ascii")


@st.cache_data(max_entries=64)
def outline_uri(image, mask):
    """The outline of the forms (the same edge and the same black-and-white dashes) as a transparent layer over the
    photograph, so that it can be shown and hidden without sending the photograph twice."""
    size = Image.open(DATA / "img" / image).size
    m = Image.open(DATA / "mask" / mask).convert("L")
    if m.size != size:
        m = m.resize(size, Image.NEAREST)
    edge = (np.asarray(m.filter(ImageFilter.MaxFilter(5))) > 127) & ~(np.asarray(m.filter(ImageFilter.MinFilter(3))) > 127)
    a = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    ys, xs = np.nonzero(edge)
    dash = ((xs + ys) // 6) % 2 == 0
    a[ys[dash], xs[dash]] = (255, 255, 255, 255)
    a[ys[~dash], xs[~dash]] = (0, 0, 0, 255)
    buf = io.BytesIO()
    Image.fromarray(a, "RGBA").save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


# ----------------------------------------------------------------------------------- what people answered so far
def crowd_from(files):
    """Counts of every stored answer ({path under the answers folder: bytes}), for the scores and the closing summary.
    meta/requested.json (private) gives the requested colour of the edited photographs, for the summary only."""
    meta = json.loads(files.get("meta/requested.json") or b"{}")
    req1, req2 = meta.get("form1", {}), meta.get("form2", {})
    f1, f2, who1, who2 = {}, {}, set(), set()
    tot_c, tot_r, yes = Counter(), Counter(), Counter()
    rank_tot = {"colour_rank": Counter(), "real_rank": Counter()}
    named, respected = {}, {}
    progress = {"form1": Counter(), "form2": Counter()}       # answers per participant code
    for rel, body in files.items():
        parts = rel.split("/")
        if len(parts) != 3 or parts[0] not in ("form1", "form2"):
            continue
        try:
            r = json.loads(body)
        except ValueError:
            continue
        if parts[0] == "form1":
            tid = r.get("trial")
            if not tid or r.get("colour") not in COLOURS or r.get("real") not in (0, 1):
                continue
            who1.add(parts[1])
            progress["form1"][parts[1]] += 1
            c = f1.setdefault(tid, {"n": 0, "colour": {}, "real": {"1": 0, "0": 0}})
            c["n"] += 1
            c["colour"][r["colour"]] = c["colour"].get(r["colour"], 0) + 1
            c["real"][str(r["real"])] += 1
            tot_c[r["colour"]] += 1
            tot_r[str(r["real"])] += 1
            if tid in req1:
                named.setdefault(req1[tid], Counter())[r["colour"]] += 1
        else:
            eid, a = r.get("edit"), r.get("answers") or {}
            if not eid or sorted(a) != list(LETTERS):
                continue
            who2.add(parts[1])
            progress["form2"][parts[1]] += 1
            e = f2.setdefault(eid, {"n": 0, "colour_ok": dict.fromkeys(LETTERS, 0), "real_ok": dict.fromkeys(LETTERS, 0),
                                    "colour_rank": {L: {} for L in LETTERS}, "real_rank": {L: {} for L in LETTERS}})
            e["n"] += 1
            for L, x in a.items():
                for q in ("colour_ok", "real_ok"):
                    e[q][L] += int(x[q])
                    yes[q] += int(x[q])
                for q in ("colour_rank", "real_rank"):
                    v = str(x[q])
                    e[q][L][v] = e[q][L].get(v, 0) + 1
                    rank_tot[q][v] += 1
                yes["n"] += 1
            if eid in req2:
                s = respected.setdefault(req2[eid], {"yes": 0, "n": 0})
                s["yes"] += sum(int(x["colour_ok"]) for x in a.values())
                s["n"] += len(a)
    n1, n2 = sum(tot_c.values()), yes["n"]
    return {"participants": {"form1": len(who1), "form2": len(who2)},
            "form1": {"prior_colour": {k: (tot_c[k] + 0.5) / (n1 + 0.5 * len(COLOURS)) for k in COLOURS},
                      "prior_real": (tot_r["1"] + 0.5) / (n1 + 1), "trials": f1},
            "form2": {"prior_yes": {q: (yes[q] + 0.5) / (n2 + 1) for q in ("colour_ok", "real_ok")},
                      "prior_rank": {q: {v: (rank_tot[q][v] + 0.5) / (n2 + 2) for v in RANKS}
                                     for q in ("colour_rank", "real_rank")}, "edits": f2},
            "summary": {"form1": {k: dict(v) for k, v in named.items()}, "form2": respected},
            "progress": {f: dict(c) for f, c in progress.items()}}


@st.cache_data(ttl=300, show_spinner=False)
def _crowd(_store, key):
    return crowd_from(_store.snapshot())


def crowd(ctx):
    s = ctx.store()
    return _crowd(s, s.key)


# --------------------------------------------------------------------------------------------------------- scoring
def points(count, n, prior):
    """Peer truth serum, bounded: s = (share on this item, smoothed) / (share on all items); 100 * s / (1 + s)."""
    s = ((count + ALPHA * prior) / (n + ALPHA)) / prior
    return int(round(100 * s / (1 + s)))


def table_f1(c, tid):
    p = c["form1"]
    t = p["trials"].get(tid, {"n": 0, "colour": {}, "real": {"1": 0, "0": 0}})
    yes = p["prior_real"]
    return {"colour": {k: points(t["colour"].get(k, 0), t["n"], p["prior_colour"][k]) for k in COLOURS},
            "real": {"1": points(t["real"].get("1", 0), t["n"], yes), "0": points(t["real"].get("0", 0), t["n"], 1 - yes)}}


def table_f2(c, eid):
    p = c["form2"]
    e = p["edits"].get(eid, {"n": 0, "colour_ok": dict.fromkeys(LETTERS, 0), "real_ok": dict.fromkeys(LETTERS, 0),
                             "colour_rank": {L: {} for L in LETTERS}, "real_rank": {L: {} for L in LETTERS}})
    n, out = e["n"], {}
    for q in ("colour_ok", "real_ok"):
        y = p["prior_yes"][q]
        out[q] = {L: {"1": points(e[q][L], n, y), "0": points(n - e[q][L], n, 1 - y)} for L in LETTERS}
    for q in ("colour_rank", "real_rank"):
        out[q] = {L: {v: points(e[q][L].get(v, 0), n, p["prior_rank"][q][v]) for v in RANKS} for L in LETTERS}
    return out


def score(form, table, a):
    """The points of one player's round, and of its parts (the mean of each question's answers)."""
    if form == 1:
        parts = {"colour": table["colour"][a["colour"]], "real": table["real"][str(a["real"])]}
    else:
        parts = {q: float(np.mean([table[q][L][str(a[q][L])] for L in LETTERS]))
                 for q in ("colour_ok", "real_ok", "colour_rank", "real_rank")}
    return round(float(np.mean(list(parts.values()))), 1), {k: round(v, 1) for k, v in parts.items()}


# ---------------------------------------------------------------------------------------------------------- rounds
def items(ctx, form):
    return [t["id"] for t in ctx.load("form1.json")["trials"]] if form == 1 else \
        [e["id"] for e in ctx.load("form2.json")["edits"]]


def next_item(ctx, g):
    """In the forms' order: the first item no player of the game has answered, so that it is stored for everyone; when
    there is none, the first one still missing for some player, which the others answer for points only. Playing on
    with the same code therefore completes the form, with no gaps left behind by a partner who was further on."""
    played, form = set(g["items"]), FORM_KEY[g["form"]]
    todo = [i for i in items(ctx, g["form"]) if i not in played]
    done = [ctx.done_set(form, p["id"]) for p in g["players"]]
    for want in (all, any):
        for i in todo:
            if want(i not in d for d in done):
                return i
    return None


def progress(ctx, form, code):
    """How many items of the form this code has answered, and how many there are."""
    its = items(ctx, form)
    return len(ctx.done_set(FORM_KEY[form], code) & set(its)), len(its)


def begin_round(ctx, g):
    """Choose the next item and fix its points table, so that the browser and the stored score agree."""
    g["current"] = next_item(ctx, g) if len(g["items"]) < g["rounds_planned"] else None
    if g["current"] is not None:
        c = crowd(ctx)
        g["table"] = table_f1(c, g["current"]) if g["form"] == 1 else table_f2(c, g["current"])


def payload(ctx, g):
    """What the browser needs for the current round: the images and the points table, no one's answers."""
    i = g["current"]
    if i is None:
        return None
    replay = [i in ctx.done_set(FORM_KEY[g["form"]], p["id"]) for p in g["players"]]     # answered before: points only
    if g["form"] == 1:
        t = next(t for t in ctx.load("form1.json")["trials"] if t["id"] == i)
        return {"item": i, "image": image_uri(t["image"]), "outline": outline_uri(t["image"], t["mask"]),
                "points": g["table"], "replay": replay}
    e = next(e for e in ctx.load("form2.json")["edits"] if e["id"] == i)
    return {"item": i, "request": requests_it()[i] if g["lang"] == "it" else e["request"],
            "colour": request_colour(e["request"]), "images": {k: image_uri(v) for k, v in e["images"].items()},
            "outline": outline_uri(e["images"]["ref"], e["mask"]), "points": g["table"], "replay": replay}


def valid(form, a):
    try:
        if form == 1:
            return a["colour"] in COLOURS and a["real"] in (0, 1)
        return all(sorted(a[q]) == list(LETTERS) and all(a[q][L] in (0, 1) for L in LETTERS)
                   for q in ("colour_ok", "real_ok")) and \
            all(sorted(a[q]) == list(LETTERS) and sorted(a[q][L] for L in LETTERS) == [1, 2, 3, 4]
                for q in ("colour_rank", "real_rank"))           # each rank to one image: no ties
    except (KeyError, TypeError):
        return False


def record(form, item, a, ms, utc):
    """One answer exactly as the forms store it."""
    if form == 1:
        return {"trial": item, "colour": a["colour"], "real": int(a["real"]), "ms": int(ms), "utc": utc}
    return {"edit": item, "answers": {L: {"colour_ok": int(a["colour_ok"][L]), "real_ok": int(a["real_ok"][L]),
                                          "colour_rank": int(a["colour_rank"][L]), "real_rank": int(a["real_rank"][L])}
                                      for L in LETTERS},
            "ms": int(ms), "utc": utc}


# ---------------------------------------------------------------------------------------------------- statistics
def game_record(g):
    return {"id": g["id"], "form": g["form"], "mode": "duo" if len(g["players"]) == 2 else "solo", "lang": g["lang"],
            "start_utc": g["start_utc"], "updated_utc": g["updated_utc"], "status": g["status"],
            "consent": g["consent"], "scoring": "peer truth serum, 100*s/(1+s)", "rounds_planned": g["rounds_planned"],
            "items": g["items"],
            "players": [{"id": p["id"], "new": p["new"], "points": p["points"], "parts": p["parts"], "ms": p["ms"],
                         "stored": p.get("stored", []),
                         "total": round(sum(p["points"]), 1),
                         "mean": round(float(np.mean(p["points"])), 1) if p["points"] else None}
                        for p in g["players"]]}


def keep(ctx, g):
    """Upsert this game in games.json; returns every game, for the leaderboard (None if the store failed)."""
    def put(data):
        return {"definition": "competitive mode of the colour study: one record per game; players by participant code; "
                              "the answers themselves are stored as the forms store them; a player's 'stored' lists "
                              "the items whose answers this game stored (the others were answered before, for points "
                              "only)",
                "games": [x for x in data.get("games", []) if x["id"] != g["id"]] + [game_record(g)]}
    try:
        return ctx.store().update_json("competitive/games.json", put)["games"]
    except Exception as e:                                  # the statistics never stop the game
        g["stats_error"] = type(e).__name__
        return None


def local_time(utc):
    """A game's time in Italy."""
    return datetime.fromisoformat(utc).astimezone(TZ)


def today():
    return datetime.now(TZ).date().isoformat()


def ranked(g, games, done=None, total=None, hidden=(), day=None):
    """Every leaderboard row of this game's form, best first: one per player per game of at least MIN_ROUNDS rounds;
    the codes in hidden left out, so that the places close up; with day, only the games of that Italian day.
    done: answers per code in this form, to tick the codes that have completed it. 'current' marks the rows of this
    game (the board at the end), 'player' the rows of this game's players in any game (the board at the start)."""
    form, rows, done = g["form"], [], done or {}
    codes = [p["id"] for p in g["players"]]
    for x in games or []:
        if x["form"] != form:
            continue
        when = local_time(x["updated_utc"])
        if day and when.date().isoformat() != day:
            continue
        for p in x["players"]:
            if len(p["points"]) >= MIN_ROUNDS[form] and p.get("id") and p["id"].lower() not in hidden:
                rows.append({"code": p["id"].upper(), "mean": p["mean"], "rounds": len(p["points"]),
                             "date": when.date().isoformat(), "time": when.strftime("%H:%M"),
                             "current": x["id"] == g["id"], "player": p["id"] in codes,
                             "complete": bool(total) and done.get(p["id"], 0) >= total})
    rows.sort(key=lambda r: (-r["mean"], -r["rounds"], r["date"], r["time"]))
    for k, r in enumerate(rows, 1):
        r["rank"] = k
    return rows


def leaderboard(g, games, done=None, total=None, hidden=(), day=None):
    """The top ten, this game's rows ('mine'), each player's best row so far ('best'), and how many rows there are."""
    rows = ranked(g, games, done, total, hidden, day)
    best = [r for r in (next((r for r in rows if r["code"] == p["id"].upper()), None) for p in g["players"]) if r]
    return {"top": rows[:10], "mine": [r for r in rows if r["current"]], "best": best, "of": len(rows),
            "min_rounds": MIN_ROUNDS[g["form"]]}


def hidden_codes(ctx):
    """The codes left out of every leaderboard (competitive/hidden.json); none if the file cannot be read."""
    try:
        return {c.lower() for c in ctx.store().read_json("competitive/hidden.json").get("hidden", [])}
    except Exception:
        return set()


def board(ctx, g, games, hidden=None):
    """The leaderboards of this game's form, overall and of the day, with the ✓ of the codes that have completed it.
    'celebrate' lists the leaderboards whose first place is now a row of this game."""
    c = crowd(ctx)                                          # counts up to five minutes old: this game's players live
    done = dict(c.get("progress", {}).get(FORM_KEY[g["form"]], {}))
    total = len(items(ctx, g["form"]))
    for p in g["players"]:
        done[p["id"]] = max(done.get(p["id"], 0), progress(ctx, g["form"], p["id"])[0])
    hidden, day = hidden_codes(ctx) if hidden is None else hidden, today()
    out = {"all": leaderboard(g, games, done, total, hidden), "today": leaderboard(g, games, done, total, hidden, day),
           "day": day}
    out["celebrate"] = [{"code": out[k]["top"][0]["code"], "board": k} for k in ("all", "today")
                        if out[k]["top"] and out[k]["top"][0]["current"]]
    return out


def board_start(ctx, g):
    """The leaderboard shown before the first round: games.json read now, not from the five-minute cache, so that a
    game that has just ended (here or on another computer) is on it. None if the store cannot be read."""
    try:
        return board(ctx, g, ctx.store().read_json("competitive/games.json").get("games", []))
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------------------- events
def on_event(ctx):
    g = st.session_state.get("game")
    if not g:
        return
    v = st.session_state.get(f"game_{g['id']}")
    if not isinstance(v, dict) or v.get("seq", 0) <= g["seq"]:
        return
    g["seq"] = v["seq"]
    kind = v.get("type")
    if kind == "menu":
        st.session_state.pop("game", None)
        ctx.go("competitive_setup")
        return
    if kind == "stop":
        finish(ctx, g, "stopped")
        return
    if kind != "round" or v.get("item") != g["current"] or g["status"] != "playing":
        return
    answers, ms = v.get("answers") or [], v.get("ms") or []
    if len(answers) != len(g["players"]) or not all(valid(g["form"], a) for a in answers):
        g["error"] = "invalid"
        return
    item, utc = g["current"], ctx.now()
    try:
        for p, a, t in zip(g["players"], answers, ms):
            done = ctx.done_set(FORM_KEY[g["form"]], p["id"])
            if item not in done:                            # answered before: for points only, the first answer stays
                ctx.store().save(FORM_KEY[g["form"]], p["id"], item, record(g["form"], item, a, t, utc))
                done.add(item)
                p.setdefault("stored", []).append(item)
    except Exception as e:
        g["error"] = type(e).__name__                       # the browser sends the round again
        return
    g["error"] = None
    for p, a, t in zip(g["players"], answers, ms):
        pts, parts = score(g["form"], g["table"], a)
        p["points"].append(pts)
        p["parts"].append(parts)
        p["ms"].append(int(t))
    g["items"].append(item)
    g["updated_utc"] = utc
    begin_round(ctx, g)
    if g["current"] is None:
        finish(ctx, g, "finished")
    else:
        keep(ctx, g)


def finish(ctx, g, status):
    g["status"], g["current"], g["updated_utc"] = status, None, ctx.now()
    games = keep(ctx, g) if g["items"] else None
    g["leaderboard"] = board(ctx, g, games)
    g["summary"] = crowd(ctx)["summary"][FORM_KEY[g["form"]]]


# ------------------------------------------------------------------------------------------------------------ pages
def title_html(title):
    """The title with the letters of its last word ("Colors") in red, green, blue, cyan, magenta and yellow."""
    head, _, word = title.rpartition(" ")
    return f"{head} " + "".join(f'<span style="color:{RGBCMY[k % len(RGBCMY)]}">{ch}</span>' for k, ch in enumerate(word))


def board_md(lb, T, daily):
    if not lb["top"]:
        return T["today_none"] if daily else T["board_none"]
    cols = T["cols_today"] if daily else T["cols"]
    rows = [f"| {r['rank']} | `{r['code']}`{' ✓' if r['complete'] else ''} | {r['mean']:.1f} | {r['rounds']} | "
            f"{r['time'] if daily else r['date']} |" for r in lb["top"]]
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + rows)


def set_hidden(ctx, T, code, hide):
    """Hide a code from every leaderboard, or show it again; the change is logged in competitive/hidden.json."""
    if not ctx.valid_id(code):
        return

    def change(data):
        now = set(data.get("hidden", []))
        now = now | {code} if hide else now - {code}
        return {"definition": "codes left out of the competitive mode's leaderboards, set in the admin part of the "
                              "leaderboard window; their answers and games stay as they are",
                "hidden": sorted(now),
                "log": data.get("log", []) + [{"code": code, "action": "hide" if hide else "show", "utc": ctx.now()}]}
    try:
        ctx.store().update_json("competitive/hidden.json", change)
        st.session_state.pop("comp_admin_err", None)
    except Exception:
        st.session_state.comp_admin_err = T["admin_err"]


def admin_login():
    given = st.session_state.get("comp_admin_pw", "")
    st.session_state.comp_admin = given == ADMIN_PASSWORD
    st.session_state.comp_admin_bad = bool(given) and given != ADMIN_PASSWORD
    st.session_state.comp_admin_pw = ""


def admin(ctx, T, games, hidden):
    """The admin part of the leaderboard window: hide codes from every leaderboard, or show them again."""
    with st.expander(T["admin"], expanded=bool(st.session_state.get("comp_admin"))):
        if not st.session_state.get("comp_admin"):
            st.text_input(T["admin_pw"], type="password", key="comp_admin_pw", on_change=admin_login)
            if st.session_state.get("comp_admin_bad"):
                st.error(T["admin_bad"])
            return
        st.caption(T["admin_note"])
        if st.session_state.get("comp_admin_err"):
            st.error(st.session_state.comp_admin_err)
        best = {}                                           # each visible code's best place in each form
        for f in (1, 2):
            for r in ranked({"id": None, "form": f, "players": []}, games, hidden=hidden):
                best.setdefault(r["code"].lower(), {}).setdefault(f, r)
        order = sorted(best, key=lambda c: (min(r["rank"] for r in best[c].values()), c))
        if order:
            label = {c: " · ".join([c.upper()] + [T["admin_place"].format(f=f, r=r["rank"], m=f"{r['mean']:.1f}")
                                                  for f, r in sorted(best[c].items())]) for c in order}
            pick = st.selectbox(T["admin_hide"], order, format_func=label.get)   # no key: new options, a new widget
            st.button(T["hide"], key="comp_admin_hide", on_click=set_hidden, args=(ctx, T, pick, True))
        else:
            st.caption(T["admin_empty"])
        st.markdown(f"**{T['hidden_list']}**")
        if not hidden:
            st.caption(T["hidden_none"])
        for c in sorted(hidden):
            left, right = st.columns([3, 2], vertical_alignment="center")
            left.markdown(f"`{c.upper()}`")
            right.button(T["show"], key=f"comp_admin_show_{c}", on_click=set_hidden, args=(ctx, T, c, False))
        st.button(T["logout"], key="comp_admin_out", on_click=lambda: st.session_state.update(comp_admin=False))


_DIALOGS = {}


def board_dialog(lang):
    """The leaderboards of both forms, overall and of the day, in a window, with the admin part at the bottom; one
    window per language (a dialog's title is fixed when it is made)."""
    if lang not in _DIALOGS:
        T = TEXT[lang]

        @st.dialog(T["board_title"], width="large")
        def show(ctx):
            try:                                            # read now: a game that has just ended is on it
                games = ctx.store().read_json("competitive/games.json").get("games", [])
            except Exception:
                st.markdown(T["board_na"])
                return
            hidden = hidden_codes(ctx)
            for f, tab in zip((1, 2), st.tabs([T["form_tab"].format(f=1), T["form_tab"].format(f=2)])):
                with tab:
                    b = board(ctx, {"id": None, "form": f, "players": []}, games, hidden)
                    st.caption(T["board_note"].format(k=MIN_ROUNDS[f]))
                    left, right = st.columns(2)
                    with left:
                        st.markdown(f"**{T['overall']}**\n\n" + board_md(b["all"], T, False))
                    with right:
                        st.markdown(f"**{T['today'].format(d=b['day'])}**\n\n" + board_md(b["today"], T, True))
            admin(ctx, T, games, hidden)
        _DIALOGS[lang] = show
    return _DIALOGS[lang]


def choice(label, options, fmt, name, lang, index=0, **kw):
    """A radio whose labels follow the language. Streamlit keeps a radio's value as the label shown, so after a change
    of language it would give back that label, not the option: each language has its own widget, and the choice is
    kept in st.session_state[name] across languages."""
    options = list(options)
    current = st.session_state.get(name)
    if current in options:
        index = options.index(current)
    value = st.radio(label, options, index=index, format_func=fmt, key=f"{name}_{lang}", **kw)
    st.session_state[name] = value
    return value


def setup_page(ctx):
    lang = st.session_state.get("comp_lang", "it")
    T = TEXT[lang]
    head, right = st.columns([5, 1], vertical_alignment="center")
    with right:                                             # the participant code and the two forms
        st.button(T["standard"], key="comp_standard", on_click=ctx.go, args=("standard",), width="stretch")
    with head:
        st.markdown("# " + title_html(T["title"]), unsafe_allow_html=True)
    if ctx.store().local:
        st.warning("Test mode: no answer store is configured, so answers are saved on this machine only.")
    st.markdown(f"<div style='font-size:1.25rem;line-height:1.45;margin:-.4rem 0 .6rem'>{T['subtitle']}</div>",
                unsafe_allow_html=True)
    lang = st.radio(T["language"], ["it", "en"], format_func={"it": "Italiano", "en": "English"}.get, horizontal=True,
                    key="comp_lang")
    T = TEXT[lang]
    if st.button(T["board_btn"], key="comp_board"):
        board_dialog(lang)(ctx)
    form = choice(T["form"], [1, 2], lambda f: T[f"form{f}"], "comp_form", lang)
    n = choice(T["players"], [1, 2], lambda k: T["two"] if k == 2 else T["one"], "comp_players", lang,
               horizontal=True)                            # one player unless two are chosen
    players, problem = [], None
    for k, col in enumerate(st.columns(n), 1):
        with col:
            st.markdown(f"**{T['player'].format(k=k)}**")
            has = choice(T["player"].format(k=k), ["new", "have"], lambda x: T[x], f"comp_has{k}", lang,
                         label_visibility="collapsed")
            code = None
            if has == "have":
                typed = st.text_input(T["code"].format(k=k), max_chars=9, key=f"comp_code{k}", placeholder="K3X9Q2")
                code = ctx.norm_id(typed)
                if typed and not ctx.valid_id(code):
                    st.caption(T["bad_code"])
                elif ctx.valid_id(code):
                    try:
                        d, n_items = progress(ctx, form, code)
                        st.caption(T["complete"] if d >= n_items else
                                   T["progress"].format(d=d, n=n_items, u=T["units"][form]))
                    except Exception:                       # the store is unreachable: the game says so later
                        pass
                if not ctx.valid_id(code):
                    problem = T["need_codes"]
            players.append(code)
    known = [c for c in players if c]
    if len(set(known)) < len(known):
        problem = T["same_codes"]
    st.caption(T["codes_note"])
    rounds = choice(T["length"], ROUNDS[form], lambda r: f"{T[('short', 'normal', 'long')[ROUNDS[form].index(r)]]} "
                                                       f"({r} {T['units'][form]})", f"comp_rounds{form}", lang,
                    index=1, horizontal=True)
    st.caption(T["full"].format(n=len(items(ctx, form)), u=T["units"][form]))
    st.info(T["consent"])
    if st.button(T["start"], type="primary", disabled=problem is not None, key="comp_start"):
        try:
            ids = [c or ctx.new_id() for c in players]
        except Exception:
            st.error(T["no_code"])
            return
        g = {"id": uuid.uuid4().hex[:12], "form": form, "lang": lang, "rounds_planned": rounds, "seq": 0,
             "players": [{"id": c, "new": players[k] is None, "points": [], "parts": [], "ms": [], "stored": []}
                         for k, c in enumerate(ids)],
             "items": [], "status": "playing", "start_utc": ctx.now(), "updated_utc": ctx.now(), "error": None,
             "leaderboard": None, "board_start": None, "summary": None,
             "consent": {"given": "at the start of the game, by the players", "text": T["consent"],
                         "utc": ctx.now()}}
        begin_round(ctx, g)
        if g["current"] is None:
            st.error(T["nothing_left"])
            return
        g["board_start"] = board_start(ctx, g)
        st.session_state.game = g
        ctx.go("competitive")
        st.rerun()
    elif problem:
        st.caption(problem)
    st.caption(T["credits"])


def game_page(ctx):
    g = st.session_state.get("game")
    if not g:
        ctx.go("competitive_setup")
        st.rerun()
    st.markdown("<style>[data-stale='true']{opacity:1 !important;transition:none !important}</style>",
                unsafe_allow_html=True)                    # no fading while a round is being stored
    GAME(key=f"game_{g['id']}", on_change=partial(on_event, ctx), default=None,
         state={"lang": g["lang"], "form": g["form"], "status": g["status"], "error": g["error"],
                "rounds_planned": g["rounds_planned"], "form_total": len(items(ctx, g["form"])),
                "players": [{"id": p["id"].upper(), "new": p["new"], "total": round(sum(p["points"]), 1),
                             "points": p["points"], "done": progress(ctx, g["form"], p["id"])[0]}
                            for p in g["players"]],
                "round": payload(ctx, g), "board_start": g.get("board_start"), "leaderboard": g["leaderboard"],
                "summary": g["summary"]})
