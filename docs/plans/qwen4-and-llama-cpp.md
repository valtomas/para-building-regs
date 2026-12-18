# Plan: Qwen4 35B-A3B, and llama.cpp from b12611 to b13171

Status: step 1 done (Run I in `docs/model-tests.md`; pin b13171, and the app passes `-lv 4`). Steps 2 and 3 not started. Written for an agent to carry out. Read `AGENTS.md` and `DESIGN.md` first.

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

**Decision point:** list it only if it is at least as good as Nemotron on the 36 questions, or as good as Inkling and
clearly quicker. If not, record the run in `docs/model-tests.md` and stop here.

## Step 3 (only if it earns a place): split model files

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

## Later

- If llama.cpp keeps dropping the Intel Mac build, the next pin after b13171 will need either a per-platform pin (Intel
  Macs stay on b13171) or Intel Macs moved to an external engine only. Decide before the next engine update.
- The CUDA builds still haven't been run on an NVIDIA card.
