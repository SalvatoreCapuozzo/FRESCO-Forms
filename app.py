"""
Colour and realism of edited street photographs: a two-form human study, as a Streamlit app.

  Form 1  one photograph at a time: name the colour of the outlined surface and say whether it looks real
          (the request is not shown).
  Form 2  four edited versions of the same photograph side by side, with the request: for each, is the colour
          respected and does it look real; then rank the four for colour and for realism.

  Competitive mode  the same two forms as a game, for one player or two on the same keyboard (competitive.py, game/).
          Its answers are the forms' answers, stored the same way. It is the first page; "Standard mode", at its top
          right, leads to the participant code and the two forms (a personal link, ?id=..., opens there directly).

Every participant gets a code of six letters and digits, and the answers are stored under it, never under a name. The
photographs carry opaque ids only; which editor produced which image is not in this repository.

Answers are stored as one small JSON file per answer in a private GitHub repository, set in the app's secrets.
Without them the answers are written to ./answers/ (local test mode, flagged on the page).
"""
import base64
import io
import json
import re
import secrets as pysecrets
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import requests
import streamlit as st
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
REAL = ["Yes, real", "No, looks edited / fake"]
YES_NO = ["Yes", "No"]
RANKS = [1, 2, 3, 4]

st.set_page_config(page_title="Judge the AI with Colors", layout="wide")


# ------------------------------------------------------------------------------------------------------------ data
@st.cache_data
def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@st.cache_data(max_entries=48)
def picture(image, mask, outlined):
    """The photograph, with the target outlined by a thin black-and-white dashed line (neutral, so that it does not
    tint the surface it surrounds); the same drawing as the study's first server."""
    img = Image.open(DATA / "img" / image).convert("RGB")
    if not outlined:
        return np.asarray(img)
    m = Image.open(DATA / "mask" / mask).convert("L")
    if m.size != img.size:
        m = m.resize(img.size, Image.NEAREST)
    edge = (np.asarray(m.filter(ImageFilter.MaxFilter(5))) > 127) & ~(np.asarray(m.filter(ImageFilter.MinFilter(3))) > 127)
    a = np.asarray(img).copy()
    ys, xs = np.nonzero(edge)
    dash = ((xs + ys) // 6) % 2 == 0
    a[ys[dash], xs[dash]] = (255, 255, 255)
    a[ys[~dash], xs[~dash]] = (0, 0, 0)
    return a


# --------------------------------------------------------------------------------------------------------- storage
class GitHubStore:
    """<path>/<form>/<annotator>/<id>.json in a private repository (path: "answers" unless set); one commit per answer, so that annotators never
    overwrite each other and an answer already stored is never stored twice."""
    api = "https://api.github.com"
    local = False

    def __init__(self, token, repo, branch, root):
        self.repo, self.branch, self.root = repo, branch, root.strip("/")
        self.key = f"{repo}@{branch}/{self.root}"
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})

    def answered(self, form, who):
        r = self.s.get(f"{self.api}/repos/{self.repo}/contents/{self.root}/{form}/{who}", params={"ref": self.branch},
                       timeout=30)
        if r.status_code == 404:
            return set()
        r.raise_for_status()
        return {x["name"][:-5] for x in r.json() if x["name"].endswith(".json")}

    def save(self, form, who, key, record):
        body = {"message": f"{form} {who} {key}", "branch": self.branch,
                "content": base64.b64encode(json.dumps(record, indent=1).encode("utf-8")).decode("ascii")}
        url = f"{self.api}/repos/{self.repo}/contents/{self.root}/{form}/{who}/{key}.json"
        for attempt in range(5):
            r = self.s.put(url, json=body, timeout=30)
            if r.status_code in (200, 201):
                return
            if r.status_code == 422:            # the file exists: this answer was stored already (a second tab)
                return
            if r.status_code in (409, 500, 502, 503, 504):     # another annotator's commit moved the branch: retry
                time.sleep(1.0 + attempt)
                continue
            break
        r.raise_for_status()
        raise RuntimeError(f"GitHub answered {r.status_code}")

    def snapshot(self):
        """Every JSON file under <path>, as {path relative to it: bytes}, from one archive of the repository."""
        r = self.s.get(f"{self.api}/repos/{self.repo}/tarball/{self.branch}", timeout=90)
        r.raise_for_status()
        out, prefix = {}, self.root + "/"
        with tarfile.open(fileobj=io.BytesIO(r.content), mode="r:gz") as tf:
            for m in tf.getmembers():
                rel = m.name.split("/", 1)[1] if "/" in m.name else ""
                if m.isfile() and rel.startswith(prefix) and rel.endswith(".json"):
                    out[rel[len(prefix):]] = tf.extractfile(m).read()
        return out

    def _get_json(self, url):
        """(data, sha) of one JSON file; ({}, None) if there is none yet."""
        r = self.s.get(url, params={"ref": self.branch}, timeout=30)
        if r.status_code == 404:
            return {}, None
        r.raise_for_status()
        meta = r.json()
        if meta.get("encoding") == "base64" and meta.get("content"):
            body = base64.b64decode(meta["content"])
        else:                                       # over 1 MB the API sends the file only on request
            body = self.s.get(url, params={"ref": self.branch}, timeout=60,
                              headers={"Accept": "application/vnd.github.raw+json"}).content
        return (json.loads(body.decode("utf-8")) if body.strip() else {}), meta["sha"]

    def read_json(self, rel):
        """<path>/<rel> as it is now (not the cached snapshot), {} if it does not exist."""
        return self._get_json(f"{self.api}/repos/{self.repo}/contents/{self.root}/{rel}")[0]

    def update_json(self, rel, change):
        """Read <path>/<rel>, apply change(data) -> data, write it back; if another game wrote meanwhile, read again."""
        url = f"{self.api}/repos/{self.repo}/contents/{self.root}/{rel}"
        for attempt in range(6):
            data, sha = self._get_json(url)
            new = change(data)
            put = {"message": f"competitive {rel}", "branch": self.branch,
                   "content": base64.b64encode(json.dumps(new, indent=1).encode("utf-8")).decode("ascii")}
            if sha:
                put["sha"] = sha
            w = self.s.put(url, json=put, timeout=30)
            if w.status_code in (200, 201):
                return new
            if w.status_code in (409, 422, 500, 502, 503, 504):
                time.sleep(0.5 + attempt)
                continue
            w.raise_for_status()
        raise RuntimeError(f"{rel} could not be updated")


class LocalStore:
    local = True

    def __init__(self, folder):
        self.folder = folder
        self.key = str(folder)

    def snapshot(self):
        if not self.folder.exists():
            return {}
        return {p.relative_to(self.folder).as_posix(): p.read_bytes() for p in self.folder.rglob("*.json")}

    def answered(self, form, who):
        d = self.folder / form / who
        return {p.stem for p in d.glob("*.json")} if d.exists() else set()

    def save(self, form, who, key, record):
        d = self.folder / form / who
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{key}.json"
        if not p.exists():
            p.write_text(json.dumps(record, indent=1), encoding="utf-8")

    def read_json(self, rel):
        p = self.folder / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def update_json(self, rel, change):
        p = self.folder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        new = change(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})
        p.write_text(json.dumps(new, indent=1), encoding="utf-8")
        return new


def secret(*keys):
    try:
        v = st.secrets
        for k in keys:
            v = v[k]
        return v
    except Exception:          # no secrets file at all, or the key is missing
        return None


@st.cache_resource
def store():
    gh = secret("github")
    if gh and gh.get("token") and gh.get("repo"):
        return GitHubStore(gh["token"], gh["repo"], gh.get("branch", "main"), gh.get("path", "answers"))
    return LocalStore(ROOT / "answers")


def done_set(form, who):
    """What this annotator has answered: read from the store once per session, then kept up to date locally."""
    key = f"done_{form}_{who}"
    if key not in st.session_state:
        st.session_state[key] = store().answered(form, who)
    return st.session_state[key]


def save(form, who, key, record):
    """Store one answer; on failure the answer stays on the page and the annotator presses the button again."""
    try:
        store().save(form, who, key, record)
    except Exception as e:
        st.session_state.error = (f"The answer could not be saved ({type(e).__name__}). Please press the button again "
                                  f"in a moment.")
        return
    st.session_state.pop("error", None)
    done_set(form, who).add(key)


def now():
    return datetime.now(timezone.utc).isoformat()


# ------------------------------------------------------------------------------------------------ participant codes
CODE_CHARS = "abcdefghjkmnpqrstuvwxyz23456789"           # no 0/o, 1/l/i: easy to copy by hand


def norm_id(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def valid_id(code):
    return re.fullmatch(r"[a-z0-9]{6}", code or "") is not None


def new_id():
    """A fresh code of six letters and digits that no participant has yet."""
    for _ in range(20):
        code = "".join(pysecrets.choice(CODE_CHARS) for _ in range(6))
        if not store().answered("form1", code) and not store().answered("form2", code):
            return code
    raise RuntimeError("no free code")


def assign_new_code():
    try:
        st.session_state.who = new_id()
        st.session_state.code_input = ""
        st.session_state.pop("error", None)
    except Exception as e:
        st.session_state.error = f"No code could be made just now ({type(e).__name__}). Please try again."


# Navigation and submission happen in button callbacks, which run before the page is drawn again: one run per click,
# and no widget of the previous page is left behind.
def go(page):
    st.session_state.page = page


def open_form(page, who):
    st.session_state.who = who
    st.session_state.page = page


def submit1(tid, t0):
    s = st.session_state
    colour, real = s.get(f"c_{tid}"), s.get(f"r_{tid}")
    if colour is None or real is None:
        return
    save("form1", s.who, tid, {"trial": tid, "colour": colour, "real": 1 if real == REAL[0] else 0,
                               "ms": int((time.time() - t0) * 1000), "utc": now()})


def tied(answers):
    """True if two images share a rank for colour or for realism: each rank goes to one image only."""
    rows = list(answers)
    return any(sorted(int(x[q]) for x in rows) != list(range(1, len(rows) + 1)) for q in ("colour_rank", "real_rank"))


def submit2(eid, letters, t0):
    s = st.session_state
    a = {L: {f: s.get(f"{p}_{eid}_{L}") for f, p in (("colour_ok", "co"), ("real_ok", "ro"), ("colour_rank", "cr"),
                                                       ("real_rank", "rr"))} for L in letters}
    if any(v is None for x in a.values() for v in x.values()) or tied(a.values()):
        return
    clean ={L: {"colour_ok": int(x["colour_ok"] == "Yes"), "real_ok": int(x["real_ok"] == "Yes"),
                 "colour_rank": int(x["colour_rank"]), "real_rank": int(x["real_rank"])} for L, x in a.items()}
    save("form2", s.who, eid, {"edit": eid, "answers": clean, "ms": int((time.time() - t0) * 1000), "utc": now()})


def show_error():
    if st.session_state.get("error"):
        st.error(st.session_state.error)


# ------------------------------------------------------------------------------------------------------------ pages
def gate():
    """The access code, if the secrets set one: asked once, before any page."""
    code = secret("access_code")
    if not code or st.session_state.get("granted"):
        return
    if st.query_params.get("code") == code:
        st.session_state.granted = True
        return
    st.title("Colour and realism of edited photographs")
    given = st.text_input("Access code", type="password")
    if given and given == code:
        st.session_state.granted = True
        st.rerun()
    elif given:
        st.error("This code is not valid.")
    st.stop()


def standard():
    """The standard mode: the participant code and the two forms."""
    st.button("← Competitive mode", key="to_comp", on_click=go, args=("competitive_setup",))
    st.title("Colour and realism of edited photographs")
    if store().local:
        st.warning("Test mode: no answer store is configured, so answers are saved on this machine only.")
    q = norm_id(st.query_params.get("id", ""))           # a personal link: ?id=K3X9Q2
    if valid_id(q) and not st.session_state.get("who"):
        st.session_state.who = q
    st.subheader("Your participant code")
    st.caption("Your answers are saved under a code of six letters and digits, never under your name. Note it down: "
               "with it you can stop at any time and continue later, on any device.")
    c1, c2 = st.columns(2)
    with c1:
        st.button("I'm new: give me a code", on_click=assign_new_code, key="new_code")
    with c2:
        typed = st.text_input("I already have a code", max_chars=9, key="code_input", placeholder="e.g. K3X9Q2")
        if typed:
            if valid_id(norm_id(typed)):
                st.session_state.who = norm_id(typed)
            else:
                st.caption("A code has six letters and digits.")
    show_error()
    who = st.session_state.get("who", "")
    if who:
        st.success(f"Your code: **{who.upper()}**")
    n1, n2 = len(load("form1.json")["trials"]), len(load("form2.json")["edits"])
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.subheader("Form 1: one photograph at a time")
        st.write(f"Name the colour of the outlined surface and say whether it looks real. The request is not shown. "
                 f"{n1} photographs.")
        if who:
            k = len(done_set("form1", who))
            st.caption(f"all {n1} done" if k >= n1 else f"{k} / {n1} done")
        st.button("Open form 1", type="primary", disabled=not who, on_click=open_form, args=("form1", who),
                  key="open1")
    with c2, st.container(border=True):
        st.subheader("Form 2: four edits side by side")
        st.write(f"For one request, four edited versions of the same photograph: say for each whether the colour was "
                 f"respected and whether it looks real, and rank the four for colour and for realism. {n2} requests.")
        if who:
            k = len(done_set("form2", who))
            st.caption(f"all {n2} done" if k >= n2 else f"{k} / {n2} done")
        st.button("Open form 2", type="primary", disabled=not who, on_click=open_form, args=("form2", who),
                  key="open2")
    st.caption("If you do both, doing form 1 first keeps it unaffected by the requests shown in form 2. You can stop at "
               "any time and continue later with the same code, on any device.")
    st.caption("Photographs: Mapillary contributors, CC BY-SA 4.0; the edited versions are shared under the same license.")


def form1():
    who = st.session_state.who
    d = load("form1.json")
    trials, done = d["trials"], done_set("form1", who)
    left = [t for t in trials if t["id"] not in done]
    st.button("← Standard mode", key="top_menu1", on_click=go, args=("standard",))
    if not left:
        st.header(f"All {len(trials)} done. Thank you!")
        st.button("Back to the standard mode", key="end_menu1", on_click=go, args=("standard",))
        return
    t = left[0]
    t0 = st.session_state.setdefault(f"shown_{t['id']}", time.time())
    st.caption(f"{len(done) + 1} / {len(trials)}")
    with st.expander("Instructions", expanded=not done):
        st.markdown(
            "Each photograph shows one surface outlined with a black-and-white dashed line. Some photographs have been "
            "edited. For each one, answer two questions:\n\n"
            "1. **What colour is the outlined surface, as you read it in this photograph?** Judge it as you would a "
            "real scene: a red wall in shadow is still red.\n"
            "2. **Does the outlined surface look like a real surface of this photograph?**\n\n"
            "Switch the outline off to look at the surface itself. There are no right answers to learn: answer by your "
            "own eye. You can stop at any time and continue later with the same name.")
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        outlined = st.toggle("Show the outline", value=True, key=f"ol_{t['id']}")
        st.image(picture(t["image"], t["mask"], outlined), width="stretch")
        colour = st.radio("1. What colour is the outlined surface?", d["choices"], index=None, horizontal=True,
                          key=f"c_{t['id']}")
        real = st.radio("2. Does it look like a real surface of this photograph?", REAL, index=None, horizontal=True,
                        key=f"r_{t['id']}")
        show_error()
        st.button("Next", type="primary", disabled=colour is None or real is None, key=f"next_{t['id']}",
                  on_click=submit1, args=(t["id"], t0))


def form2():
    who = st.session_state.who
    d = load("form2.json")
    edits, done = d["edits"], done_set("form2", who)
    left = [e for e in edits if e["id"] not in done]
    st.button("← Standard mode", key="top_menu2", on_click=go, args=("standard",))
    if not left:
        st.header(f"All {len(edits)} done. Thank you!")
        st.button("Back to the standard mode", key="end_menu2", on_click=go, args=("standard",))
        return
    e = left[0]
    t0 = st.session_state.setdefault(f"shown_{e['id']}", time.time())
    st.caption(f"{len(done) + 1} / {len(edits)}")
    st.markdown("#### Request")
    st.markdown(f"<div style='font-size:1.35rem;color:#fdd663'>“{e['request']}”</div>", unsafe_allow_html=True)
    st.caption("The unedited photograph, with the surface to edit outlined. Hover over an image and use its expand "
               "button to enlarge it. Ranks: 1 = best, 4 = worst; each rank goes to one image only, so no two images "
               "share a rank.")
    outlined = st.toggle("Show the outlines", value=True, key=f"ol_{e['id']}")
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        st.image(picture(e["images"]["ref"], e["mask"], outlined), width="stretch")
    letters = [L for L in "ABCD" if L in e["images"]]
    complete = True
    for row in (letters[:2], letters[2:]):
        cols = st.columns(2, gap="large")
        for col, L in zip(cols, row):
            with col, st.container(border=True):
                st.markdown(f"**{L}**")
                st.image(picture(e["images"][L], e["mask"], outlined), width="stretch")
                k = f"{e['id']}_{L}"
                for label, opts, p in (("Colour respected?", YES_NO, "co"), ("Looks real?", YES_NO, "ro"),
                                       ("Rank for colour (1 = best, 4 = worst)", RANKS, "cr"),
                                       ("Rank for realism (1 = best, 4 = worst)", RANKS, "rr")):
                    if st.radio(label, opts, index=None, horizontal=True, key=f"{p}_{k}") is None:
                        complete = False
    for p, what in (("cr", "colour"), ("rr", "realism")):
        got = [st.session_state.get(f"{p}_{e['id']}_{L}") for L in letters]
        if None not in got and sorted(got) != list(range(1, len(letters) + 1)):
            complete = False
            st.warning(f"Ranks for {what}: give 1, 2, 3 and 4 to different images, as no two images may share a rank "
                       f"(now: {', '.join(f'{L} {v}' for L, v in zip(letters, got))}).")
    if not complete:
        st.caption("Answer the four questions for every image, with each rank given once, to continue.")
    show_error()
    st.button("Next", type="primary", disabled=not complete, key=f"next_{e['id']}", on_click=submit2,
              args=(e["id"], letters, t0))


CTX = SimpleNamespace(load=load, store=store, done_set=done_set, now=now, go=go, new_id=new_id, valid_id=valid_id,
                      norm_id=norm_id)


def competitive_setup():
    import competitive
    competitive.setup_page(CTX)


def competitive_game():
    import competitive
    competitive.game_page(CTX)


gate()
if "page" not in st.session_state:                     # first page: the competitive mode; a personal link: the forms
    st.session_state.page = "standard" if valid_id(norm_id(st.query_params.get("id", ""))) else "competitive_setup"
page = st.session_state.page
if page in ("form1", "form2") and not st.session_state.get("who"):
    page = "standard"
{"standard": standard, "form1": form1, "form2": form2, "competitive_setup": competitive_setup,
 "competitive": competitive_game}.get(page, competitive_setup)()
