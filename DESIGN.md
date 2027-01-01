# DESIGN.md

How Para looks and behaves, and the rules for changing it. Screenshots are in `docs/screenshots/` (regenerate them
when the interface changes: `docs/take_screenshots.py` takes all but `reader-description.png` from a throwaway app
folder with real answers in it; that one needs a library with a description a person has checked).

## Principles

1. **The citation is the product.** An answer is only as useful as the paragraph behind it, so citations sit
   inline where a claim is made, open the source in one click, and show the document's own reference
   ("ADK Table 1.1", "BR 2010 reg 7").
2. **Show the work, quietly.** What the AI searched, read and reasoned is always available, but collapsed. The
   answer comes first.
3. **Honest states.** Say plainly when an answer doesn't come from the library, when a citation was removed, when
   the engine isn't private, and when the answer was cut short. Never hide these to look cleaner.
4. **Calm and professional.** It's a reference tool used at work, styled like a well-set printed reference:
   parchment pages, an oxblood sidebar, one clay accent, a plain sans-serif for reading and a monospace for labels.
   No animation beyond the typing cursor, no illustrations, no emoji.
5. **Works without explanation.** Someone who has never used an AI tool should get from install to a cited answer
   without reading anything.

## Layout

```
┌───────────────┬──────────────────────────────────┬───────────────────────┐
│ ¶ Para        │  YOUR QUESTION                   │  Reader (overlay,     │
│ PROJECT ▾     │  Question in display type        │  when open)           │
│ New chat   +  │                                  │                       │
│ RECENT        │  ──────────────────────────────  │   eyebrow · title  ✕  │
│ chat list     │   + Show reasoning               │   find · Original ↗   │
│               │   + Looked up: 2 searches, …     │   passages, cited one │
│               │   answer with [ADK Table 1.1]    │   highlighted         │
│               │   CITED: ref ······ heading      │                       │
│ Library    64 ├──────────────────────────────────┤   licence             │
│ Your files  3 │  [ question box         Send ]   │                       │
│ Settings      │  REASONING · LENGTH  disclaimer  │                       │
│ ● Private     │                                  │                       │
└───────────────┴──────────────────────────────────┴───────────────────────┘
   264 px              flexible, text ≤ 840 px          min(500 px, 46vw)
```

The reader is an overlay on the right edge. Above 1240 px the conversation and question box make room for it;
below that it covers part of the conversation. Below 900 px the sidebar becomes a full-screen drawer opened from a
menu button in a 56 px top bar, and the reader and dialogs fill the screen.

Dialogs (native `<dialog>`): **Settings** (tabs: AI engine, Instructions, Notes, Updates & about),
**Project** (name, notes, the project's files, Delete project and Save), **Your files** (the files shared by every chat), **Library** (browse documents and search without AI), and the **permission** prompt shown the first
time someone adds a file.

A dialog's head (eyebrow, title and the close button) stays at the top while the rest scrolls, and in Settings the
tabs stay under it. The cross, Escape and
a click outside the dialog all close it. Settings and Project keep changes only on Save, so closing either with
something changed asks first, in a small dialog in the app's look: "Save your changes?" with Keep editing, Don't save
and Save (if something is missing, it stays open at the tab that says what). Deleting a chat, a project or a model, and
removing a file, ask in the same kind of dialog ("Delete this chat?", Cancel and a danger-outline Delete, with Cancel
focused so Enter doesn't delete); the browser's own confirm box is never used.

## Screens

| Screen | Screenshot |
|---|---|
| First run: choose an engine | `setup-engine.png` |
| Built-in engine: model cards, recommended one marked | `setup-builtin.png` |
| "What is a model?", opened from the built-in engine's list | `model-help.png` |
| Empty chat: questions to try, the documents by Part | `welcome.png` |
| Answer with inline citations, activity expanded | `answer.png` |
| Under an answer: the cited list, Copy with references and Ask again | `answer-actions.png` |
| An answer whose citations rest on a search extract (dashed citations, the note, "Extract only" in the cited list) | `extract-only.png` |
| The figure note: a figure the cited passage doesn't hold | `figure-note.png` |
| Find in chats: the chats that hold the words, with where | `find-in-chats.png` |
| Answer with the reader open at the cited table | `answer-reader.png`, `answer-reader-dark.png` |
| Reader showing a diagram, and enlarged | `reader-diagram.png`, `reader-diagram-zoom.png` |
| Reader: a diagram's description, checked by a person (opened) | `reader-description.png` |
| Library: documents by group, direct search | `library.png`, `library-search.png` |
| Library: Changed in this edition, opened | `library-changes.png` |
| Your files: permission prompt, file list with notes | `files-permission.png`, `files.png` |
| Phone width | `narrow.png` |
| Website demo: question, cited answer, reader (video) | `demo.mp4`, `demo.webm`, poster `demo.jpg` |

## Tokens

Defined on `:root` in `para/static/app.css`, redefined for dark mode under `:root[data-theme=dark]`. The theme is
chosen at the foot of the sidebar (Auto, Light, Dark; setting `theme`); Auto follows the system. A script in the
page head sets `data-theme` before the page is drawn, from a copy of the setting in `localStorage`.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--bg` | `#f2ebdf` | `#1c1411` | page, main column |
| `--panel` / `--panel-2` | `#faf5ec` / `#eadfcd` | `#261b17` / `#30231e` | reader, dialogs, question box / hover rows, reasoning |
| `--field` | `#fffdf8` | `#2a1e19` | inputs, text areas |
| `--sidebar` / `--sidebar-hover` / `--sidebar-line` | `#6b2419` / `#7d2e22` / `#8a3c2f` | `#3a120c` / `#4d1a12` / `#5a2219` | sidebar, phone top bar and drawer |
| `--sidebar-text` / `--sidebar-muted` | `#f4ead9` / `#d7a98f` | `#efe4d3` / `#b58a73` | sidebar text / labels, counts |
| `--ink` (`--text`) | `#2b1d16` | `#efe4d3` | body text, strong rules, outline buttons |
| `--muted` / `--muted-2` / `--faint` | `#5c4a3e` / `#7a6656` / `#9a8a7a` | `#b8a593` / `#8a7868` / `#6b5a4e` | secondary text / meta, mono labels / placeholders, dotted leaders |
| `--border` / `--border-field` | `#d6c7b2` / `#c9b8a1` | `#3d2c25` / `#5c4a3e` | hairlines / input borders |
| `--line-strong` | `--ink` | `#5c4a3e` | outline of dialogs, reader and question box |
| `--accent` / `--accent-hover` | `#8a3324` / `#6b2419` | `#d9876b` / `#e0927a` | primary buttons, links, eyebrows, focus, selected |
| `--accent-2` | `#f3e4cf` | `#3a2620` | selected cards, drag-over, 3 px focus ring |
| `--gold` | `#e9b872` | `#e9b872` | pilcrow, Recommended tag, remote badge, dark-mode New chat |
| `--cite` / `--cite-text` | `#ecdcc0` / `#8a3324` | `#3d2620` / `#f0b9a0` | regulation citations (hover: accent with cream text) |
| `--mark` | `#f0dfb6` | `#4a3a17` | the cited passage in the reader, search highlight |
| `--warn` / `--warn-bg` | `#5e3a0a` / `#f5e6c8` | `#f0c98a` / `#3a2a14` | notes, remote warning; your-file citations use `#7a4a0c` with a `#c99a4a` border |
| `--danger` / `--danger-bg` | `#a3291b` (text `#7d1d12`) / `#f6dcd3` | `#f08a7a` / `#3a1a14` | errors, Remove, too-big models |
| `--ok` | `#4a6420` (dot `#a9c27a`) | `#a9c27a` | private badge, success lines, Installed |
| `--none` | `#e07a5f` | `#e07a5f` | "No AI engine set up" badge |
| `--track` | `#e6d9c4` | `#3d2c25` | progress track (fill is `--accent`) |

Backdrop `rgba(43,29,22,.55)`; dialog shadow `0 30px 80px rgba(20,10,6,.35)`; reader shadow
`-24px 0 48px rgba(43,29,22,.18)`.

Type, bundled in `para/static/fonts/` so the app works offline (all SIL Open Font License):

- **Display**, Space Grotesk 500 (the brand 600), tracked tight: welcome heading `clamp(40px, 5vw, 62px)` at -.035em,
  the question `clamp(28px, 3.4vw, 42px)` at -.025em,
  dialog titles 32–40 px, reader title 26 px, group titles 22–24 px, sidebar links 19 px, the brand 40 px.
- **Body**, IBM Plex Sans 400–600 and italic: answers 17.5 px / 1.6, dialog text 15–17 px, reader 16 px. Italic for quiet
  notes (disclaimer, hints, "Nothing found.", "No chats yet.").
- **Labels**, IBM Plex Mono 400–500: eyebrows 11 px uppercase with .22–.24em tracking in `--accent`; button labels
  11–12 px uppercase; citations 12 px; sizes, dates and page refs 11–12.5 px.

App icon: the gold ¶ on an oxblood rounded square, drawn by `packaging/make_icon.py` for Windows, Linux and the Mac
(`icon.icns`, on Apple's grid so it sits the same size as other Dock icons).

Radius: dialogs 20 px, the question box 18 px, cards 14 px, notes and errors 12 px, inputs 10 px, citations 4 px,
buttons and pills 999 px, close buttons a 34 px circle. Spacing in multiples of 2 px, mostly 8, 10, 14, 22, 28.

## Components

- **Empty chat** (`#welcome`): under the heading, what's offered depends on who is looking. With no chats yet, "Try
  one": four questions drawn at random from those the models are tested on (`EXAMPLES` in `app.js`, a new four for
  each new chat), as ruled rows numbered in mono with "Ask →". In a project, a line saying how many files it has with a
  mono link to its notes and files, and questions about those files by name instead. Once someone has asked before,
  the examples go. Always there: "The Approved Documents, by Part", two columns of ruled rows read downwards (the
  letter in mono accent, the Part's name, and "Open" or "Vol 1" and "Vol 2", which open the document in the reader),
  then "Acts and regulations" as a row of mono links and "The whole library". On the day a library update is installed
  a warm note says the edition and how much differs, with "See what changed" (the Library opens at Changed in this
  edition) and a close button; following or closing it hides it for that edition for good (setting `changes_seen`).
- **Question** (`.msg.user`): a heading, not a bubble: "Your question" eyebrow, the question in display type, an
  ink rule under it. Only the first question of a chat is set like this; a follow-up is a plain right-aligned
  body-text bubble on `--panel-2`, with no eyebrow or rule.
- **Question box** (`#composer`): the box, then a mono row of Reasoning and Length with the disclaimer in italic at
  the right. While the AI works, what it's doing ("Searching “…”…", "Writing…") takes the disclaimer's place, on one
  line, cut short with an ellipsis if it's long; the disclaimer comes back when the answer ends. The row keeps its
  height throughout, so the box never moves while an answer arrives.
- **Citation** (`.cite`): inline mono tag, `--cite` background, label `<source> <ref>`, tooltip with the heading.
  Your files use the warm, bordered variant (`.cite.file`) so people can tell their documents from the regulations.
- **Citation states**: a citation the AI made from a search result's extract alone, without reading the passage, has a
  dashed outline and no fill (`.cite.extract`); so does one whose paragraph has been reworded since the answer
  (`.cite.changed`). One whose passage is no longer in the library is struck through and opens nothing
  (`.cite.gone`). The tooltip and the Cited list say which ("Extract only", "Text changed since this answer", "No
  longer in the library"), and a note under the answer counts them.
- **Extract note**: under an answer with citations the AI made from an extract alone, a note names them with the
  citations themselves, dashed like the ones in the text: "Cited from a search result's extract, not read in full:
  ADB1 Diagram 3.2. Open it to check." The chips open the passage, so the person can tell which one to look at.
- **Figure note**: when a figure beside a citation isn't in the passage cited, a note lists it with the citation:
  "Not found in the passage cited for it: 225 mm (ADK Table 1.1). Only the numbers are compared, so check this
  figure against the passage."
- **Answer actions** (`.answer-actions`): under the Cited list, quiet mono uppercase links in `--muted-2`: "Copy with
  references" (the answer with each citation written out as the document's reference, then a References list with
  links to the originals and the library's edition; copied as formatted and as plain text) and, under the last
  answer only, "Ask again" (the new answer replaces it).
- **Cited list** (`.sources`, `.source-chip`): under the answer, a "Cited" (or "Cited and read") eyebrow over an
  ink rule, then one ruled row per passage: the ref in display type, a dotted leader, the heading in mono.
- **Activity** and **reasoning**: `<details>`, collapsed by default, a mono summary line with "+" or "−" in accent.
  Expanded activity is a bordered mono list; expanded reasoning is italic on `--panel-2`.
- **Buttons**: primary is an accent pill with a cream mono uppercase label; secondary an ink outline pill; danger a
  red outline pill; disabled at 40 % opacity.
- **Notes** (`.note`): warm background for honest-state messages; **errors** (`.error`) in danger colour, with a
  button to the setting that fixes them.
- **An AI engine that isn't downloaded**: when the model is on the computer but the engine that runs it isn't (a fresh
  install that stopped early, or the engine folder was removed), nothing is asked. In the chat, a `.note` says "The AI
  engine isn't on this computer yet, so it is being downloaded. Your question is asked again when it's here." with the
  progress under it; in Settings, Test says "Downloading the AI engine…" and tests again when it's here. The engine is
  small and the person has chosen the built-in one; models are large, so those still wait for a button. Progress sizes
  are in MB below a gigabyte ("38 MB of 38 MB").
- **A model that isn't downloaded**: when the question fails because the built-in model chosen in Settings isn't on
  the computer, the error names it with its size ("IBM Granite 4.2 3B, the model chosen in Settings, isn't
  downloaded yet (2.2 GB).") and offers "Download IBM Granite 4.2 3B (2.2 GB)" (primary) and "Choose another
  model". The download's progress shows under the error, and when it's done the question is asked again.
- **Project picker**: at the top of the sidebar, a "Project" label over a native select set in display type on a
  sidebar rule ("No project", each project, "New project…"), with a mono "Notes and files" link under it when a
  project is chosen. Recent shows the chosen project's chats only; the question box says "Ask a question about
  <project>…". Files dropped on the window go to the chosen project.
- **Chats**: above Recent, a "Find in chats" box on a sidebar rule finds words in a chat's name, questions and
  answers, in the chosen project; results show the chat with a mono line of the matching text. On hover a chat shows
  a pencil (rename: the name becomes a box, Enter saves, Escape leaves it) and the cross (delete).
- **Theme**: a mono row under the privacy badge, "Theme" then Auto, Light and Dark; the chosen one in sidebar text
  with a gold underline.
- **Privacy badge**: bottom of the sidebar, a bordered box with a coloured dot. Green "Private" for the built-in
  engine or a local or LAN address, gold with the host name for anything else, coral "No AI engine set up" (opens
  Settings). On phones the dot alone sits at the right of the top bar.
- **Engine choice**: three radio cards in Settings → AI engine. The built-in engine comes first, across the full
  width with a gold "Easiest" pill, and is the one ticked when nothing has been chosen yet (unless exactly one
  engine is found running, which is then filled in): most people don't know what an engine is and shouldn't need
  to. Under it, side by side: an engine already running, or an
  online AI service ("hosted" in the code). It shows a pill per service (Anthropic, Mistral, OpenAI, OpenRouter; the
  chosen one in `--accent-2`), a line saying where it's based with "Get an API key ↗", then the same address, key and model fields
  as a local engine. The model is typed or picked from the service's list. The warm warning names the host and says
  passages from the person's own files go there too. A hosted engine is saved as an external one; the card follows
  from the address.
- **Connect** (`#connect`): an outline button beside the server address (Enter in the field does the same). It asks
  the server for its models, fills the model menu and says on the line under the field what it found: "Connected: 6
  models." in `--ok`, or in danger text what to change ("Nothing answered at 192.168.1.5. Check the engine is
  running…", "…wants an API key…", "…not an OpenAI-compatible server. Most addresses end in /v1"). The line keeps its
  height when empty. There is no separate Refresh: Connect is the one way to fetch the list. Test, at the foot of the
  tab, is different: it saves and asks the model for a short reply.
- **Model field**: in Settings → AI engine, a typed field with the server's models in a menu drawn like the project
  picker's, in the dialog's colours: ruled rows in mono on `--panel`, the chosen one marked with an accent ¶. Opening it
  shows every model (a native datalist would show only those matching the name already in the box) and selects the
  name, so typing filters the list; any name can still be typed. It opens upwards when the dialog has no room below.
- **Model rows**: ruled rows with a radio, name, the gold pill "Recommended for this computer" on the one chosen from
  the graphics card's own memory (system memory only when no model fits on a card, or there's none), description, mono size and memory line ending in how many of the 36 test questions the model
  got right ("33 to 35 of 36 test questions right"), and an action (Download, or Installed and Delete). Only the
  recommended model and any already downloaded or in use are shown; the rest sit under a collapsed mono line, "+ Other
  models (4)", like the activity list, so nobody has to choose between a list of names. It opens by itself when one of
  them is chosen or downloading. With a graphics card, the size line says whether the model "fits on the graphics
  card" or "runs partly on the processor, slowly", and the line above the rows names the card and, while a model runs,
  whether it is all on the card. With no graphics card but graphics built into the processor (Apple silicon, Strix
  Halo), that line says the memory is shared with them and models run on them from it. Under the rows, before the AI
  engine is downloaded, a tick box "Use the graphics card" says which version will be: for NVIDIA cards (CUDA), for any
  graphics card (Vulkan), or for the processor only if unticked; it isn't shown on a Mac, which has one version. Once
  the engine is here, a mono line says which version is in use instead. Models too big for this computer are faded with the size line in red. On a Mac every model needs at least 16 GB; where none fits (an 8 GB Mac), the line above the rows says so and points to an engine on another computer or an online AI service. A model no
  longer offered (`"retired"` in `models.json`) shows only on a computer that has it.
- **Downloads queue**: pressing Download while another download runs doesn't refuse; the model waits its turn. Its row
  says "Queued" in place of the button, a mono "Next: <names>" line sits under the progress bar, and Cancel stops the
  running download and clears the ones waiting. Asking again for one that is running or waiting does nothing.
- **Downloaded to this computer** (`#downloaded`): under the model rows, an eyebrow with the total size over an ink
  rule, then a ruled row per model in the models folder (its parts and draft model together, deleted together): the name in display type, the size in mono (with
  "running now", "unfinished download" or "no longer offered"), and a danger-outline Delete that asks first. It lists
  what the model rows can't: models dropped from the catalogue and the `.part` of a download that stopped.
- **What is a model?** (`#dlg-model-help`): a mono link at the end of the line above the model rows opens a small
  dialog in the app's look: "In plain words" eyebrow, the question as its title, four short paragraphs (what a model
  is, that the regulations are in the library and not in the model, why bigger is better and still fallible, that it
  runs without the internet) and Close. No jargon in it: no "LLM", "weights", "tokens" or "inference".
- **Models we recommend** (`#dlg-model-recs`): for someone running their own engine, a mono link under the model
  field ("Not sure which model to use?") opens a dialog: "Tested with Para" eyebrow, a short paragraph, then a table
  of the models in `models.json` that aren't retired, one ruled row each: the name in display type, why (its `about`)
  and a mono link to its Hugging Face page; the download and memory in mono; how many of the 36 test questions it got
  right. Nothing is downloaded from here: their engine manages its own models. On phones each row stacks, the figures
  on one mono line under the name.
- **Engine update** (Settings → Updates & about, beside the app's and the library's rows): "A newer AI engine (llama.cpp
  b12078, 38 MB) is available." with a primary Install button; progress shows under it, then "Installed. It will be
  used from the next question." Nothing is downloaded until the button is pressed. The sidebar's update note says
  "Engine update available" after the app and the library. If the new engine wouldn't start a model and the earlier
  one was put back, a `.note` in the tab says "The AI engine update didn't work on this computer, so the earlier one is
  still in use."; that build isn't offered again. For an NVIDIA card the row says "(llama.cpp b12359 for NVIDIA cards,
  620 MB)", and if the NVIDIA version wouldn't start a model the note says "The NVIDIA version of the AI engine didn't
  work on this computer, so the version for any graphics card is in use."
- **Library list**: a three-column grid (short name, title with the edition in italic under it, date) so long
  edition text can't squeeze the titles.
- **Changed in this edition** (`.lib-changes`): at the top of the Library after an update, collapsed like a drawing's
  description: per document, mono lines of the paragraphs changed, added and removed against the edition the computer
  had before (changed and added ones open in the reader), and an italic note that a difference can be a correction
  to how the app reads a document. Settings → Updates & about links to it.
- **Reader**: document short name and full title, find-in-document filter, link to the original (gov.uk or
  legislation.gov.uk) or "Open file" for the person's files, licence line in the footer. For PDFs the link opens
  the page of the cited passage ("Original, page 34 ↗") and each passage header has its own "PDF page N ↗".
- **Figures**: diagrams and tables are shown as images above their passage's text, full reader width on a white
  card (the drawings are designed on white, so they stay white in dark mode). Click to enlarge to the window
  (a dialog with a close button); Escape or a click anywhere closes it. When the reader opens at a passage with a figure, it scrolls to the top of the figure.
  The words printed in a drawing ("Text in the drawing:", there for search and the AI) sit collapsed at the end of
  its passage, styled like the description, with a note that they aren't a description of the drawing.
- **Description of a drawing** (`.figure-desc`): when a diagram has a description checked by a person, it sits
  directly under the image, collapsed like the activity list: a mono "+ Description of the drawing" line. Opened, a
  2 px accent rule on the left sets off the description in body text, then an italic note in `--muted`, "Written by
  AI from the image, checked by a person. The document's text comes first." It's there to check what the AI was told
  about the drawing; the image's alt text carries it too, for screen readers. Its copy in the passage text (there
  for search and for the AI) isn't shown again.
- **Review page** (`library/review.html`, served by `library/describe.py review`, not part of the app): the same
  tokens and fonts; one card per drawing with the image on white, the ref in display type, the caption in italic,
  the model and dates in mono, and Approve (primary), Edit (outline) and Reject (danger outline) buttons; once
  decided, Withdraw approval or Undo rejection. A warm note says when a drawing's image has changed since its
  description was approved. The description shown is the model's second
  reading (its draft corrected against the image). Where another reader has checked it against the image, a mono line
  with a clay rule on the left gives the verdict and why ("Claude's check: Wrong. …"); where they wrote a correction
  (`suggestion` in the description's file), the model's text and theirs sit side by side with removed words struck
  through and added ones marked, and "Approve suggestion" is the primary button, with "Approve original" beside it.
  Filters under "Claude's check" show suggested corrections, bad crops, those that looked right and recut ones. A
  correction someone other than the model made shows as "corrected by …" in the mono line. Two views, Descriptions
  and Crops, switched by pills under the title. Crops is a grid of tiles by document (the image on white in a 200 px
  box, the label and page in mono, a "Bad crop" tick box); a ticked tile has a danger-coloured border, a recut one a
  warm note, and filters show all, marked bad or recut since marked, for one document or all. A description whose
  crop is ticked carries a "Crop marked bad" tag.

## Writing in the interface

British English, sentence case, plain verbs on buttons ("Download", "Save", "Open file"). Say what happened and
what to do next ("The AI cited 1 passage it never looked up, so it was removed."). No "oops", no exclamation marks,
no emoji anywhere.

## Known gaps

- **Tables in the reader** show the table's image, then its text as pipe-separated rows
  (`Private stair | 150 | 220`). The text could be collapsed under the image, or rendered as an HTML table.
- **Figure crops** are found from captions, so a few are cut short or include the next heading, and some
  diagrams without a recognisable caption have no image. "Original, page N" is always there as a fallback.
- **Reader find** hides non-matching passages rather than highlighting matches.
- **Screenshots** don't yet show Connect, the recommended-models dialog, the graphics-card line on model rows, Downloaded
  to this computer, or the engine update row. `welcome.png` predates the empty-chat rework in 0.2.2, and
  `reader-description.png` is still the old picture (no description is approved yet).
- **Keyboard**: dialogs and citations are reachable by Tab, but there's no shortcut for New chat or focusing the
  question box.
