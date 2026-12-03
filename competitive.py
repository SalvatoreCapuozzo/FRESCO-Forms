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

Once a game has started, everything is done with the keyboard: after each round a one-second bar, then the next round
by itself; Esc twice ends the game, Enter on the last screen goes back to the menu. One player uses the left keys.
"""
import base64
import io
import json
import re
import uuid
from collections import Counter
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

TEXT = {
    "it": {
        "title": "Judge the AI with Colors",
        "subtitle": "Due giochi in modalità competitiva, con le stesse domande dei due moduli dello studio. Giocando "
                    "raccogliete dati per la ricerca e ci aiutate a capire se l'IA che ha modificato le foto si "
                    "comporta bene.",
        "intro": "Da soli o in due sulla stessa tastiera. Si gioca con la tastiera; il mouse serve solo qui.",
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
        "cols": ["#", "Codice", "Media", "Round", "Data"],
    },
    "en": {
        "title": "Judge the AI with Colors",
        "subtitle": "Two games in competitive mode, with the same questions as the study's two forms. By playing you "
                    "collect data for research and help us understand whether the AI that edited the photographs "
                    "behaves well.",
        "intro": "Alone or two players on the same keyboard. You play with the keyboard; the mouse is needed only here.",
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
        "cols": ["#", "Code", "Mean", "Rounds", "Date"],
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


def leaderboard(g, games, done=None, total=None):
    """done: answers per code in this form, to tick the codes that have completed it. 'current' marks the rows of
    this game (the board at the end), 'player' the rows of this game's players in any game (the board at the start);
    'best' is each player's best row so far."""
    form, rows, done = g["form"], [], done or {}
    codes = [p["id"] for p in g["players"]]
    for x in games or []:
        if x["form"] != form:
            continue
        for p in x["players"]:
            if len(p["points"]) >= MIN_ROUNDS[form] and p.get("id"):
                rows.append({"code": p["id"].upper(), "mean": p["mean"], "rounds": len(p["points"]),
                             "date": x["updated_utc"][:10], "current": x["id"] == g["id"], "player": p["id"] in codes,
                             "complete": bool(total) and done.get(p["id"], 0) >= total})
    rows.sort(key=lambda r: (-r["mean"], -r["rounds"], r["date"]))
    for k, r in enumerate(rows, 1):
        r["rank"] = k
    best = [r for r in (next((r for r in rows if r["code"] == c.upper()), None) for c in codes) if r]
    return {"top": rows[:10], "mine": [r for r in rows if r["current"]], "best": best, "of": len(rows),
            "min_rounds": MIN_ROUNDS[form]}


def board(ctx, g, games):
    """The leaderboard of this game's form, with the ✓ of the codes that have completed it."""
    c = crowd(ctx)                                          # counts up to five minutes old: this game's players live
    done = dict(c.get("progress", {}).get(FORM_KEY[g["form"]], {}))
    total = len(items(ctx, g["form"]))
    for p in g["players"]:
        done[p["id"]] = max(done.get(p["id"], 0), progress(ctx, g["form"], p["id"])[0])
    return leaderboard(g, games, done, total)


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
def board_markdown(ctx, form, T):
    lb = board_start(ctx, {"id": None, "form": form, "players": []})
    if lb is None:
        return T["board_na"]
    note = T["board_note"].format(k=lb["min_rounds"])
    if not lb["top"]:
        return f"{note}\n\n{T['board_none']}"
    rows = [f"| {r['rank']} | `{r['code']}`{' ✓' if r['complete'] else ''} | {r['mean']:.1f} | {r['rounds']} | {r['date']} |"
            for r in lb["top"]]
    return "\n".join([note, "", "| " + " | ".join(T["cols"]) + " |", "|" + "---|" * len(T["cols"])] + rows)


_DIALOGS = {}


def board_dialog(lang):
    """The leaderboards of both forms in a window, one per language (a dialog's title is fixed when it is made)."""
    if lang not in _DIALOGS:
        T = TEXT[lang]

        @st.dialog(T["board_title"], width="large")
        def show(ctx):
            for f, tab in zip((1, 2), st.tabs([T["form_tab"].format(f=1), T["form_tab"].format(f=2)])):
                with tab:
                    st.markdown(board_markdown(ctx, f, T))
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
        st.title(T["title"])
    if ctx.store().local:
        st.warning("Test mode: no answer store is configured, so answers are saved on this machine only.")
    st.markdown(f"<div style='font-size:1.25rem;line-height:1.45;margin:-.4rem 0 .6rem'>{T['subtitle']}</div>",
                unsafe_allow_html=True)
    st.caption(T["intro"])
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
