# FRESCO Forms
## Colour and realism of edited photographs

A short perception study in two forms, as a [Streamlit](https://streamlit.io) app.

- **Form 1**: one photograph at a time. Name the colour of the outlined surface and say whether it looks real.
- **Form 2**: four edited versions of the same photograph side by side, with the request that produced them. Say for
  each one whether the colour was respected and whether it looks real, then rank the four for colour and for realism.

Each participant gets a code of six letters and digits, given by the app; no name is asked. With the same code you
can stop at any time and continue later, on any device.

- **Competitive mode** (the first page; *Standard mode*, top right, leads to the two forms): the same two forms as a
  game, alone (keyboard or mouse) or two players on one keyboard, in Italian or English.
  The questions and the possible answers are those of the forms, asked one step at a time (form 2's ranks by choosing
  the best, the second and the third image), and the answers are saved in the same way. Players
  never see the others' answers. Every answer scores against those of earlier participants with a rule under which an
  honest answer is the best strategy (a bounded peer truth serum: an answer scores more when it is more common for that
  photograph than it is in general). Leaderboards, overall and of the day, open and close each game.

Images are identified by opaque ids only. Answers are stored elsewhere; this repository holds none.

Photographs: street-level imagery © Mapillary contributors, licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The edited versions in `data/img/` are derived works
and are shared under the same license.

### Running locally

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # .venv/bin/python on Linux and macOS
.venv/Scripts/streamlit run app.py
```

Run this way, the app is in test mode and writes the answers to `answers/`, which git ignores.
