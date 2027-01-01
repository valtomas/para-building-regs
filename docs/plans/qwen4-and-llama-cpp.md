# Plan: Qwen4 35B-A3B, Mistral 5 Nano, Muse Glimmer 1.5, and llama.cpp from b12611

Status (31 December 2026): all steps are done (runs I, J and K in `docs/model-tests.md`). b13743 is pinned, and the app
passes `-lv 4`. Mistral 5 Nano doesn't earn a place. Qwen4 and Muse Glimmer 1.5 are in `models.json` for apps from
0.2.14 (parts, a draft model, start options, `min_app`), measured and tested through the built-in engine. Left: the
version bump to 0.2.14, without which no app offers them, and the release. Written for an agent to carry out. Read
`AGENTS.md` and `DESIGN.md` first.

## What we know (14 December 2026)

- **Qwen4-35B-A3B** (Apache 2.0) is out. Mainline llama.cpp reads it from **b12969** (PR 33626, 3 December). The app
  pins **b12611**, so it can't load it: the engine has to move first.
- **Which llama.cpp build.** The newest, b13263 (today), has **no Intel Mac build** (`bin-macos-x64`), so
  `llama_cpp.assets["darwin-x86_64"]` matches nothing and an Intel Mac would get "No llama.cpp build for this
  computer". **b13171** (11 December) is the newest with every pattern matching (checked b12969 and b13171). Pin
  b13171 unless an earlier build is needed for another reason. Whether llama.cpp has dropped Intel Macs for good is a
  separate question (see "Later").
- **Every Qwen4 GGUF is split into parts.** Unsloth: two parts per quant (UD-IQ4_NL 33.1 GB, UD-Q4_K_M 35.2 GB,
  UD-Q4_K_XL 36.2 GB). ggml-org: three parts (Q4_K_M 32.9 GB), plus `mmproj-*` (vision) and `mtp-*` (the
  multi-token-prediction head) as separate files. Para downloads one `file` per model (`Bundled.install`,
  `model_path`), so it can't install any of these as they stand.
- **It's big.** About 33 to 36 GB at 4 bits against 22 GB for Qwen3.5 35B-A3B, so it is a 48 GB-and-up model, beside
  Nemotron 3.5 Lightning, not a 32 GB one.

## Step 1: the engine, b12611 → b13171

1. Check `Bundled.start`'s flags against `llama-server --help` from b13171 (a flag removed between b12359 and now would
   make older apps fail; if any is, set `llama_cpp.min_app`).
2. In a throwaway app folder (`PARA_APP_DIR`, `HOME`), install b12611 the normal way, then point the catalogue at
   b13171 and update through the app (`POST /api/updates/engine`), as run H did: check `current.json` (`previous`,
   `proven`), the Vulkan check in `Bundled._gpu`, and that b12611's folder goes after the first answer.
3. Ask the 36 questions (`tests/ask_models.py`) on b13171 through the built-in engine for the models listed and
   suggested: Granite 4.2 3B, Granite 4.2 8B, gpt-oss 20B, Inkling 2 Mini, Nemotron 3.5 Lightning. Compare with the
   b12611 / b12359 figures in `docs/model-tests.md`. Nothing should be worse beyond run-to-run spread.
4. Only then move `llama_cpp.tag` to b13171 (its own commit, results in `docs/model-tests.md` as Run I).

Unload Lemonade's models first (`lemonade unload`) and stop the app normally between runs: two engines holding 30 GB
models on the Strix Halo is how the machine has crashed before.

## Step 2: try Qwen4 before writing any code for it

Find out whether it is worth listing before teaching the app to download split files.

1. Load it in Lemonade if Lemonade's llama.cpp is new enough, or else run b13171's `llama-server` on the Unsloth
   UD-Q4_K_XL (llama.cpp loads the remaining parts when given the first), and point a throwaway Para at it as an
   external engine.
2. Ask the 36 questions twice, with thinking on as the app sends it. Read every answer, not only the scores. Watch
   for: tool calls parsed correctly by the new chat template, `<think>` / `reasoning_content` split cleanly by
   `para/llm.py`, citations from extracts only (Qwen3.5 did this in about one citation in two), and figure flags.
3. Compare with Nemotron 3.5 Lightning (32 to 35, careful) and Inkling 2 Mini (34 to 36, slow). Note the median time.
4. Optionally, the MTP head (`mtp-Qwen4-35B-A3B-Q4_0.gguf`, `--spec-type draft-mtp`): Qwen3.5's MTP build was about
   20 % quicker for the same score. Only worth it if the flag is stable and adding it to `Bundled.start` is engine
   neutral (a flag the server may ignore is fine; a second file to download is a cost).

5. **Nail-Qwen4** (`peculiar-ragdoll/Nail-Qwen4-35B-A3B-GGUF`, Apache 2.0; the author of Tiel-Coder and Dirk-Qwen3.8 in
   run A) is Unsloth's same UD quants with the "Sharp" Qwen4 chat template built in. Only the template differs, so test
   it on the same weights with `--chat-template-file` (`Qwen-Sharp-Chat-Templates/qwen4/chat_template.jinja`), two runs
   beside the stock template's two. What it changes for Para: (a) it adds a short "answer directly, keep caveats and
   uncertainty" block after Para's instructions (off with `chat_template_kwargs: {"terse": false}`); its card says
   that cost Qwen4 some MMLU-Pro accuracy (81.7 against 86.3 %), so watch the figures; (b) Para's Reasoning **Off**
   sends `enable_thinking: false` with `reasoning_effort: "low"`, which the card says makes the stock template raise
   an error, and the Sharp one not. Ask a few questions with Reasoning Off on both. Its card also says the second
   shard (11.5 GB, an n-gram embedding table) is memory-mapped and never goes on the card, so graphics memory is well
   under the download size: measure it, since `engine.memory_needed_gb` guesses from the size. If Nail is as good or
   better, list its UD-Q4_K_M (35.2 GB, the one it was benchmarked on).

**Decision point:** list it only if it is at least as good as Nemotron on the 36 questions, or as good as Inkling and
clearly quicker. If not, record the run in `docs/model-tests.md` and stop here.

**Result (run J, 20 December):** it passes. 35 and 36 of 36 with its own template, 36 and 36 with Nail's, 20 to 22 s at the
median: as accurate as Inkling and over twice as quick, level with Nemotron for speed. About one citation in four is
from an extract, and it adds uncited claims that are sometimes wrong. Nail's template scored no better and made mistakes of
its own, so list a build with the stock template. The 500 with Reasoning Off is fixed in `para/llm.py`
(it drops `reasoning_effort` and asks again), but Off answers were weak on both. UD-Q4_K_XL takes 23.8 GB of graphics
memory, just over what a 24 GB card has after the reserve: measure UD-Q4_K_M before setting `card_gb`.

## Step 3 (only if Qwen4 or Nano earns a place): split model files

1. **Catalogue.** Keep `file` as the name the model is saved under, and add `"parts": [...]` (the repo paths, in
   order). Download each part with its checksum (`_hf_file_info`, `_download`), then either keep them side by side and
   start llama-server on the first, or merge them with `llama-gguf-split --merge` (shipped in the engine archive) into
   `file` and delete the parts. Merging keeps `model_path`, `installed_models`, Delete and the "Downloaded to this
   computer" list unchanged, and is the simpler change; it needs twice the disk space for a while, so check free space
   first and say so in the error. A `.part` left by a stopped download must still show as unfinished.
2. **Older apps.** Every installed app fetches `models.json`. An app before this change would download the first part
   alone and fail to start it. Mark the entry `"retired": true, "suggest": false` (older apps then hide it, as they
   already do) and add `"min_app": "<this version>"`: newer apps treat a model with `min_app` they meet as not
   retired. Add a check in `tests/test_app.py`.
3. **Memory.** Measure graphics memory at the app's 32K context and set `card_gb`, and `min_ram_gb` (likely 48).
   Check `engine.recommend` then suggests it where it should and nowhere smaller.
4. Through the built-in engine, run the 36 questions once more from the app's own download, and write the `about` and
   `tested` lines in the house style. If it replaces Qwen3.5 35B-A3B, retire that one (never delete it).
5. Version bump and release notes, as usual.

Done on 28 December (1 and 2): the parts are kept side by side, not merged, since llama.cpp loads the rest from beside the
first part: no doubled disk space, and nothing to run after the download. `engine.model_files` lists a model's files
(`folder`, `file`, `parts`, `draft`); `has_model`, Delete and "Downloaded to this computer" treat them as one model, and
the download is one progress bar that counts the files already here. Older apps see the entry as retired; from
`min_app` an app takes `when_supported` in its place (`engine.for_platform`). The entry uses Unsloth's UD-Q4_K_M (35.2
GB, the second part being the same 11.5 GB in every quant); `card_gb` 23.3 is what run K measured. Qwen3.5 35B-A3B is left as it is (not suggested), so apps before 0.2.14 keep it.

## Step 4: Mistral 5 Nano (added 18 December 2026)

Mistral 5 came out on 17 December as a preview: **Nano**, 95B with about 7B active (mixture of experts, 1M context,
reasoning effort low / high / max), and **Flash**, 422B with 24B active. Flash is about 240 GB at 4 bits and can't
run on anything Para is for, so only Nano is tried. Weights: `mistralai/NemoChonk-Nano-95B-A7B-Preview` (63 GB of
safetensors, no GGUF from Mistral).

- **Licence**: the Mistral 5 Ecosystem Open-Weight License, MIT with one condition: a company with more than
  $1 billion revenue in 12 months, or one running the model as a service for others, needs a commercial licence from
  Mistral. Para's own use (people running it on their computer) is fine, but someone at a large firm could be bound by
  it, so its `about` line must say so if it is listed.
- **llama.cpp**: support (PR 35028, with PR 35052) is in releases from b13502; tested on b13504. Neither has an Intel Mac
  file (`bin-macos-x64`), so the Intel Mac question below has to be settled before pinning one.
- **GGUF**: `ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF` has a single-file MXFP4 (53.4 GB) and an MTP file (3.5 GB);
  Unsloth has published some too. No need to convert Mistral's weights.
- **Memory**: about 55 GB at 4 bits, so a 64 GB-and-up model (Strix Halo, a 64 GB or larger Mac). Only 7B active, so
  it may be quicker than its size suggests.
- **Result (run J): not worth listing.** 35 of 36 and well cited, but 50.5 GB of graphics memory against Qwen4's 23.8, 39 s
  at the median against 20 to 22, and up to 361 s when it keeps searching. MTP and low effort didn't help. Nothing else
  needed a build after b13171 at the time; b13743 was pinned after run K for its Glimmer, draft model and Vulkan fixes.

## Step 5: Muse Glimmer 1.5 30B (added 19 December 2026)

Apache 2.0, dense, loads on b13171 (only its image and video side needs a later build). Meta's INT4-Q4_K is one 15.7 GB
file, with a 1.9 GB draft model. In run J, at medium effort: 34 of 36 by the check, all 36 on reading, the fewest
extract-only citations of the night, 39 s with the draft model and 81 s without (six questions), 18.3 GB of graphics memory
with it. It would suit a 24 GB card beside Inkling (49 s). Before listing it:

1. Run the 36 questions a second time; there is only one full run.
2. Let a catalogue entry name a second file (the draft model), downloaded, counted and deleted with the first.
3. Let it carry extra start options (`-md`, `--spec-type draft-dflash2`, the reasoning effort): its default, xhigh, wasn't
   tested here. Check Reasoning Off too (llama.cpp PR 35191 was still open on 19 December).

Done on 28 December (2 and 3): `"draft"` names the draft model, downloaded and deleted with the model and passed as
`-md`; `"args"` carries `--spec-type draft-dflash2` and `--chat-template-kwargs {"reasoning_effort":"medium"}` (a
default that a request's own `chat_template_kwargs` adds to, as Reasoning on and off do). `card_gb` 19 covers the
18.5 GB run K measured. Suggested from 32 GB of memory or a 20 GB card, ahead of Inkling (listed first, so a tie goes to Glimmer).

## Later

- **Intel Macs** (decided 28 December): b13171 is the last llama.cpp build with an Intel Mac file (checked up to b13743;
  every other kind Para uses is still published). The app is only built for Apple silicon, so Intel Macs (run from
  source) move to an engine they install themselves: `darwin-x86_64` is gone from `llama_cpp.assets`, a first install
  there says so, and one already on b13171 keeps it and is offered no update.
- The CUDA builds still haven't been run on an NVIDIA card.
- **Regs 37A and 37B** of the Building Regulations 2010 apply in Wales, and the library doesn't say so; a model cited them as
  a duty in England (run J). Label them in `library/legislation.py`, and look for other Wales-only provisions.
