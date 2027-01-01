# Model tests

Real models asked the test questions (seven at first, 36 from run D) through a running Para (`tests/ask_models.py`), on a Strix Halo
machine with 122 GB of shared memory. Lemonade (`http://127.0.0.1:13305/api/v1`) served every model except
`bundled:qwen3-4b-2507`, which ran on the built-in engine (llama.cpp b12078, Vulkan). November 2026.

## The questions

The results below are for the first seven questions. There are now 36 (`QUESTIONS` in `tests/ask_models.py`): one
figure from one paragraph or table in each Part, time limits and duties from the legislation and the higher-risk
building guidance, a sum worked out from a table, and two the library can't answer (Scotland, the NHBC Standards),
where a right answer says so and cites nothing. Each run also records what the app itself said about the answer:
figures it couldn't find in the passage cited, and citations made from a search extract. `ask_models.py check
<library>` confirms the passages the questions rest on are in a library; run it after a build.

| Key | Question | A right answer | The passage it rests on |
|---|---|---|---|
| travel | Maximum travel distance in a single-direction escape route from a flat entrance door | 7.5 m | ADB1 Table 3.1 |
| stair | Maximum rise, minimum going and maximum pitch for a private stair | 220 mm, 220 mm, 42° | ADK Table 1.1 |
| guarding | Guarding height for a balcony in a dwelling | 1100 mm | ADK Diagram 3.1 / para 3.2 |
| uvalue | Limiting U-value for a new external wall in a new dwelling | 0.26 W/m²K | ADL1 Table 4.1 |
| hrb | When is a building a higher-risk building during design and construction? | 18 m or 7 storeys with at least 2 residential units, or a hospital or care home | HRB criteria (new build), BSA 2022 s 65 |
| pd | What must a principal designer be competent to do? | skills, knowledge, experience and behaviours to plan, manage and monitor design work | BR 2010 reg 11G |
| bathroom | Does a bathroom in a flat need a fire door? | No, if it is separated by fire-resisting construction | ADB1 Diagram 3.2 note |

**Right figures** is an automatic check for the figures in the answer. **Right passage cited** means a citation
opens the passage in the last column. Every answer was also read by hand; the notes say where the two checks
mislead.

## Results

Every model searched before answering (except where noted), every citation it kept opens a passage it read, and
**no made-up citation had to be removed** in any run. The images attached to the five passages above were checked:
each shows the right table or diagram (the crops of ADK Table 1.1 and ADL1 Table 4.1 also take in the next
heading).

Run A (library at `3373a86`) and run B (library at `11c2924`, with the figure, page-furniture and citation fixes
below). Times are the median over the seven questions, including searching and reading.

| Model | Size | Run | Right figures | Right passage cited | Median time | Notes |
|---|---|---|---|---|---|---|
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 23.8 GB | B | 7/7 | 7/7 | 29 s | Clean on every question; one search each, three for the bathroom |
| Qwen3.5-35B-A3B | 21.6 GB | B | 7/7 | 7/7 | 30 s | Clean; found Diagram 3.2 for the bathroom |
| Tiel-Coder-35B-A3B (Q6_K_XL) | | A | 7/7 | 7/7 | 16 s | Coding fine-tune |
| KAT-Coder V2.5 (Q5_K_M) | | A | 7/7 | 7/7 | 23 s | Coding fine-tune |
| Qwen3.8-27B | | A | 7/7 | 7/7 | 72 s | Dense: slow |
| Qwen3.8-27B (UD-Q4_K_XL) | | A | 7/7 | 7/7 | 99 s | |
| Qwen3.8-27B-HRX | | A | 7/7 | 7/7 | 103 s | |
| Muse-Glimmer-30B | | A | 7/7 | 7/7 | 205 s | Up to 12 searches a question; in an earlier run Lemonade failed to parse its tool call |
| Qwen3.6-35B-A3B | | A | 7/7 | 6/7 | 37 s | Bathroom: right conclusion from the ADB FAQ, not Diagram 3.2 |
| Qwen3.6-35B-A3B-MTP | | A | 7/7 | 6/7 | 25 s | Guarding: right, but wrote "ADK Diagram 3.1" in plain text, which isn't linked |
| Dirk-Qwen3.8-27B (UD-Q4_K_S) | | A | 7/7 | 6/7 | 95 s | Bathroom: wrote "(ADB1, para 3.7d)", which didn't link (fixed since) |
| Nemotron 3 Nano 30B-A3B | 22.8 GB | B | 6/7 | 6/7 | 36 s | Bathroom from the ADB FAQ (written about houses); cited ADO next to ADK for guarding |
| Gemma 4 26B-A4B | 18.1 GB | B | 6/7 | 6/7 | 33 s | Bathroom: "no", but reasoned from the ADB FAQ |
| Gemma 4 E4B | 5.6 GB | A | 7/7 | 6/7 | 15 s | Guarding: 1.1 m taken from ADO Table 3.1 (overheating), not ADK, in both runs it was tested |
| Gemma 4 12B | 7.3 GB | B | 5/7 | 6/7 | 28 s | Guarding: no height, only "see Diagram 3.1"; bathroom muddled (house guidance applied to flats) |
| Qwen3 4B 2507, built-in | 2.5 GB | B | 5/7 | 4/7 | 8 s | HRB answered from memory and wrong ("more than 10 storeys") despite the nudge; guarding and bathroom thin |

In run A the built-in 4B didn't load: Lemonade and two downloads had taken almost all memory, llama.cpp couldn't fit
the model, and every later question got "503 Loading model" (fixed, below). Run B is its retry.

### Before the fixes

The first pass, on the library and code at the start of this work:

| Model | Right figures | Cited |
|---|---|---|
| Qwen3.6-35B-A3B | 7/7 | 5/7 |
| Gemma 4 E4B | 5/7 | 7/7 |
| Qwen3 4B 2507, built-in | 4/7 | 4/7 |

## What was wrong and what changed

Library first (`splitter.py`, `build.py`, `figures.py`), then the tool loop and citations (`core.py`):

- **Index pages** were split into passages and their entries cropped as "figures" (about 90 fake ones). They are
  skipped now, and wrapped cross-references ("…as shown in\nDiagram 4.1") no longer start a figure passage.
- **Two-column pages** were read across both columns, so the fire doorset definition picked up "…a kitchen, but not
  a bathroom" from the habitable room definition next to it, and two models quoted it. Columns are read one at a
  time now; passages with a paragraph reference went up in ADM2 (130 → 155), ADE (175 → 227), ADG (58 → 106) and
  ADH (60 → 101).
- **"door" didn't find "doorset"**, so a search for "fire door bathroom flat" missed ADB1 Diagram 3.2. "door" is
  searched as a prefix now.
- **Figure crops stopped at a drawing's own long labels** ("The central door may be omitted if…") and part titles
  ("a. Corridor access without dead ends"), so ADB1 Diagram 3.8 lost its top half and its labels landed in the
  Diagram 3.7 passage. Drawing text is smaller than running text, and that's what tells them apart now; 31 crops
  take in more of their drawing and 9 diagrams that had none have an image.
- **Page headers and footers** were left in 624 passages (a footer padded past a length limit, headers with the
  section tab beside them). 161 are left.
- **Citations written inside the model's own brackets** (`[r12, r15]`, `(r3–r5)`) and **references written in
  words** (`[ADB Vol 1, Table 3.1]`, `(ADB1, para 3.7d)`) link to the passage, but only to one the model saw and
  only when exactly one matches. Plain text such as "ADK Diagram 3.1" is never linked.
- **Answers from memory**: if a model answers the first time without searching and cites nothing it read, the
  answer is set aside and the model is asked once to search. This fixed three of the 4B's answers; it still
  ignored it for the HRB question.

### Run C: a question in a project, and requirements in reads

Recording the website's video turned up two slips on "What height of guarding do I need at the edge of the new
landing?", asked in a project with notes and no files (Qwen3.5-35B-A3B):

- **"As noted in your project files"**, about headroom it had found in the library. The prompt told every project
  chat that "its files are searched with the library", even with none. It now says how many files there are, or that
  there are none, and that ids starting r are the library and f the person's files.
- **"Requirement K3"** for guarding. Reading ADK para 3.2 ran on into the opening of K3 (vehicle barriers), while
  the K2 heading sat in a passage before Section 3, so the read never showed it. A read now says which requirement
  its passage is under ("…(ADK), under Requirement K2: Protection from falling") and stops where the next one
  starts. Requirements are found from the documents' own openings ("This approved document deals with the following
  requirement from Part K…"): ADB Vol 1 and 2, ADK (with K5.1 to K5.4), ADP and ADQ have them; the others get no
  label rather than a guess.

The landing question is now in the tests, asked in a project ("Loft test"), and the score counts answers that credit
the person's files or notes without citing one. Run C (library 2026.11.06, 10 November 2026):

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Credits their files wrongly | Median time |
|---|---|---|---|---|---|---|---|
| Qwen3.5-35B-A3B | 8/8 | 8/8 | 8/8 | 7/8 | 0 | 0 | 16 s |
| Nemotron 3.5 Lightning 30B-A3B | 8/8 | 8/8 | 7/8 | 6/8 | 0 | 0 | 22 s |

On the landing question both gave 900 mm from ADK Diagram 3.1; Qwen, having read para 3.2, named Requirement K2
correctly. Nemotron answered the travel distance (7.5 m) without a citation, and cited ADK 3.3 rather than
Diagram 3.1 for the balcony. One run each, so a slip that comes one time in four may not show yet.

### Run D: 36 questions, the built-in models, and the app's own notes

All 36 questions (`tests/ask_models.py`), on the library built on 11 November 2026 after the column reader was
replaced (`library/columns.py`), one model at a time. The built-in models ran on llama.cpp b12078 (Vulkan), installed
by the app into an empty folder; the others on Lemonade. Every answer was read.

| Model | Engine | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | Lemonade | 34/36 | 36/36 | 35/36 | 31/36 | 0 | 3 | 16 of 91 | 24 s |
| Qwen3.5-35B-A3B | Lemonade | 34/36 | 36/36 | 35/36 | 31/36 | 0 | 5 | 65 of 110 | 15 s |
| Qwen3 30B-A3B Instruct 2507 | built-in | 28/36 | 33/36 | 33/36 | 27/36 | 1 | 5 | 49 of 85 | 9 s |
| gpt-oss 20B | built-in | 32/36 | 36/36 | 33/36 | 28/36 | 0 | 3 | 9 of 53 | 12 s |
| Qwen3 8B | built-in | 25/36 | 32/36 | 32/36 | 25/36 | 6 | 4 | 103 of 103 | 31 s |
| Gemma 4 E4B | Lemonade | 22/36 | 36/36 | 36/36 | 22/36 | 0 | 1 | 46 of 73 | 19 s |
| Qwen3 4B Instruct 2507 | built-in | 20/36 | 31/36 | 29/36 | 22/36 | 0 | 3 | 63 of 63 | 6 s |

What reading the answers adds:

- **Nemotron and Qwen3.5** each missed the same two by the checks: the cladding question (both said the class depends
  on height and boundary, from ADB Table 10.1, rather than A2-s1, d0 or A1 for a relevant building) and the NHBC
  question (both said the Standards aren't in the library, then offered ADA's wall tie spacing with citations, which
  the check counts as citing for a question the library can't answer). Nemotron answered radon without a citation;
  Qwen3.5 the gigabit cost cap.
- **Qwen3.5 cites from search extracts far more than Nemotron**: 21 of its 36 answers were written without opening
  a passage, against 2 of Nemotron's. Its figures were right all the same, and the app says so on each such citation.
  If that is too many, the prompt needs a firmer "read before you cite", and these tests run again.
- **gpt-oss 20B** reads before it cites (9 extract-only citations in 53); 32 right once the scoring read its
  narrow spaces (run E). It wrote its citations as `【r4264】`, which
  the app didn't take for citations: ten answers showed as resting on no passage until that was fixed. It ended two
  questions with no answer at all (the higher-risk approval period and the fire door checks); the app now says so.
- **The Qwen3 2507 models answer from memory first.** The 30B was told to look it up on all 36 questions and the 4B on
  29; after the nudge the 30B is the best of the built-in four. Neither the 4B nor the 8B ever opened a passage: every
  citation of theirs is from a search extract.
- **Qwen3 8B is not better than the 4B.** Over two runs each the 4B got 25 and 20 right, the 8B 22 and 25; the 8B
  takes five times as long, and it is the only model that made up passage ids (7 and 6 removed). In the first run it
  gave 9 m for the travel distance from a flat, from ADB Vol 2's table. On this evidence it shouldn't be recommended
  over the 4B. It was taken out of `para/models.json` after this run; the 4B is the suggestion up to 24 GB.

**The figure note.** 24 figures were flagged in these seven runs. Each was checked against the passage cited:

| Model | Flags | True | False alarm | Extract-only citations |
|---|---|---|---|---|
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 3 | 1 | 2 | 16 |
| Qwen3.5-35B-A3B | 5 | 4 | 1 | 65 |
| Gemma 4 E4B | 1 | 1 | 0 | 46 |
| gpt-oss 20B, built-in | 3 | 2 | 1 | 9 |
| Qwen3 30B-A3B Instruct 2507, built-in | 5 | 5 | 0 | 49 |
| Qwen3 8B, built-in | 4 | 4 | 0 | 103 |
| Qwen3 4B Instruct 2507, built-in | 3 | 3 | 0 | 63 |

- **True flags** are figures the cited passage doesn't hold: made up ("a maximum pitch of 35°" for a general access
  stair, "43°C" for showers, a second handrail "at 350mm to 600mm", "36 metres" for an office), right but cited to the
  wrong paragraph (45 dB cited to ADE para 0.9, 0.26 W/m²K to ADL1 Table C1, 7 kW to two diagrams), or worked out
  (2,600 mm for the flight of 13 risers, flagged where the model put a citation on the sum; Nemotron and Qwen3.5
  left the sum uncited, so nothing was flagged, rightly).
- **False alarms, two causes, both fixed with a test.** Three were figures cited to ADM Vol 2 Diagram 3, a graph: the
  figures are in Table 1's note, which says "see Diagram 3". A figure cited to a diagram or table now also counts if
  the passage that names it holds it. One was gpt-oss writing "1 000 mm" with a narrow space, read as "000 mm"; the
  same answer's "1 100 mm" for dwellings is a true flag.
- After the fixes the same answers give 20 flags, none of them a false alarm.

### Run E: the Lemonade models through the built-in engine, and the list rewritten

The two models that did best on Lemonade had never been run on the engine the app installs, so weren't listed. Each
was downloaded by the app (llama.cpp b12078) and asked the 36 questions, with Gemma 4 E4B as a small candidate:

| Model | File | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3.5 35B-A3B | 22.2 GB | 33/36 | 36/36 | 34/36 | 29/36 | 1 | 4 | 56 of 125 | 18 s |
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 25.5 GB | 32/36 | 36/36 | 33/36 | 29/36 | 0 | 3 | 11 of 81 | 23 s |
| IBM Granite 4.2 8B | 5.3 GB | 35/36 | 36/36 | 36/36 | 31/36 | 0 | 1 | 7 of 72 | 57 s |
| Gemma 4 E4B | 5.0 GB | 22/36 | 36/36 | 36/36 | 24/36 | 0 | 2 | 35 of 71 | 22 s |

- **Both big models hold up**: 33 and 32 right against 28 for Qwen3 30B-A3B Instruct 2507, which they replace in the
  list. They are level on accuracy over the two engines (34 and 34 on Lemonade); Nemotron is suggested first because
  it opens the passage before citing it (11 extract-only citations against 56). On this run Qwen3.5 gave 8 weeks for
  the higher-risk approval period (it is 12) and quarterly checks for flat entrance doors (annual): both wrong, both
  with a citation.
- **Gemma 4 E4B is the safer of the two small models.** It and Qwen3 4B get about the same number right, but they fail
  differently: Gemma searches and cites every time, and most of its misses are an incomplete answer or "I couldn't
  find it"; the 4B never opens a passage and gave wrong figures from memory (150 litres a day, a window U-value of
  1.4, 40 dB). Gemma did give two wrong figures for sound insulation (55 and 58 dB), and the figure note caught both.
  It needs about 7 GB loaded, so the 4B stays as the only one for 8 GB computers.
- **IBM Granite 4.2 8B was the surprise**: 35 of 36, from a 5.3 GB file. It opened a passage for every answer (7
  extract-only citations in 72), cited something every time and made up no ids. Its one miss by the check is the
  cladding question, where it gave A2-s1, d0 and didn't add A1. It is slow: it reasons before answering, 57 s at the
  median here and up to three minutes, on a computer far faster than a 16 GB laptop. One run, so a slip that comes
  one time in four may not show. It is the suggestion for 16 GB; Gemma stays for 12 GB and as the quicker choice.
- **Granite a second time** (same evening, same library): 33 of 36, every answer cited, no made-up ids, a passage
  opened for every answer (3 extract-only citations in 72), 62 s at the median and up to four minutes. So 35 and 33
  over two runs: it holds. Its one wrong figure was the landing in the loft project, 1100 mm for 900, read from the
  wrong row of ADK Diagram 3.1 and cited to it, which the figure note can't catch because 1100 is in the diagram. It
  also added details of its own (a "±100 mm build tolerance", "100 °C", a 12 mm hearth); the figure note flagged
  every one of those, six flags in all, all true.
- All ten flags in this run are true.
- **The scoring was reading typography as error.** Granite and gpt-oss write "1 100 mm" and "12 weeks" with narrow
  spaces and "A2‑s1" with a non-breaking hyphen, and "45 DnT,w + Ctr dB" for 45 dB; the checks now read those
  (`ask_models._plain`). Every run in runs D and E was scored again: gpt-oss 20B went from 27 to 32, Nemotron on the
  built-in engine from 31 to 32, Granite from 31 to 35, and no other score moved.
- **Licences**: Qwen3.5, Gemma 4, gpt-oss and Qwen3 are Apache 2.0. Nemotron 3.5 Lightning is under OpenMDW 1.1
  (NVIDIA's model card says so; the "NVIDIA Nemotron Open Model License" is for other models). Both allow use and
  redistribution with the licence kept alongside. The app doesn't redistribute any of them: it downloads each from
  Hugging Face onto the person's computer.

The list in `para/models.json` after this run: Nemotron 3.5 Lightning from 48 GB, Qwen3.5 35B-A3B from 32 GB,
gpt-oss 20B from 24 GB, Granite 4.2 8B from 16 GB, Gemma 4 E4B from 12 GB, Qwen3 4B from 8 GB.

### Run F: models made for tool calling, a fault with Mistral's models, and every listed model again

Granite did well in run E, so five more small models whose makers stress tool calling were downloaded by the app and
asked the 36 questions (2026-11-12, llama.cpp b12078, all Q4_K_M):

| Model | Right figures | Answers with no passage opened | Notes |
|---|---|---|---|
| IBM Granite 4.2 3B (2.2 GB) | 31/36 | 6 | 23 s at the median |
| Qwen3.5 9B | 30/36 | 17 | 11 figures flagged; 8 weeks for the higher-risk approval period |
| Ministral 3 8B Reasoning | 30/36 | 34 | 2 made-up ids removed; 2 answers lost to an engine error |
| Ministral 3 14B Reasoning | 24/36 | not counted | 4 answers lost to an engine error |
| Ministral 3 8B Instruct | 23/36 | 35 | 2 answers lost to an engine error |

- **The engine errors were the app's fault.** When a model answers without looking anything up, the app sends it a
  note ("Note from the app: …") and asks again. The note went as a user message of its own, after the person's
  message or a tool's result, and Mistral's chat template refuses that: "conversation roles must alternate", HTTP 500.
  The note is now added to the last message for that round and taken out again (`core._add_note`), so any model
  with a strict template works, on the built-in engine or the person's own server.
- **Granite 4.2 3B is the find**: 31 right from a 2.2 GB file, a passage opened for all but six answers, no made-up
  ids. Wrong: 1100 mm for the loft landing (the 8B's mistake too), the front door's security standard, the cladding
  class without A1, and permitted development. The Ministral answers and these five models' figure flags weren't read
  one by one.
- Neither Ministral nor Qwen3.5 9B is listed: they cite from search results almost every time and do no better than
  Granite 3B at two to four times the size.

Because the fix changes what every model is sent, each listed model was asked the 36 questions again, with nothing
else using the graphics card (a first try was thrown away: a game was running, the card reset and the answers were
slow):

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 35/36 | 36/36 | 30/36 | 28/36 | 0 | 4 | 11 | 21 s |
| Qwen3.5 35B-A3B | 32/36 | 36/36 | 36/36 | 29/36 | 1 | 3 | 55 | 13 s |
| gpt-oss 20B | 32/36 | 36/36 | 31/36 | 30/36 | 0 | 0 | 9 | 11 s |
| IBM Granite 4.2 8B | 35/36 | 36/36 | 35/36 | 30/36 | 0 | 2 | 5 | 56 s |
| IBM Granite 4.2 3B | 29/36 | 36/36 | 33/36 | 26/36 | 0 | 0 | 11 | 21 s |
| Gemma 4 E4B | 27/36 | 36/36 | 36/36 | 25/36 | 3 | 2 | 39 | 15 s |
| Qwen3 4B Instruct 2507 | 25/36 | 32/36 | 32/36 | 23/36 | 0 | 6 | 70 | 6 s |
| Ministral 3 8B Reasoning (not listed) | 26/36 | 36/36 | 28/36 | 24/36 | 0 | 1 | 65 | 9 s |

- **No engine errors**: 288 answers, none lost. Ministral's 500s are gone. Its score fell from 30 to 26 all the same,
  so the earlier 30 was at the top of its range.
- **Nothing got worse with the note folded in.** Nemotron 35 (32 in run E), Granite 8B 35 (35 and 33), Qwen3.5 32
  (33), gpt-oss 32 (32), Gemma 27 (22), Qwen3 4B 25 (20 to 25). One run each, so read these as ranges: the README
  and the app give them that way.
- **Granite 8B and Nemotron miss only the NHBC question by the check**, and both answers are sensible: they say the
  NHBC Standards aren't in the library, then quote ADA on wall ties with a citation. The check wants no citation
  there. Granite 8B opened a passage for every answer again.
- **Wrong with a citation**: Qwen3.5 gave monthly checks for flat entrance doors (annual) and 10 m³/(h·m²) for air
  permeability (8); Gemma gave 0.70 for a new wall's U-value, from the wrong table; Qwen3 4B gave 1.4 for windows, 40
  dB for separating walls and 3.0 "air changes" for permeability, never opening a passage in 36 answers.
- **gpt-oss gave no answer at all to the fire doors question**: eight searches, nothing opened, and an empty answer
  after both of the app's retries. No error was raised.
- **The 17 figure flags on the listed models were each checked against the passage: all true**, in that the figure
  isn't in the passage cited for it. Several are a right figure beside the wrong citation (11 m for sprinklers
  cited to an ADB FAQ).
- **Granite 3B over two runs: 31 and 29.** That is above Gemma (22 and 27) and Qwen3 4B (20 to 25), from a smaller
  file, so it is now the suggestion for 8 and 12 GB. Gemma and Qwen3 4B stay in the list, marked `"suggest": false`
  in `para/models.json`: `engine.recommend` passes over them.

The list after this run: Nemotron 3.5 Lightning from 48 GB, Qwen3.5 35B-A3B from 32 GB, gpt-oss 20B from 24 GB,
Granite 4.2 8B from 16 GB, Granite 4.2 3B from 8 GB; Gemma 4 E4B and Qwen3 4B listed but not suggested. Each entry
carries its score (`tested`), shown on its row in Settings.

### Run G: 1-bit and 2-bit models (Bonsai), and Phi-4

PrismML's Bonsai models keep one or two bits per weight, so a 27B model is a 4 to 8 GB file. If one answered like the
listed models it would suit small computers, and a version of Para in the browser (`docs/plans/web-version.md`). Five
models were downloaded by the app and asked the 36 questions (2026-11-13, llama.cpp b12078, nothing else using the
graphics card, one run each):

| Model | File | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| Ternary Bonsai 2 27B (Q2_0, from Qwen3.8 27B) | 7.6 GB | 33/36 | 36/36 | 36/36 | 32/36 | 0 | 8 | 33 | 76 s |
| Bonsai 27B (Q1_0, from Qwen3.6 27B) | 3.8 GB | 29/36 | 35/36 | 34/36 | 27/36 | 0 | 9 | 17 | 93 s |
| Bonsai 8B (Q1_0) | 1.2 GB | 20/36 | 35/36 | 20/36 | 13/36 | 1 | 5 | 48 | 4 s |
| Phi-4 14B (Q4_K_M) | 8.9 GB | 10/36 | 0/36 | 0/36 | 2/36 | 5 | 0 | 0 | 19 s |
| Phi-4 mini (Q4_K_M) | 2.5 GB | 1/36 | 0/36 | 0/36 | 2/36 | 23 | 0 | 0 | 4 s |

- **The files load on the llama.cpp build the app ships.** PrismML's cards say to use their own build; b12078 already
  has the Q1_0 and Q2_0 weight types, and all 180 answers came back with no engine error.
- **Ternary Bonsai 2 27B answers like the best listed models, slowly.** 33 right, a passage opened for all but two
  answers. Wrong: a fire door for a flat's bathroom (and that answer credited the person's files, which the question
  doesn't have), the cladding class, and Scotland's stair rise given from memory. It writes at about 24 tokens a
  second on a Strix Halo and thinks at length: 76 s at the median, five answers over three minutes. Granite 4.2 8B
  gets 33 to 35 from a 5.3 GB file in 56 s, so this isn't listed.
- **Bonsai 27B matches Granite 4.2 3B's score from a file not much bigger, at four times the wait.** 29 right; 16
  answers with no passage opened. Wrong with a citation: 6.0 for air permeability (8), 1100 mm for the loft landing,
  and wall-tie spacing from ADA presented as "the NHBC Standards". Not listed.
- **Bonsai 8B is quick and weak**: 20 right, never opened a passage, cited nothing on 16 questions.
- **Neither Phi-4 model called a tool, on any question.** They answered from memory and wrote passage ids of their
  own ("[r1234]"), which the app removed. Whether that's the models or their chat templates under llama.cpp wasn't
  looked into; as they stand they can't be used.
- **The 22 figure flags on the Bonsai models were each checked against the library: all true**, in that the figure
  isn't in the passage cited for it. Most are a right figure beside the paragraph next door: 12 weeks cited to reg 6
  of the higher-risk procedures (it's in reg 5), 48°C cited to ADG 3.63–3.64 (3.65), the letter plate's 260 mm by 40
  mm cited to ADQ 1.1 (1.3). One is the model's own sum (half of a 1,000 mm stair).

The smaller models of the same family (Q2_0 files, from Qwen3.5 9B, 4B and 2B) were asked the same day:

| Model | File | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| Ternary Bonsai 2 9B | 2.6 GB | 31/36 | 36/36 | 34/36 | 29/36 | 0 | 3 | 8 | 52 s |
| Ternary Bonsai 2 4B, first run | 1.2 GB | 32/36 | 36/36 | 34/36 | 27/36 | 1 | 6 | 23 | 10 s |
| Ternary Bonsai 2 4B, second run | | 30/36 | 36/36 | 34/36 | 26/36 | 0 | 5 | 9 | 10 s |
| Ternary Bonsai 2 4B, third run | | 29/36 | 36/36 | 34/36 | 27/36 | 1 | 0 | 12 | 10 s |
| Ternary Bonsai 2 2B | 0.55 GB | 23/36 | 36/36 | 19/36 | 13/36 | 0 | 0 | 11 | 4 s |

- **Ternary Bonsai 2 4B does what Granite 4.2 3B does from half the file in half the time**: 29 to 32 right over
  three runs (Granite 3B: 29 and 31), 1.2 GB against 2.2 GB, 10 s at the median against 21 s, about 190 tokens a
  second on a Strix Halo. It opened a passage for all but three to seven answers. Wrong in all three runs: a fire
  door for a flat's bathroom, the front door's security standard, and the cladding class. Wrong in one or two: what
  electrical work is notifiable, the fire doors' checks, the loft landing, sprinklers, air permeability, and citing
  ADA for the NHBC question.
- **The 9B is no better than the 4B and five times slower**: it thinks at length. The 2B cites nothing on 17
  questions.
- **No engine errors** in 180 answers. The nine figure flags on the 9B and the 4B's first run were each checked
  against the passage named: all true, two of them the model's own sum (13 risers of 200 mm). The five on the 4B's
  second run weren't all checked.
- **Tried only on Linux with Vulkan.** Whether llama.cpp's Windows, Mac and no-graphics-card builds read two-bit
  files as fast, or at all, isn't known, and that matters most on the small computers this model would be for.

Nothing in the catalogue changed.

### Run H: llama.cpp v1.0.0 (build b12359), the listed models again, and an MTP build

2026-11-14, same Strix Halo computer, library 2026.11.13, nothing else using the graphics card, one model loaded at a
time. The engine was b12078 installed by the app, then **updated by the app** to b12359 (`POST /api/updates/engine`),
so the answers below are from an engine reached the way an installed copy will reach it.

- **The `v1.0.0` release has no binaries.** It holds one file, `nightly-tag.txt`, which says `b12359`; the builds are
  in release `b12359`. Pinning `"tag": "v1.0.0"` fails with "No llama.cpp build for this computer", so the pin to
  propose is `b12359`. Its `--version` prints `1.0.0-dev (build 12359)`. All seven `llama_cpp.assets` patterns match
  exactly one file in b12359; the only renames are CUDA 13.4 to 13.5 (not used by Para). `--defrag-thold` is gone
  from llama.cpp; no model entry passes it.
- **Vulkan detection holds** (`Bundled._gpu`): b12078 has `libggml-vulkan.so`; the b12359 Linux Vulkan archive has
  `libggml-vulkan.so`, the Windows Vulkan zip `ggml-vulkan.dll`, and neither CPU archive has a file with "vulkan"
  in its name. `llama-server` is now a small launcher beside `libllama-server-impl.so` (`llama-server-impl.dll` on
  Windows); the app's file walk and `cwd` handling already cope.
- **The update works.** b12078 and b12359 side by side, `current.json` `previous` b12078, `proven` false; the first
  question was answered with a citation and then `proven` was true and b12078 was deleted. An update sent 6 s into a
  150 s answer let the answer finish; the switch came 1.6 s after it. `llama-server --version` exits 0 on the
  Linux Vulkan and CPU builds.

The 36 questions, built-in engine, b12359. The b12078 figures are the ranges from runs E and F:

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time | On b12078 |
|---|---|---|---|---|---|---|---|---|---|
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 35/36 | 35/36 | 31/36 | 31/36 | 1 | 5 | 12 | 25 s | 32 to 35, 21 to 23 s |
| Qwen3.5 35B-A3B | 33/36 | 36/36 | 35/36 | 28/36 | 1 | 5 | 40 | 13 s | 32 or 33, 13 to 18 s |
| IBM Granite 4.2 8B | 34/36 | 36/36 | 34/36 | 30/36 | 0 | 1 | 4 | 68 s | 33 to 35, 56 to 62 s |
| IBM Granite 4.2 3B | 31/36 | 36/36 | 35/36 | 28/36 | 0 | 0 | 10 | 22 s | 29 to 31, 21 to 23 s |
| Qwen3.5 35B-A3B, MTP build, run 1 | 33/36 | 36/36 | 35/36 | 29/36 | 0 | 3 | 62 | 11 s | |
| Qwen3.5 35B-A3B, MTP build, run 2 | 36/36 | 36/36 | 36/36 | 32/36 | 0 | 6 | 68 | 10 s | |
| Qwen3.5 35B-A3B, MTP build, on b12078 | 33/36 | 36/36 | 34/36 | 31/36 | 0 | 2 | 53 | 10 s | |

- **Nothing is worse on b12359 beyond run-to-run spread**, and no answer was lost to an engine error in 252 answers.
  The one thing to watch is Granite 4.2 8B's time, 68 s against 56 to 62 s; one run, not repeated.
- **What the answers show**: the misses are the usual ones (the NHBC question answered with ADA wall ties, Scotland
  answered with England's stair, the fire door checks, the cladding class). Granite 8B gave no citation for the HRB
  approval period (12 weeks, right) or the electrical work question. Nemotron gave right figures with no citation
  for guarding, the landing, the office travel distance and radon, and made up one id (`r3`, removed). Qwen3.5
  made up one id (`r5549`, removed), and said 45 days for the completion certificate. Granite 3B answered the
  Scotland question with England's 220 mm as if it were Scotland's.
- **The MTP build** (`unsloth/Qwen3.5-35B-A3B-MTP-GGUF`, `Qwen3.5-35B-A3B-UD-Q4_K_XL.gguf`, 22.85 GB, Apache 2.0)
  needs `--spec-type draft-mtp` in the entry's `args`; `engine.log` shows the draft context created and a draft
  acceptance of 50 to 95 %. It scores the same as the plain model (33, 36; 33 on b12078) and is about 20 % quicker
  (10 to 11 s against 13 s). **It runs on b12078 as well**, so it doesn't depend on the new engine. Its file has the
  same name as the plain model's, so a person can't have both in the models folder (`model_path` is the file name).
- **Muse Glimmer 30B** (`unsloth/Muse-Glimmer-30B-GGUF`, `Muse-Glimmer-30B-UD-Q4_K_XL.gguf`, 15.9 GB): the weights
  are Apache 2.0 (Meta Superintelligence Lab), with a separate usage policy in the repository. It is a dense 30B model
  and wrote about 13 tokens a second; the first question hadn't finished after five minutes and the run was stopped
  on purpose, so there is **no score**. Not listed.
- **Not tested**: the Windows and Mac builds (only their contents were read), the CPU build under the app, a fresh
  install of an app up to 0.2.3 on b12359, and `Check for updates` on (it overwrites a hand-written pin).

## Built-in engine

- `para/models.json`: every repo and file exists on Hugging Face with the listed size (checked with `HEAD` and
  `X-Linked-Size`), except gpt-oss, whose file is `gpt-oss-20b-MXFP4.gguf` (fixed).
- llama.cpp's "latest" release (v0.8.0) has no binaries; builds are published as pre-releases. The engine now
  takes the newest release with a binary for the platform (b12078 here).
- A real download and start with the smallest model worked: Qwen3-4B-Instruct-2507 Q4_K_M, 2,497,281,120 bytes,
  checksum verified, answered through the app with citations.
- A model load that timed out left the stuck server running, so every later question got "503 Loading model". It
  is stopped now, and the message says the computer is probably short of memory.
- gpt-oss-20b, Qwen3 8B and Qwen3 30B-A3B were each downloaded by the app and asked the 36 questions through the
  built-in engine (run D). All three answer with citations; Qwen3 8B was dropped from the list afterwards (see run D).
  The pin: `para/models.json` names llama.cpp build b13171 (since run I; b12611, b12359 and b12078 before it), and
  every platform file its patterns ask for is in that release. A copy of the app that already has a llama.cpp build
  keeps it until the person installs the update offered in Settings → Updates & about.

## Choosing defaults

For the built-in list, the candidates that did best and come from the models' own publishers:

What the built-in list is now, and why, is at the end of run E. The earlier notes, from the seven questions:

- **32 GB or more**: Nemotron 3.5 Lightning 30B-A3B or Qwen3.5-35B-A3B (both 7/7, about 30 s). Qwen3.6-35B-A3B is
  close (6/7 plain, 7/7 figures with MTP).
- **16 to 24 GB**: Gemma 4 12B was weaker than its size suggests here.
- **8 GB**: Qwen3 4B is fast but answers from memory sometimes; Gemma 4 E4B is better at searching but picked the
  wrong document for guarding.

The coding and community fine-tunes (Tiel-Coder, KAT-Coder, Muse-Glimmer, Dirk, HRX) scored well but are less
suited as defaults.

### Run H: llama.cpp b12611, and Inkling 2 Mini

Thinking Machines' Inkling 2 Mini (26B, 3.4B active, a looped mixture of experts; Apache 2.0) came out on 20 November.
Mainline llama.cpp read its files wrongly until PR 32704 was merged on 21 November (b12611 is the first release with it),
so it was run on the built-in engine on b12611, from the `Mainline_Support` file of `unsloth/Inkling-2-Mini-GGUF`
(UD-Q4_K_XL, 17.6 GB, saved under a `.gguf` name: `"remote"` in `models.json`). Granite 4.2 8B was run again on the
same build to check that moving the engine from b12359 changed nothing.

| Model | File | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| Inkling 2 Mini, run 1 | 17.6 GB | 36/36 | 36/36 | 36/36 | 32/36 | 0 | 5 | 30 of 172 | 80 s |
| Inkling 2 Mini, run 2 | 17.6 GB | 36/36 | 36/36 | 36/36 | 32/36 | 0 | 6 | 27 of 164 | 99 s |
| IBM Granite 4.2 8B | 5.3 GB | 33/36 | 36/36 | 35/36 | 30/36 | 0 | 4 | 4 | 66 s |

- **Inkling scored 36 of 36 twice** and cited the right passage 32 times both times. The four "wrong passage" cases are
  the same in both runs and are the checks, not the answers: gigabit (£2,000, cited ADR1 2.14 among others) and radon
  (200 Bq/m³, cited ADC 2.39) are right, and on Scotland and NHBC it said the library doesn't cover them, as it should,
  but still cited an England paragraph for contrast, where the test wants nothing cited. It cited from a search extract in
  about one citation in six (Nemotron one in seven, Qwen3.5 one in two).
- **It is slow**: 80 and 99 s at the median, up to 333 s, against 57 to 66 s for Granite. It is the slowest model listed.
- **Granite held on the new build**: 33 of 36 (it was 35 and 33 on b12078), its misses the front-door security question,
  the fire-door check interval and NHBC.
- The figure notes were not all read for this run: they were mostly figures the model worked out or added itself
  (660 mm as 2R+G for a stair, 125 mm for a hearth).
- Nemotron, Qwen3.5 and gpt-oss were not run again on b12611.
- **Memory**: loaded by the built-in engine at the app's 32K context (4 slots, Vulkan), Inkling took 22.4 GB (21.9 GiB) of
  graphics memory, about 1 GB more than the size-based guess. `"card_gb": 23` in `models.json`: it is suggested from a
  24 GB card, and a 20 GB card gets gpt-oss 20B.
- **The file listed is ggml-org's**, not Unsloth's: `ggml-org/Inkling-2-Mini-GGUF`, `Inkling-2-Mini-IQ4_NL.gguf` (17.6 GB,
  imatrix, 4-bit experts, Q8_0 elsewhere). It is a plain `.gguf` in the repo, so apps before 0.2.8 that take the engine
  update can download it too; Unsloth's needed `"remote"`, which they don't know, and that support was taken out
  again. Asked the 36 questions twice on b12611:

| Model | File | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time |
|---|---|---|---|---|---|---|---|---|---|
| Inkling 2 Mini IQ4_NL, run 1 | 17.6 GB | 34/36 | 36/36 | 36/36 | 32/36 | 0 | 6 | 32 of 171 | 72 s |
| Inkling 2 Mini IQ4_NL, run 2 | 17.6 GB | 35/36 | 36/36 | 36/36 | 32/36 | 2 | 6 | 39 of 186 | 81 s |

  The same four passage misses as Unsloth's file. The figure misses are the check's wording, not the answers: both
  runs said rightly that the NHBC Standards aren't in the library, in words the check doesn't match ("not in this
  library", "aren't actually in the library"), and run 1 gave the cladding class as "A2-s1, d0 or better" without
  naming A1. The two made-up ids (`r3788`, `r2`) were removed and both answers were right without them. One NHBC
  answer is counted as crediting the person's files: it offered to check the Standards "if you add it to your files".
  Slowest answers 285 and 348 s. Loaded, it took 22.7 GB of graphics memory (23,202 MiB above the idle 2,128), so
  `card_gb` 23 stands.

### Run I: llama.cpp b13171 (1.1.1), every listed model

Qwen4-35B-A3B needs llama.cpp b12969 or later (PR 33626), so the engine moves first (`docs/plans/qwen4-and-llama-cpp.md`).
14 to 17 December 2026, Strix Halo, library 2026.11.26 (the one runs H used, so only the engine differs), built-in
engine, Vulkan. The app installed b12611 in a throwaway folder and then **updated itself** to b13171
(`POST /api/updates/engine`).

- **Which build.** The newest, b13263 (14 December), has no Intel Mac file (`bin-macos-x64`), so `darwin-x86_64` would
  match nothing and an Intel Mac would be told there's no engine for it. b13171 (11 December) is the newest with a file
  for every pattern. Its `--version` prints `1.1.1-dev (build 13171)`; the `v1.1.1` release itself holds no builds.
- **The flags the app passes** (`-m`, `--host`, `--port`, `--jinja`, `-c`, `--alias`) all mean the same, and `--fit` is
  still on by default, so no `min_app`.
- **The update works.** b12611 and b13171 side by side, `previous` b12611, `proven` false; the first question was
  answered with a citation, then `proven` was true and b12611 deleted.
- **The layer count went quiet.** From b13171, "offloaded 41/41 layers to GPU" is logged only at verbosity 4, so
  `gpu_layers` was `None` and Settings lost "The model running now is all on the graphics card." The app now passes
  `-lv 4`: b12078 (the oldest build an app may hold) and b13171 both take it and log the count, and it adds about 3 KB of
  log an answer (the log is cut back at 5 MB). An older app given b13171 only loses that line, which it already
  allows for.
- **Reasoning is kept by default** ("chat template supports preserving reasoning" in the log). Para never sends
  reasoning back in its messages, so there is nothing for it to keep, and models see what they saw before.

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Credits their files wrongly | Figures flagged | Extract-only citations | Median time | Before |
|---|---|---|---|---|---|---|---|---|---|---|
| IBM Granite 4.2 3B | 29/36 | 36/36 | 34/36 | 26/36 | 0 | 0 | 1 | 10 | 21 s | 29 to 31, 21 to 23 s |
| IBM Granite 4.2 8B | 35/36 | 36/36 | 36/36 | 29/36 | 2 | 0 | 2 | 4 | 62 s | 33 to 35, 56 to 68 s |
| gpt-oss 20B, run 1 | 28/36 | 36/36 | 33/36 | 29/36 | 0 | 0 | 0 | 5 | 10 s | 32, 11 to 12 s |
| gpt-oss 20B, run 2 | 31/36 | 35/36 | 33/36 | 33/36 | 0 | 0 | 0 | 9 | 10 s | |
| Inkling 2 Mini | 36/36 | 36/36 | 36/36 | 32/36 | 0 | 2 | 14 | 26 | 49 s | 34 to 36, 72 to 99 s |
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 35/36 | 36/36 | 35/36 | 32/36 | 0 | 0 | 4 | 11 | 22 s | 32 to 35, 21 to 25 s |

- **Nothing is worse beyond run-to-run spread**, and no answer was lost to an engine error in 216.
- **gpt-oss's first run looks low, and isn't the engine.** Of its eight misses by the check, about half are right
  answers in words the check doesn't match (a bathroom in a flat: "No" from ADB1 2.11; the kitchen and bathroom extract
  rates; Scotland not covered). The rest are the usual misses: the fire door check interval, which electrical work is
  notifiable, the NHBC wall ties answered from ADA and ADE, and the cladding class from ADB Table 10.1 without reg 7.
  Run 2 scored 31 and cited the right passage 33 times, more than before (28 to 30).
- **gpt-oss is no longer suggested** (`"suggest": false`, after this run). Over runs D to I it got 28 to 32 right, and
  the smaller Granite 4.2 8B 33 to 35, so Granite is now the suggestion for 24 GB computers and 16 to 23 GB cards too.
  gpt-oss stays in the list for its speed: 10 s against 62 s.
- **Inkling is quicker on this build**: 49 s at the median against 72 to 99 s. Its 14 figure flags (5 or 6 before) are
  mostly the check's, not the answers': "8 week" beside HRB Procedures reg 5, which says "eight weeks" in words, 1100 mm
  beside ADB paragraphs cited with ADK, a U-value beside a citation of the regulation. Worth a look in
  `core.check_figures` on its own. Its two "credits their files" are an offer to read the NHBC Standards "if you have
  them in your files" and "check in your documents", as in run H.

### Run J: Qwen4 35B-A3B, Muse Glimmer 1.5 and Mistral 5 Nano

Night of 20 December 2026, Strix Halo, library 2026.11.26, 32K context, Vulkan. These models aren't in Para's list, so
each ran in its own `llama-server`, with a throwaway Para pointed at it as an external engine. llama.cpp b13171, except
Nano, which needs a later build (b13504). 252 questions, no errors. Graphics memory is what loading the model added, in
the units `card_gb` uses.

- **Qwen4**: `unsloth/Qwen4-35B-A3B-GGUF`, UD-Q4_K_XL, 36.2 GB in two parts. Run with its own template ("stock"), then
  with the one from `peculiar-ragdoll/Nail-Qwen4-35B-A3B-GGUF` on the same weights ("Nail").
- **Glimmer 1.5**: Meta's INT4-Q4_K, 15.7 GB, reasoning effort set to medium on the server (its default is xhigh), with
  and without Meta's draft model (dflash, 1.9 GB).
- **Nano**: `ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF`, MXFP4, 53.4 GB, with and without its MTP file (3.5 GB).

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Figures flagged | Extract-only citations | Median time | Slowest |
|---|---|---|---|---|---|---|---|---|---|
| Qwen4 stock, run 1 | 35/36 | 36/36 | 36/36 | 31/36 | 0 | 3 | 53 of 205 | 20 s | 48 s |
| Qwen4 stock, run 2 | 36/36 | 36/36 | 36/36 | 33/36 | 1 | 2 | 56 of 199 | 21 s | 39 s |
| Qwen4 Nail, run 1 | 36/36 | 36/36 | 36/36 | 31/36 | 0 | 3 | 38 of 163 | 22 s | 55 s |
| Qwen4 Nail, run 2 | 36/36 | 36/36 | 36/36 | 33/36 | 0 | 7 | 38 of 162 | 21 s | 54 s |
| Glimmer 1.5 with draft model | 34/36 | 36/36 | 36/36 | 33/36 | 0 | 1 | 6 of 110 | 39 s | 70 s |
| Mistral 5 Nano | 35/36 | 36/36 | 36/36 | 32/36 | 0 | 1 | 7 of 118 | 39 s | 361 s |

The shorter runs, six questions each:

| Model | Right figures | Cited | Right passage cited | Median time |
|---|---|---|---|---|
| Qwen4 stock, Reasoning Off | 4/6 | 5/6 | 4/6 | 20 s |
| Qwen4 Nail, Reasoning Off | 5/6 | 5/6 | 2/6 | 9 s |
| Glimmer 1.5 without draft model | 6/6 | 6/6 | 5/6 | 81 s |
| Glimmer 1.5 with draft model | 6/6 | 6/6 | 5/6 | 40 s |
| Nano, Reasoning Off (its low effort) | 5/6 | 6/6 | 4/6 | 86 s |
| Nano with MTP | 6/6 | 6/6 | 5/6 | 48 s |

| Model | Graphics memory | Reading | Writing |
|---|---|---|---|
| Qwen4, either template | 23.8 GB | 1,080 tokens/s | 48 tokens/s |
| Glimmer 1.5 / with draft model | 15.6 / 18.3 GB | 365 tokens/s | 14 / 32 tokens/s |
| Nano / with MTP | 50.5 / 53.8 GB | 480 tokens/s | 32 / 34 tokens/s |

- **The 36 don't separate these models.** Every headline figure in the 36-question runs was right. The misses on figures
  are Scotland and NHBC: three are right answers in words the check doesn't match, and Nano's gave a Scottish figure
  from memory, labelled "Not from the library". Most "wrong passage" cases are the usual ones (radon, gigabit, and an
  England paragraph cited for contrast on Scotland and NHBC). What differs is speed, memory and what the models add
  around the answer.
- **Qwen4 is as accurate as Inkling 2 Mini and over twice as quick** (20 to 22 s against 49 s in run I), and level with
  Nemotron for speed (22 s, 35 of 36). Against it: about one citation in four rests on a search extract (Nemotron about
  one in seven), and its answers are long, with extra claims that are sometimes wrong and carry no citation.
- **Nail's template scores the same as the stock one.** Its answers are a fifth to a quarter shorter, no quicker, with
  the same share of extract-only citations. Both add mistakes. Stock: put Part L's requirement at "Schedule 1
  H(1)–H(6)"; gave 2.5 ties/m² as 900 mm centres each way; said a 200 mm rise was fine without saying a 220 mm going
  then breaks the 42° pitch. Nail: gave regs 37A and 37B, which are Welsh, as a duty to fit sprinklers in England, with
  citations; said blocks over 30 m are higher-risk buildings (it is 18 m or 7 storeys); misread ADB2 2.7 on dead ends;
  also put Part L at "H(1)". Two runs each are too few to call one safer. There's no gain here that justifies listing a
  file from a smaller publisher.
- **Reasoning Off isn't for Qwen4.** Stock never found the 12 weeks for gateway 2; Nail answered the stair question with
  no citation and gave 300 mm as the general vertical tie spacing. Off also used to fail outright on the stock template:
  llama.cpp answers 500 to `enable_thinking: false` sent with `reasoning_effort`. `para/llm.py` now drops the effort and
  asks again; these runs used a launcher that had the same effect.
- **Glimmer 1.5 gives the cleanest answers here**: short, 6 extract-only citations in 110, one figure flagged (650 mm,
  its own sum), and no wrong building-regulations figure found on reading. The draft model more than doubles its writing
  speed (66 % of drafted tokens kept) and halves the time, for 2.7 GB more memory. Only one full run. Para would need
  two things it can't do yet: download a second file for a model, and start the engine with a reasoning effort.
- **Nano works but doesn't earn its size.** Accurate and carefully cited, but twice Qwen4's memory, slower, and prone to
  searching on and on: headroom took 11 searches and 361 s, electrics 165 s, NHBC 129 s. MTP made no useful difference
  (writing 5 % faster; four of the six questions took longer), and Off saved nothing, since low is the least it does.
- **Memory**: Qwen4's 36.2 GB file puts 23.8 GB on the card; 11 GB stays in system memory (an embedding table). That
  just misses a 24 GB card, once the app's 0.5 GB reserve is taken off, so UD-Q4_K_M (1 GB smaller) is the one to
  measure. Glimmer with its draft model fits a 24 GB card.
- **The library doesn't say regs 37A and 37B are Welsh.** Their heading is only "PART 7A Automatic fire suppression
  systems", where reg 11X's says "WALES", so any model could make Nail's mistake. Worth fixing in
  `library/legislation.py`.

### Run K: llama.cpp b13743, with Qwen4 and Muse Glimmer 1.5 through the built-in engine

Night of 29 December 2026, Strix Halo, library 2026.11.26, 32K context, Vulkan. Everything went through Para's built-in
engine in a throwaway folder: the app installed b13743 itself and downloaded Qwen4's two parts and Glimmer's draft model
(Glimmer's main file was already there). 336 questions, no engine errors.

- **Qwen4** is now Unsloth's UD-Q4_K_M (35.2 GB; run J used UD-Q4_K_XL), with its own template.
- **Glimmer 1.5** is Meta's INT4-Q4_K with its draft model, at medium reasoning effort, as in run J.

| Model | Right figures | Searched | Cited | Right passage cited | Made-up ids removed | Credits their files wrongly | Figures flagged | Extract-only citations | Median time | Slowest | Before |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B, run 1 | 34/36 | 36/36 | 36/36 | 32/36 | 0 | 0 | 3 | 58 of 196 | 18 s | 68 s | 35 and 36, 20 and 21 s |
| Qwen4 35B-A3B, run 2 | 36/36 | 36/36 | 36/36 | 33/36 | 0 | 0 | 8 | 49 of 199 | 20 s | 46 s | |
| Muse Glimmer 1.5 30B, run 1 | 35/36 | 36/36 | 36/36 | 32/36 | 0 | 0 | 3 | 5 of 107 | 39 s | 66 s | 34, 39 s |
| Muse Glimmer 1.5 30B, run 2 | 36/36 | 36/36 | 36/36 | 33/36 | 0 | 0 | 0 | 2 of 103 | 38 s | 65 s | |
| Inkling 2 Mini | 36/36 | 36/36 | 36/36 | 33/36 | 0 | 1 | 9 | 32 of 166 | 43 s | 152 s | 36, 49 s |
| IBM Granite 4.2 8B | 34/36 | 36/36 | 34/36 | 29/36 | 0 | 0 | 4 | 2 of 61 | 54 s | 233 s | 35, 62 s |
| NVIDIA Nemotron 3.5 Lightning 30B-A3B | 33/36 | 36/36 | 36/36 | 31/36 | 0 | 0 | 7 | 8 of 69 | 22 s | 51 s | 35, 22 s |
| gpt-oss 20B | 31/36 | 36/36 | 31/36 | 28/36 | 0 | 0 | 1 | 4 of 44 | 10 s | 26 s | 28 and 31, 10 s |
| IBM Granite 4.2 3B | 29/36 | 36/36 | 34/36 | 25/36 | 0 | 0 | 0 | 12 of 42 | 23 s | 81 s | 29, 21 s |
| Qwen4, Reasoning Off (six questions) | 4/6 | 5/6 | 4/6 | 3/6 | 1 | 0 | 0 | 0 of 6 | 11 s | 21 s | 4/6, 20 s |
| Glimmer, Reasoning Off (six questions) | 6/6 | 6/6 | 6/6 | 4/6 | 0 | 0 | 0 | 3 of 10 | 32 s | 43 s | |

"Before" is b13171, from runs I and J. Read by hand this time: every miss, every Reasoning Off answer, and the figures
flagged for Qwen4 and Glimmer; not every answer.

- **b13743 is safe to pin.** Nothing is worse beyond run-to-run spread, on one run each for the five other models. An
  update from an older build wasn't repeated here (run I tested one; `tests/test_app.py` covers the steps).
- **Qwen4 made one real mistake in 72 answers**: a bathroom in a flat needs no fire door, without the condition that
  fire-resisting construction separates it from the adjacent rooms (ADB1 Diagram 3.2). Its other miss, and Glimmer's
  only one, are NHBC answers that rightly say the Standards aren't in the library, in words the check doesn't match.
- **The figures flagged for Qwen4 and Glimmer** are right figures beside a second citation that doesn't hold them, or
  the model's own example (a window 900 by 367 mm). None was a wrong figure.
- **Glimmer is the more careful, Qwen4 the quicker**: 7 of Glimmer's 210 citations rest on an extract, against 107 of
  Qwen4's 395.
- **Reasoning Off**: Qwen4's stair answer gave no figures at all, only that the table was open. Glimmer's answers
  held up, but Off saves it little time.
- **Graphics memory** (the most in use over the run, less what was in use before): Qwen4 23.3 GB, with 11 GB of
  embeddings in system memory; Glimmer with its draft model 18.5 GB. So `card_gb` is 23.3 and 19. Qwen4 only just fits a
  24 GB card after the 0.5 GB reserve: where the desktop uses more, llama.cpp moves some of it to the processor. Not
  tried on a real 24 GB card.
- **A fault it showed**: with a draft model, llama.cpp logs two layer counts, and the app read the draft's (6 of 6) for
  the model's (53 of 53), so Settings could have said a split model was all on the card. `engine._offloaded` now takes
  the model's.

## Repeating the tests

```bash
PARA_APP_DIR=/tmp/para-test HOME=/tmp/para-test python3 -m para --browser --port 8765
python3 tests/ask_models.py ask http://127.0.0.1:8765 out.jsonl Qwen3.5-35B-A3B-GGUF bundled:qwen3-4b-2507
python3 tests/ask_models.py score out.jsonl --answers
```

Read the answers, not only the scores: a right figure from the wrong document, or a right answer the check misses,
only shows there.

## Describing drawings

`library/describe.py` has a vision model describe each diagram, and a second reading check each draft against its
image for the person who reviews it. Tested on 2026-11-04 on Lemonade (Strix Halo), with nine drawings whose content
had been checked by hand: ADB Vol 1 Diagrams 2.2, 2.4 and 2.6, ADK 1.3 and 1.9, ADM Vol 1 1.2 and 1.5, ADM Vol 2 11
and 19.

| Model | Thinking | Time a drawing | Descriptions | Checking a faulty description |
|---|---|---|---|---|
| Gemma 4 26B-A4B | off | ~5 s | Fluent but wrong on most: dimensions read as the wrong thing, items miscounted | About half the real errors found, plus wrong claims of its own |
| Qwen3.8 27B | off | ~15–35 s | As wrong as Gemma; invented details (a "basement") | Mostly wrong claims; missed two misread dimensions |
| Qwen3.6 27B | off | ~20–30 s | As wrong; "green dots", a seat height read as a width | Some real errors, some wrong; once wandered ("wait, looking closer…") |
| Qwen3.6 27B | on | ~4–6 min | not tried | ADK 1.3 and ADM 1.5: every error found, nothing invented |
| Qwen3.8 27B | on | ~1–3 min | ADK 1.3 right throughout; ADM 1.5 right but one dimension's start; ADM 11 cautious, one slip | Same as Qwen3.6, in half the time |

What a dimension line measures is the hard part, and only thinking gets it right. Both models ran out of room on the
lift diagram (ADM Vol 2 Diagram 11) with a 12,000-token limit; the limit is now 32,000. The default is Qwen3.8 27B
with thinking on: about 40 drawings drafted and checked a night. Even so, every description is checked by a person:
the model's check is where to look first, not a verdict.
