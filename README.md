# FRESCO Forms
## Colour and realism of edited photographs

A short perception study in two forms, as a [Streamlit](https://streamlit.io) app.

- **Form 1**: one photograph at a time. Name the colour of the outlined surface and say whether it looks real.
- **Form 2**: four edited versions of the same photograph side by side, with the request that produced them. Say for
  each one whether the colour was respected and whether it looks real, then rank the four for colour and for realism.

You can stop at any time and continue later under the same name, on any device.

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
