# AGENTS.md

Guidance for AI coding agents (and people) working on Para. Read this before changing code. For the interface,
read [DESIGN.md](DESIGN.md).

## What Para is

A desktop app that answers questions about the building regulations in England with citations to the exact
paragraph. A local or remote AI model searches a bundled library with tools, reads passages, and answers citing
passage ids; the app checks every citation. It must stay:

1. **Truthful about sources.** Nothing the person sees may claim a source the model didn't read. Citation checking
   in `core._check_citations` is load-bearing: don't weaken it to make a model look better.
2. **Private by default.** The server listens on 127.0.0.1. Nothing leaves the computer except calls to the
   engine the person chose, update checks (GitHub releases) and downloads they start.
3. **Engine-agnostic.** Everything goes through the OpenAI-compatible `/chat/completions` API in `para/llm.py`. No
   engine-specific code paths except settings sent as optional extras that servers may ignore.
4. **Light.** Python standard library only, plus `pypdf` (reading PDFs the person adds), `pywebview` (the window)
   and `truststore` (system certificates). Both optional ones must degrade gracefully. No frontend build step: plain
   HTML, CSS and JS in `para/static/`.

## Map

| Path | What it does |
|---|---|
| `para/server.py` | HTTP server (stdlib `ThreadingHTTPServer`), JSON API, SSE chat stream, chats on disk, update checks, window start-up |
| `para/core.py` | One chat turn: system prompt, tool loop (`search_library`, `read_passage`, `show_passage`), nudges, rescue, citation checking |
| `para/anchors.py` | Finds a saved chat's passages again when their ids have changed (library rebuilt, a file read again): by document key and text fingerprint, then by reference; says when one has changed or is gone |
| `para/changes.py` | What differs between two library editions, paragraph by paragraph; worked out when an update is installed, shown in Library |
| `para/llm.py` | OpenAI-compatible streaming client; splits `<think>` and `reasoning_content`; probes known local servers; `HOSTED`, the hosted services offered in Settings (an address each, no code of their own) |
| `para/engine.py` | Built-in engine: downloads llama.cpp's `llama-server` and GGUF models, starts and stops it (memory check, idle stop, leftover clean-up); updates the engine (`engine/current.json` says which build is in use; the earlier one is kept until the new one has started a model, and a first start that fails goes back to it); which build: Vulkan for any graphics card, CUDA for an NVIDIA card that can run it (`nvidia_cuda`, `_build_key`), the CPU build if the person unticks the graphics card; `Engine.client()` picks the configured engine |
| `para/updater.py` | Updates the app itself: works out how this copy was installed (Windows installer, AppImage, .deb, Mac app, or none), downloads that release file with GitHub's checksum, and puts it in place: the installer runs silently, an AppImage or Mac app swaps itself and restarts, a .deb is installed by apt after the system's password dialog (pkexec) |
| `para/models.json` | Built-in model catalogue (also published with each release and fetched by installed apps) |
| `para/store.py` | SQLite FTS5 store (sources, passages, BM25 search, read, document), used for both libraries |
| `para/library.py` | The regulations library plus the person's files, searched together; ids `r…` and `f…`; `Scope` limits a chat to its project's files |
| `para/splitter.py` | Splits text into passages at paragraph numbers, tables, headings; skips contents and index pages |
| `para/myfiles.py` | Reads the person's files (PDF, DOCX, EPUB, HTML, text), leaves drawing sheets out of the index (`is_drawing_page`) and keeps the files index in sync with their folder; projects (a folder each, notes in `projects.json`) |
| `para/paths.py` | App data folders, settings (`settings.json`) |
| `para/static/` | The interface: `index.html`, `app.css`, `app.js` |
| `library/build.py` | Builds `library/dist/regs.sqlite` from gov.uk (content API + PDFs) and legislation.gov.uk (CLML XML) |
| `library/figures.py` | Finds diagrams and tables in the PDFs from their captions, renders them to PNG, and takes drawing labels out of the running text |
| `library/describe.py` | Descriptions of the diagrams: a vision model writes them and reads each again against the image, correcting it (`run`), a person approves them on a local review page (`review`, `library/review.html`); `pending` lists what's left, `auto` drafts overnight and opens a pull request; kept in `library/descriptions/` |
| `library/legislation.py` | Turns legislation XML into passages cited as `reg 7`, `s 120D`, `Sch 1 Pt B` |
| `library/sources.json` | What goes into the library |
| `library/check.py` | Compares a new library with the published one and fails the build if a document is missing or much smaller, so a broken rebuild never reaches installed apps |
| `library/edition.py` | After a rebuild, gives the library the published one's edition if its words and images are the same (`Store.content_hashes`), so installed apps aren't offered an update that holds nothing new |
| `library/columns.py` | Reads a PDF's two-column pages a column at a time, from where their lines are: finds the gutter, reads what is set across it whole (a heading, a wide table or drawing, the header and footer) and the left column before the right between those |
| `library/order.py` | Checks reading order against the PDFs: reads each page a column at a time by another route and scores how much of each passage is in that order; `--list` names the passages still woven together |
| `packaging/` | PyInstaller spec and launcher; the icon (`icon.png`, `icon.ico`, `icon.icns` for the Mac, drawn by `make_icon.py`, which also draws the installer's pictures `windows/wizard-*.bmp`); `windows/para.iss` (Inno Setup: `Para-windows-setup.exe`); `linux/build.sh` (`Para-linux.deb` and `.AppImage`); `linux/install.sh` adds the tarball's app to the applications menu; `linux/test_distros.sh` builds as CI does and checks the app on clean Ubuntu, Debian and Fedora (Docker) |
| `para/qtprobe.py` | Linux: checks in a separate process that Qt can draw a page in a web view that is never shown (Qt aborts instead of raising, also when its web engine can't start the graphics driver), so the app falls back to the browser |
| `site/` | The website, pararegs.co.uk: one static page in the app's look; download buttons read the latest GitHub release |
| `.github/workflows/descriptions.yml` | After each library build: the "descriptions" issue of drawings to draft or review; optional drafting with a hosted model |
| `.github/workflows/pages.yml` | Publishes `site/` to GitHub Pages, adding the app's fonts, `docs/screenshots/answer-reader.png` (the link preview) and the demo video |
| `docs/make_flow.py` | Draws the README's diagram of how a question is answered (`docs/flow.svg`, `flow-dark.svg`) in the app's colours and fonts; needs fonttools (`uv run --with fonttools --with brotli`) |
| `docs/record_demo.py` | Records the website's demo video (`docs/screenshots/demo.mp4`, `.webm`, `.jpg`): a real question to a real model, the wait shortened and labelled; needs Playwright and ffmpeg (`uv run --with playwright --with imageio-ffmpeg`) |
| `.github/workflows/release.yml` | Tests on every push; on a `v*` tag: library, Mac and Windows apps, GitHub release; weekly library refresh |
| `tests/` | `test_app.py` (end to end through the HTTP API) and `fake_llm.py` (a stand-in OpenAI-compatible server) |
| `tests/ask_models.py` | Asks real models the test questions through a running app and scores them; results in `docs/model-tests.md` |

## Run and test

```bash
python3 tests/test_app.py                  # must pass before every commit; no engine or network needed
python3 tests/test_check.py                # the publishing gate in library/check.py
python3 -m pyflakes para library tests     # keep it clean
python3 -m para --browser                  # run from source in the browser
python3 library/build.py                   # build the library (needs poppler-utils; Pillow shrinks images)
                                           # --offline reuses library/cache
```

Use `PARA_APP_DIR` (settings, chats, indexes), `PARA_LIBRARY` (a library file) and `HOME` (the files folder) to
run against throwaway folders. Never test against the person's real app folder.

Testing with a real engine: Lemonade (`http://127.0.0.1:13305/api/v1`; older versions `:8000`), Ollama
(`http://127.0.0.1:11434/v1`) and LM Studio (`http://127.0.0.1:1234/v1`) are found by *Find engines on this
computer*. When you change prompts or the tool loop, ask real models the test questions (`tests/ask_models.py`) and
check the citations open the right paragraphs. Unload the external engine's models (`lemonade unload`) before
testing the built-in engine, and stop the app normally (not `kill -9`): two engines holding models can exhaust
memory, and on a Strix Halo a GPU load that didn't fit has crashed the whole system.

## Conventions

- **Python**: 3.10+, standard library first, 120-character lines, docstrings that say why. Small functions; no
  classes where a function will do. Catch broad exceptions only at boundaries (a file the person added, a network
  call, a background thread) and say so in a comment.
- **Library quality beats model cleverness.** If answers are wrong because a passage is garbled, fix
  `splitter.py` or `build.py`, rebuild, and look at the passages (`sqlite3 library/dist/regs.sqlite`). Check tables
  keep their numbers and paragraph refs stay in sequence (`splitter.plausible`). Two-column pages are read a column
  at a time (`splitter.unweave_columns`), also where the columns' lines sit at different heights and come out on
  alternate lines (ADC, ADE, ADG, ADH, ADJ: `_staggered_gutter`); on such a page a table as wide as the page keeps its
  rows, since cutting it at the gutter loses its right-hand columns. Contents and index pages are skipped
  (`splitter.skipped_pages`). When you change either, compare passage counts and refs per document before and after. Then run
  `library/order.py`: it counts the passages that don't read in the PDF's order (39 at the last count: covers, copyright pages and
  lists of standards, no numbered paragraph), and that number should only go down. Two-column pages are read by `library/columns.py`,
  from the positions of their lines; `splitter.unweave_columns` is what's left for the person's own files and for
  pages `columns.py` doesn't take.
- **Diagrams and tables**: `library/figures.py` finds each one from its caption and crops it from the page. Whether a
  document puts diagram captions above or below the drawing is decided by a vote, per document and kind of caption
  (ADA captions its Diagrams above and its Figures below); tables are always captioned above. A caption can sit just
  under the running header, at the top of a page given to the figure (ADA, ADC, ADE, ADH, ADJ, ADM Vol 2); a heading
  ends a figure only at the margin, since one set in from it is part of the drawing (Manual Figure 7.1). Where the vote
  says one side but nothing is drawn there and plenty on the other, the figure follows its ink (a drawing at the foot
  of a page with its caption under it: ADL, ADO, ADP). A label is a caption only where it stands as one: not after a
  short cell on its line ("B3 | Table B2 | …"), not carrying on a sentence from the line above, not "Table 11 Column
  (B)" inside a drawing, and a bare label only with its title beside it. A paragraph or heading ends a figure only if
  set bigger than the figure's own text, since a table's rows ("a. if it separates a flat…") start like paragraphs. A
  table whose notes run on into a drawing captioned under it stops where that drawing starts, or at the first blank
  band if the drawing claims the whole table (ADM Vol 1 Table 3.3). On a page set in two columns, a figure is cropped to
  its own column when running text or another figure's caption sits beside it in the other column (ADE, ADH, ADJ, ADM
  Vol 2), or when its caption starts past the middle; one across the page is not. Side-by-side captions count from just under
  the running header (ADE), and a figure also keeps to its column when the figure beside it, captioned higher up, is
  still drawn level with its caption (`_column_by_neighbour`). The text extractor can't see the drawings, so the
  crop found from the text is then narrowed to where the rendered page has ink once the running text is whited out
  (`figures.ink_box`), including lines only partly in the crop, such as the footer: that stops a crop running on into
  an unnumbered paragraph. When you change it, render a few figures from ADB, ADE, ADH, ADK, ADL and ADM and look at
  them: a crop that cuts a drawing short or swallows the next paragraph is easy to miss in the numbers. Any change to
  a figure's image takes its reviewed description out of the library until a person approves it again. The text the AI
  reads for a diagram is its caption plus "Text in the drawing:" (the labels); never present that as a description of
  the drawing.
- **Descriptions of drawings**: `library/describe.py run` asks a vision model (`DEFAULT_MODEL`, Qwen3.8 27B with
  thinking on, on Lemonade) to describe each diagram from its image, and saves `library/descriptions/<key>.json`
  (model, date, the image's SHA-256 and a 16 by 16 grey thumbnail, `reviewed: false`). The same model then reads the
  image again against its draft and puts right what the image doesn't bear out (`CORRECT_PROMPT`; the first draft is
  kept as `first_draft`), so the person reviewing gets one text that has had a second look; it never approves one.
  `describe.py review` opens a page where a person approves, corrects or rejects each one (reject a crop that is cut
  short: it isn't described again until the image changes). Its Crops view is a grid of every diagram and table in
  the library, where a person ticks the badly cropped ones (`descriptions/crops.json`, tied to the image like a
  review): `run` skips them, `pending` lists them as crops to fix in `figures.py`, and once a crop is recut the tick
  no longer counts and the tile shows as recut for the person to look at again. The build adds only reviewed descriptions of the same
  image, after the passage text and labelled "Description of the drawing (written by AI from the image, checked by a
  person):"; the reader shows them under the image, and the prompt says they come second to the document's text. "The
  same image" is the same bytes, or the same size and nearly the same thumbnail (`describe.same_image`), because
  GitHub's PDF renderer and a person's own can differ by a shade; a moved or recut crop doesn't match. Rules: never
  mark a description reviewed yourself (only a person, on the review page, may); you may write a corrected draft for a
  person to review (record it in `corrected_by`); never regenerate one whose image is unchanged; never overwrite a
  reviewed one (if its image changes, it leaves the library until a person approves it again). The key
  (`ADB1_Diagram-3.8_p40`; a table continued on the same page adds `_2`) names the figure across builds, because
  rowids don't. Tables are included only where their image holds more than their text (ticks, filled and empty
  circles, shading, a drawing): `run` asks the model once per table, with thinking off, and records a plain table as
  `not_needed` until its image changes.
- **The descriptions loop**: after each library build, the *Drawing descriptions* workflow lists what needs a model or
  a person (`describe.py pending`, no AI) in one issue labelled "descriptions". Drafting runs overnight on a computer
  with a vision model, every night from 01:30 (`describe.py auto --until 05:30`, a systemd user timer on the
  maintainer's PC): it builds the library in a worktree of the latest main, writes one drawing after another and reads
  it again, stops in time, and opens a pull request of drafts, or adds to the one still open, so a week of nights goes
  into one review. The same workflow can draft with a hosted model if `DESCRIBE_BASE_URL`, `DESCRIBE_MODEL`
  (repository variables) and `DESCRIBE_API_KEY` (secret) are set; it's off otherwise.
- **Ids**: regulations passages are `r<rowid>`, the person's files `f<rowid>`. Rowids change between library
  builds, so saved chats can point at a different passage after an update. Never rely on an id outliving its
  library: everything a chat saves of a passage carries its document's key and a fingerprint of its text
  (`core._brief`, `store.text_hash`), and `anchors.reanchor` points a chat's citations at the passages' new ids
  before the chat is shown or carried on (a reworded paragraph is marked `changed`, a missing one `gone`, with an id
  starting `g` that opens and cites nothing). A chat and each turn record their library's edition; when it has changed,
  or a file's passages have moved, the old search and read results are blanked (`core.forget_lookups`) so their ids
  can't be cited.
- **What's said about a citation**: besides dropping made-up ids, a turn records whether each cited passage was read
  in full or only seen as a search extract (`cites[id]["read"]`), and `core.check_figures` lists figures (a number
  with a unit) beside a citation that aren't in the passage cited. Both are shown as notes; neither removes anything.
  The figure check compares numbers only, and must stay quiet about figures the person gave: when you change it, run
  the test questions and read every flag, because a false alarm teaches people to ignore the note.
- **Projects**: a project is a folder inside the files folder. Its files are searched only in the project's chats;
  files at the top of the folder are searched in every chat, and a chat in no project searches only those. The
  project is fixed when a chat is created (`chat["project"]`); renaming a project moves its folder, its files' index
  entries and its chats. Only an empty project can be deleted from the app: deleting the person's files is for them
  to do. Plans for reading drawings and checking them against the regulations: `docs/plans/project-drawings.md`.
- **Prompts** live in `core.py` (`BASE_PROMPT`, nudges). People can replace the instructions in Settings, so the
  app must still work (citations checked, tools offered) with any instructions.
- **Writing**: British English in everything the person reads. Plain words, no marketing. Name documents the way
  practitioners do ("ADB Vol 1, para 2.13").
- **Licensing**: the bundled library may contain only material that can be redistributed (Open Government
  Licence). Don't add NHBC, LABC, BSI or other copyrighted material to `sources.json`; people add their own copies
  under Your files.
- **Code licence**: Para is AGPL-3.0-or-later (`LICENSE`). Only add dependencies, fonts or copied code under
  licences compatible with it (MIT, BSD, Apache-2.0, LGPL, GPL-3.0, OFL for fonts); check before adding. Keep the
  licence notice and source link in Settings → Updates & about.
- **Security**: keep the Origin check in `Handler._allowed` and the Host check in `Handler._host_ok` (a page that points
  its own domain at 127.0.0.1 must get nothing, on GET too). `/api/open` may only open http(s) URLs, the feedback
  address (`server.FEEDBACK`, one fixed mailto), the files folder, or files already in the files index. Don't add endpoints that read arbitrary paths.
- **Linux libraries**: the Linux build bundles Qt, its ICU, Python, a few X helpers (`X_HELPERS` in
  `packaging/app.spec`), and nothing else from the build machine's system; Python is a self-contained build (uv's
  python-build-standalone in `release.yml`), with its own OpenSSL and SQLite. The bundle's libraries are found before
  the system's, and the system's graphics drivers load some of the same ones (libstdc++, libgbm, zlib, expat…): an older
  copy of one made the window abort and llama-server lose the graphics card after a Mesa update (Mesa 26.2). The `.deb`
  depends on what the bundle needs (`packaging/linux/build.sh`; a t64 package name first, since its old name can be
  filled by another provider). A bundled library must not pair with a system one that has to be the same version:
  libxkbcommon-x11 from 22.04 beside a newer system libxkbcommon crashed Qt on X11 (Ubuntu 26.04, the newest Fedora), so it
  comes from the system. Programs the app starts get the system's environment (`updater.clean_env`,
  `engine.system_env`), never the bundle's `LD_LIBRARY_PATH`. When the bundle or the Depends change, run `sudo
  packaging/linux/test_distros.sh`.
- **Commits**: small, with a message that says why. Run the tests first.
- **Memory**: the built-in engine holds gigabytes, so it must never outlive the app or load what won't fit.
  `Bundled.start` checks free system memory plus free graphics-card memory (`available_ram_gb`, `free_vram_gb`)
  and leaves the GPU/CPU split to llama.cpp's `--fit` (don't pass `-ngl`). The graphics card comes first: `engine.recommend` suggests the biggest model that fits on the card's own memory (`graphics_cards`: nvidia-smi, the kernel's files for AMD and Intel on Linux, the display driver's registry entry on Windows), and falls back to system memory only when none fits or there's no card (Macs and integrated GPUs share it); on a Mac no model is offered or started below 16 GB of memory (`MAC_MIN_RAM_GB`): macOS and the apps leave an 8 GB Mac no room even for the 3B; after loading, `gpu_layers` reads from llama.cpp's log how many layers went on the card, and Settings says so; the engine stops after
  `IDLE_MINUTES` unused, on SIGTERM/SIGHUP, and when the app is killed outright or crashes (`engine.guard`: a
  shell waiting on a pipe only the app holds, or on Windows a job that closes with the app); a copy that still got
  left is stopped at the next start (`engine.pid`). External engines manage their own memory: don't add engine-specific unload calls.

## Adding things

- **A new document**: add it to `library/sources.json` (legislation: `path` on legislation.gov.uk; gov.uk: a
  collection or page path), run `library/build.py`, check its passages, and add a short name in `build.SHORT` if
  the automatic one is clumsy.
- **A new built-in model**: add it to `para/models.json` with the exact Hugging Face repo and file, size and memory
  needed. Test it answers with citations through the built-in engine before listing it. Add `"card_gb"` (card memory in GB, after the 0.5 GB reserve) where the size-based guess in `engine.memory_needed_gb`
  is too hopeful for the card: Granite 4.2 8B has 10, so it is suggested from an 11 GB card, not an 8 GB one. A model
  in several files lists the rest under `"parts"` (left as they are: llama.cpp finds them beside the first), one with
  a draft model names it in `"draft"` (started with `-md`), `"folder"` is where they sit in the repository, and
  `"args"` are extra llama-server options (`--spec-type`, a default reasoning effort). Apps before 0.2.14 download only
  `file`, so such an entry carries `"min_app"`, `"retired": true` and `"suggest": false` for them, and
  `"when_supported"` (`{"retired": false, "suggest": true}`) for an app new enough (`engine.for_platform`). Ties in
  `engine.recommend` go to the model listed first. To stop offering one, mark it
  `"retired": true` and `"suggest": false` (apps before 0.2.3 fetch this file and know only the second); don't
  delete it, or a copy someone downloaded stops working.
- **A new API endpoint**: in `server.Handler`, return JSON through `_send`, and add a check to `tests/test_app.py`.
- **A hosted service**: add it to `llm.HOSTED` (name, base URL, where it's based, the page for keys, an example
  model). It must take the standard `/chat/completions` API with a Bearer key; never add code for one service. A key
  is saved for one server only (`server.saved_key_for`): changing the address never sends it somewhere else.
- **A new llama.cpp build**: change `llama_cpp.tag` in `para/models.json` only after the 36 questions have been run on
  it through the built-in engine for the recommended models (`tests/ask_models.py`, compared in `docs/model-tests.md`),
  and check the asset names still match `llama_cpp.assets`. Installed apps then *offer* the build in Settings → Updates
  & about; none installs it unasked. Set `llama_cpp.min_app` to the first app version that can update the engine if
  older apps can't work with the build (they still use `tag` for a fresh install, so check that the flags
  `Bundled.start` passes mean the same). A build that fails its first start on someone's computer is remembered in
  `current.json` and not offered there again. Plan: `docs/plans/engine-updates.md`.
- **Graphics-card builds**: `llama_cpp.assets` maps each kind of computer to a release file. Vulkan (`windows-gpu`,
  `linux-gpu`) runs on NVIDIA, AMD and Intel cards and is what everyone else gets. An NVIDIA card gets a CUDA build
  (`windows-cuda-12`, `-13`, `linux-cuda-12`, `-13`: the build and its runtime, a list of two patterns; CUDA 13 needs
  driver 580 and a Turing card or newer, `engine.cuda_kind`). It goes in `engine/<tag>-cuda/` with the runtime's
  libraries beside `llama-server`, and must list a CUDA device (`--list-devices`), since a CUDA build that can't load
  its CUDA library runs on the CPU without a word. A first install keeps the Vulkan build beside it until it has
  loaded a model; a CUDA build that doesn't find the card, or won't load a model the first time, is replaced by the
  Vulkan one, and `no_cuda` in `current.json` keeps that computer on Vulkan from then on. Apps before this one read
  only the string keys, so keep those as strings. The CUDA builds have not yet been run on an NVIDIA card: test the
  36 questions on one before saying they're supported.
- **A new setting**: add the default to `paths.DEFAULTS` (only keys there can be saved), then the UI.
