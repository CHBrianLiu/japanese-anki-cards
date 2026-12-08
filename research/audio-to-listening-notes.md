# Audio-to-Listening Note Pipeline Feasibility

- **Investigation date:** 2026-12-07
- **Status:** Research and proposed architecture only. No pipeline implemented, local ASR packages installed, or `Japanese_Listening` Note Type / Card Type changes made.
- **Evidence:** Context7 was consulted first for Azure AI Speech, Azure OpenAI, and `stable-ts` documentation; additional claims were checked against primary official documentation and an empirical Japanese podcast benchmark run against Azure AI Speech Fast Transcription (`api-version=2024-11-15`).

## 1. Outcome and scope

**Recommended approach: a two-step, backend-agnostic pipeline starting with Azure AI Speech Fast Transcription for Step 1 (transcription + candidate manifest generation) and `ffmpeg` + existing repository tooling for Step 2 (audio slicing, loudness normalization, YAML Note emission, CSV regeneration, and media staging), while keeping local `stable-ts[mlx]` + `kotoba-whisper` as a drop-in offline Step 1 backend.**

Azure AI Speech Fast Transcription accepts direct local uploads up to 300 MB and 2 hours without Azure Blob Storage and returns word-level timestamps by default (`phrases[].words[]`) fast enough for iterative podcast mining (~40 s for an 837 s Japanese recording). However, its top-level `phrases[]` are acoustically segmented (~15–19 s caps in continuous speech) and can insert synthetic periods mid-sentence, and automatic Japanese transcription still produces occasional homophone errors and short filler utterances (`はい。`). Separating transcription/regrouping from slicing/Note emission via an editable candidate manifest solves these accuracy issues cleanly without re-running ASR or editing generated CSV artifacts.

### User decisions

- Use a **two-step workflow** with an explicit human/agent review checkpoint between transcription and Note generation:
  - **Step 1:** Transcribe source audio and regroup word-level tokens into an editable candidate manifest so a human or agent can merge synthetic phrase-boundary splits, fix homophones, drop fillers, and select target sentences.
  - **Step 2:** Slice approved segments with `ffmpeg` (clamped padding + loudness normalization) into project-root `media/`, emit `Japanese_Listening` entry YAML Notes, regenerate the corresponding CSV with `yaml_to_csv.py`, and copy media into Anki's `collection.media` directory.
- Keep the Step 1 → Step 2 **candidate manifest backend-agnostic** so Azure AI Speech Fast Transcription can be adopted first while preserving a clean drop-in path for offline Apple Silicon ASR (`stable-ts[mlx]` + `kotoba-whisper`).
- Do **not** redesign the `Japanese_Listening` Note Type or `ListeningComprehension` Card Type as part of this investigation.

## 2. ASR backend comparison

| Backend | Hosting & Limits | Japanese Word Timestamps | Sentence Boundary Behavior | Fit for `Japanese_Listening` |
| --- | --- | --- | --- | --- |
| **Azure AI Speech Fast Transcription** (`POST /speechtotext/transcriptions:transcribe`) | Cloud REST, direct multipart upload; < 300 MB and < 2 hours; no Blob Storage required | Returned by default in `phrases[].words[]` (`offsetMilliseconds`, `durationMilliseconds`), including timestamped Japanese punctuation tokens | Top-level `phrases[]` are silence/acoustic-segmented (~15–19 s windows); requires word-level sentence regrouping and review | **Recommended primary backend:** verified on Japanese podcast audio (~21× real-time), zero local ML setup, accurate word boundaries |
| **Azure AI Speech Batch Transcription** (`POST /speechtotext/transcriptions:submit`) | Cloud async REST; requires Azure Blob Storage (`contentUrls` / `contentContainerUrl`) | `wordLevelTimestampsEnabled` (lexical `words`) or `displayFormWordLevelTimestampsEnabled` (`displayWords`, REST API 3.1+, required for Whisper models) | Async job latency (minutes to hours); acoustic phrase grouping | Unnecessary operational overhead (Blob Storage + polling) for single files under 2 hours / 300 MB |
| **Azure AI Speech SDK (`Speech_SegmentationStrategy = "Semantic"`)** | Cloud streaming via Speech SDK 1.41+ (real-time continuous recognition only) | Streaming recognition results; no confidence scores or NBest lists when enabled | Integrates decoder punctuation for semantic segmentation (`ja-JP` supported since Jan 2025) | Poor fit for offline file-batching: continuous real-time SDK path rather than faster-than-real-time Fast Transcription REST |
| **Azure OpenAI Audio Transcriptions (`whisper-1` vs `gpt-4o-transcribe`)** | Cloud REST (`POST /audio/transcriptions`); 25 MB max per request | `whisper-1` supports `response_format="verbose_json"` + `timestamp_granularities=["word", "segment"]`; `gpt-4o-transcribe` does **not** support `verbose_json` or word timestamps | Requires client-side chunking for recordings > 25 MB; `gpt-4o-transcribe` lacks timestamp parity | Inferior to Azure Fast Transcription for long podcasts (25 MB cap + timestamp incompatibility on `gpt-4o-transcribe`) |
| **Local Apple Silicon (`stable-ts[mlx]` + `kotoba-whisper`)** | Fully offline on M1 Pro (16 GB RAM) via Apple MLX; no upload limits or API cost | Cross-attention + DTW word-level alignment with silence suppression (`suppress_silence=True`) | Built-in `.split_by_punctuation(['。', '？', '！'])`, `.regroup()`, and clamped start/end padding | **Recommended offline fallback:** strong Japanese accuracy (`kotoba-whisper` distilled from `whisper-large-v3`), drop-in Step 1 backend |

Sources: [Azure Fast Transcription](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/fast-transcription-create), [Azure Fast Transcription container & limits](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-container-ft), [Azure Batch Transcription](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/batch-transcription-create), [Azure Speech recognition & semantic segmentation](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech), [Azure Speech release notes](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/releasenotes), [Azure OpenAI Audio API](https://github.com/microsoftdocs/azure-ai-docs/blob/main/articles/foundry/openai/includes/models-azure-direct-openai.md), [Azure OpenAI Whisper quickstart](https://github.com/microsoftdocs/azure-ai-docs/blob/main/articles/foundry/openai/includes/whisper-quickstart-content.md), [stable-ts](https://github.com/jianfch/stable-ts), [mlx-examples Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper), [kotoba-whisper-v2.0](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0), [kotoba-whisper-v2.2](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.2).

## 3. Primary-source backend findings

### 3.1 Azure AI Speech Fast Transcription vs. Batch and SDK

- **Direct upload & limits:** `POST /speechtotext/transcriptions:transcribe` accepts a `multipart/form-data` request containing the local `audio` file and a JSON `definition`, returning synchronous faster-than-real-time results without Azure Blob Storage. Official documentation recommends Fast Transcription for audio under **2 hours** and **300 MB**, with mono 16-bit PCM WAV recommended and MP3, OPUS/OGG, FLAC, WMA, AAC, ALAW/MULAW (in WAV), AMR, WebM, and SPEEX also supported. [Fast Transcription](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/fast-transcription-create), [Fast Transcription limits](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-container-ft), [Batch audio formats](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/batch-transcription-audio-data)
- **Configuration options:** Request `definition` supports `locales` (e.g., `["ja-JP"]`), `profanityFilterMode` (`None`, `Masked` default, `Removed`, `Tags`), `diarization` (`enabled`, `maxSpeakers`), and in `api-version=2025-10-15`, `phraseList` biasing and `enhancedMode` (LLM Speech / `MAI-Transcribe-2`, where `enhancedMode.modelOptions.timestamps` selects `"word"`, `"segment"`, or `"none"`). [LLM Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/llm-speech), [Language ID & diarization](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/configure-language-identification-diarization), [MAI-Transcribe](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/mai-transcribe), [Fast Transcription options](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/fast-transcription-create)
- **Response schema:** Fast Transcription returns `durationMilliseconds`, `combinedPhrases[].text`, and `phrases[]`. Each phrase contains `offsetMilliseconds`, `durationMilliseconds`, `text`, `locale`, `confidence`, optional `speaker` (when diarized), and `words[]` (returned by default, with per-word `text`, `offsetMilliseconds`, and `durationMilliseconds`). [Fast Transcription response fields](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-container-ft), [Fast Transcription JSON example](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/fast-transcription-create)
- **Why top-level `phrases[]` are not grammatical sentences:** Standard speech-to-text segmentation breaks audio on silence timeouts and maximum phrase windows rather than full grammatical sentences, producing multi-sentence ~15–19 s blocks or mid-sentence cuts when a speaker talks continuously without long pauses. Microsoft's semantic segmentation documentation explicitly describes this silence-based under-segmentation and over-segmentation problem. [How to recognize speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech)
- **Comparison with Batch Transcription:** Batch (`POST /speechtotext/transcriptions:submit`) requires audio to live in Azure Blob Storage (`contentUrls` or `contentContainerUrl`), runs asynchronously (minutes to hours), and splits word timestamps across `wordLevelTimestampsEnabled` (lexical form, unsupported on Whisper display-only models) and `displayFormWordLevelTimestampsEnabled` (`displayWords`, REST API 3.1+). Because Fast Transcription already returns display-form `words[]` synchronously from local files up to 2 hours / 300 MB, Batch is unnecessary for podcast-length single episodes. [Batch Transcription](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/batch-transcription-create)
- **Comparison with Speech SDK Semantic Segmentation:** Setting `PropertyId.Speech_SegmentationStrategy` to `"Semantic"` integrates a decoder punctuation module to segment on sentence boundaries (and supports `ja-JP` as of the January 2025 release), but requires Speech SDK 1.41+, is restricted to continuous real-time recognition (dictation/captioning) rather than Fast Transcription REST, and disables confidence scores and NBest lists. [Semantic segmentation](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech), [January 2025 release notes](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/releasenotes)

### 3.2 Azure OpenAI Audio Transcriptions (`whisper-1` vs. `gpt-4o-transcribe`)

- **25 MB request limit:** Azure OpenAI / Foundry speech-to-text models (`whisper-1` and `gpt-4o` transcription variants) enforce a **25 MB maximum audio file size per request** (supporting mp3, mp4, mpeg, mpga, m4a, wav, webm). Microsoft's own Whisper troubleshooting documentation directs larger files to the Azure Speech Batch Transcription API. An uncompressed 16 kHz mono 16-bit WAV exceeds 25 MB at ~13 minutes (the 837 s benchmark WAV was 26.8 MB), requiring re-encoding or client-side chunking with timestamp offset stitching. [Audio API](https://github.com/microsoftdocs/azure-ai-docs/blob/main/articles/foundry/openai/includes/models-azure-direct-openai.md), [Whisper file requirements](https://github.com/microsoftdocs/azure-ai-docs/blob/main/articles/foundry/openai/includes/whisper-quickstart-content.md)
- **Timestamp parity gap:** `whisper-1` supports `response_format="verbose_json"` together with `timestamp_granularities=["word", "segment"]` (with word-level timestamps adding extra latency). By contrast, `gpt-4o-transcribe` and `gpt-4o-mini-transcribe` do **not** support `verbose_json`, `srt`, `vtt`, or `timestamp_granularities`—only `json` (and `text`), returning a `400` compatibility error if `verbose_json` is requested (while `gpt-4o-transcribe-diarize` uses `diarized_json`). OpenAI has also published deprecation schedules for `whisper-1` and `gpt-4o-transcribe` variants. For sentence-level audio slicing, Azure OpenAI Audio Transcriptions therefore lacks a clean single-request equivalent to Azure Speech Fast Transcription. [OpenAI Audio API reference](https://platform.openai.com/docs/api-reference/audio/createTranscription), [OpenAI deprecations](https://platform.openai.com/docs/deprecations)

### 3.3 Local Apple Silicon ASR (`stable-ts` + `mlx-whisper` + `kotoba-whisper`)

- **`stable-ts` with MLX backend:** `jianfch/stable-ts` provides first-class Apple Silicon support via `pip install -U stable-ts[mlx]` and `stable_whisper.load_mlx_whisper(model_name)` (wrapping `mlx_whisper.load_models.load_model` and binding `transcribe`, `align`, `align_words`, and `refine`). It improves Whisper timestamp accuracy through cross-attention + DTW word-level alignment (`word_timestamps=True`) and silence suppression (`suppress_silence=True`, `suppress_word_ts=True`, snapping word boundaries out of silent ranges). [stable-ts README](https://github.com/jianfch/stable-ts/blob/main/README.md), [stable-ts MLX loader](https://github.com/jianfch/stable-ts)
- **Built-in sentence regrouping and clamped padding:** `stable-ts` exposes `WhisperResult.split_by_punctuation(['。', '？', '！'])`, `regroup()`, and boundary padding (`start_pad` / `end_pad`) that automatically clamps padding so a segment never overlaps the adjacent word or exceeds `max_end`. Its `align()` API can also force-align human-corrected text against audio without re-transcribing. [stable-ts regrouping & alignment](https://github.com/jianfch/stable-ts/blob/main/README.md)
- **`mlx-whisper`:** Apple's `ml-explore/mlx-examples` Whisper package runs natively on Apple Silicon unified memory using MLX, supports `word_timestamps=True`, and loads pre-converted Hugging Face `mlx-community` checkpoints directly. [mlx-examples Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper)
- **`kotoba-whisper` Japanese specialization (`v2.0` vs. `v2.2`):** `kotoba-tech/kotoba-whisper-v2.0` is a Japanese-specialized distilled Whisper model (`distil-large-v3` architecture: full `whisper-large-v3` encoder + 2-layer decoder) trained on the full ReazonSpeech corpus (> 7.2M Japanese speech clips), reporting ~6.3× speedups over `whisper-large-v3` with competitive or lower Japanese CER/WER. `kotoba-tech/kotoba-whisper-v2.2` layers a Hugging Face `transformers` pipeline (`trust_remote_code=True`) on top of the `v2.0` acoustic model to add speaker diarization (`pyannote.audio` + `diarizers`, requiring gated Hugging Face token acceptance) and automatic Japanese punctuation (`punctuators`). Because MLX weights correspond to the underlying Whisper checkpoint (`v2.0`), running `kotoba-whisper` via `stable-ts[mlx]` uses the MLX Whisper weights directly without the PyTorch `pyannote`/`punctuators` pipeline. [kotoba-whisper-v2.0](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0), [kotoba-whisper-v2.2](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.2)

### 3.4 Local machine baseline

Inspected local workstation environment (no local Whisper/ASR tools or model weights are currently installed):

- **Hardware:** Apple M1 Pro, 16 GB unified RAM (sufficient for `kotoba-whisper` / `whisper-large-v3` MLX inference if the offline fallback is added later).
- **Audio & media toolchain:** `ffmpeg` 8.1.1 (built with `libmp3lame`, `libopus`, `silencedetect`, `silenceremove`, `loudnorm`, `dynaudnorm`, and `apad`; built without `--enable-whisper`), `ffprobe`, `ffplay`, `yt-dlp`. [FFmpeg Filters documentation](https://ffmpeg.org/ffmpeg-filters.html)
- **Python & secrets tooling:** `uv`, `python3` (3.8–3.14 available; **Python 3.11 or 3.12** is recommended for MLX/PyTorch wheel compatibility if local ASR is installed later), and 1Password CLI (`op`) for injecting API credentials at runtime without storing secrets in files.

## 4. Empirical benchmark: Azure Fast Transcription on Japanese podcast audio

### 4.1 Test input and execution

- **Sample audio:** 837 s (13m 57s) 16 kHz, 16-bit mono PCM WAV (26,784,078 bytes) Japanese solo podcast recording.
- **API request:** Azure AI Speech Fast Transcription (`api-version=2024-11-15`, `japanwest` region, `locales: ["ja-JP"]`, `profanityFilterMode: "None"`).
- **Latency & status:** HTTP `200 OK` in ~40 s (~21× faster than real time).

### 4.2 Quantitative segmentation metrics

Inspecting the returned JSON (`durationMilliseconds: 837000`):

| Metric | Observed value |
| --- | --- |
| Top-level `phrases[]` count | 49 phrases (~15–19 s each; e.g., Phrase 0 = 15.92 s, Phrase 1 = 17.60 s, Phrase 5 = 19.16 s) |
| Total `phrases[].words[]` tokens | 2,011 tokens |
| Punctuation handling in `words[]` | Japanese punctuation (`。`, `、`, `？`) emitted as separate timestamped tokens after the preceding spoken word |
| Naive sentences (split on `。`, `？`, `！`) | 174 sentences |
| Naive sentence duration distribution | Median **3.40 s** (min **0.20 s**, max **15.76 s**) |
| Duration buckets | **112** in 2–10 s, **54** < 2 s, **8** > 10 s |

Because `Japanese_Listening` targets roughly **3–10 second** self-contained utterances, the raw word stream already places most candidate sentences in the target window once regrouped on punctuation, but the 54 sub-2 s fragments and mid-sentence splits demonstrate why automated slicing without review would yield low-quality Cards.

### 4.3 Concrete observed edge cases

1. **Synthetic phrase-boundary periods (mid-sentence cuts):** When continuous speech hits Azure's ~15–19 s phrase duration cap, Azure terminates the phrase with a synthetic `。` token even mid-clause. Verified verbatim examples across adjacent `phrases[]`:
   - **Phrase 0 → Phrase 1** (190 ms gap between 16.19 s and 16.38 s):
     `…空にはね。` | `入道雲って言って、夏に見える雲が見えています。`
   - **Phrase 6 → Phrase 7** (430 ms gap between 118.96 s and 119.39 s):
     `…あの、今回。` | `話題に取り上げてみようかなと思いました。`
   - **Phrase 7 → Phrase 8** (1,130 ms gap between 135.47 s and 136.60 s):
     `…まあ何かをこう始める時に。` | `いう言葉なんですね。`
   - (Same pattern recurs immediately at **Phrase 8 → Phrase 9**: `…2人以上の人が同じタイミングで。` | `何かをするときにせーのっていう言葉を使います。`)
2. **Homophone kanji conversion error:** In Phrase 1, immediately after introducing `入道雲` (cumulonimbus clouds), Azure transcribed `黙々と大きくなってるんですけどね。` (kanji `黙々と`, "silently/diligently") instead of the intended onomatopoeia `もくもくと大きくなってるんですけどね。` ("billowing up").
3. **Short `< 2 s` standalone fillers:** Discourse markers such as `はい。` appear as standalone sentences (e.g., Phrase 2 at 48.34–49.04 s, Phrase 3 at 57.63–59.31 s, Phrase 7 at 123.47–124.27 s) and must be filtered out rather than turned into Notes.
4. **Trailing punctuation token timestamps:** Punctuation tokens carry their own `offsetMilliseconds` and `durationMilliseconds` *after* the final spoken word (e.g., `です` ends at 10.03 s while its `。` spans 10.31–10.47 s). Clip end boundaries should anchor to the **last spoken word's end** plus clamped padding rather than the trailing punctuation token's end, preventing accidental bleed into the following utterance.

### 4.4 Audio alignment audit

Three representative sentences were sliced from the WAV using `ffmpeg` anchored to spoken-word timestamps with ~150 ms clamped padding and encoded to MP3 (~16–37 KB each), then audited directly by listening:

| Candidate | Spoken-word span | Sliced MP3 span | Transcript | Listening audit |
| --- | --- | --- | --- | --- |
| `02` | 7.15–10.03 s (`。` 10.31–10.47 s) | `7.00–10.20 s` | `今日はですね、とってもいい天気です。` | Clean silence at both ends; zero clipped syllables; zero bleed |
| `03` | 10.47–14.67 s (`。` 15.03–15.19 s) | `10.32–14.85 s` | `まるで夏のような天気が戻ってきました。` | Clean silence at both ends; zero clipped syllables; zero bleed |
| `13` | 65.35–72.15 s (`。` 72.15–72.31 s) | `65.20–72.35 s` | `最近、子供たちが園で運動会の練習をしているんですね。` | Clean silence at both ends; zero clipped syllables; zero bleed |

This confirms that Azure Fast Transcription word-level timestamps are accurate enough for direct listening Card audio extraction without running a second forced-alignment pass.

## 5. Repository integration constraints

Any future implementation must conform to the existing repository contracts without altering the `Japanese_Listening` Note Type or Card Type:

- **Note Type schema (`Japanese_Listening`):** Six ordinary Fields in exact order—`ListeningID` (required, quoted YAML string `{FileIndex}_{Sequence}`, e.g., `"001_0001"`), `Audio` (required, `[sound:basename]`), `JapaneseSentence` (required), `Reading` (optional), `Notes` (optional), `Source` (optional)—plus native `Tags` metadata mapped to column 7 (`#tags column:7`). There is no English translation Field. Generates one Card Type (`ListeningComprehension`), conditional on `Audio`. [Note Type schema](../note-types/Japanese_Listening/note-type.md), [entries config](../note-types/Japanese_Listening/entries/entries-config.yaml)
- **Media naming & references:** Store sliced recordings in the flat project-root `media/` directory using `{notetype-slug}__{note-id}__audio.mp3` (e.g., `media/japanese_listening__001_0001__audio.mp3`). Store only the Anki basename reference in `Audio` (`[sound:japanese_listening__001_0001__audio.mp3]`), never a `media/` path. [AGENTS.md](../AGENTS.md)
- **Default CSV/Desktop import workflow:** Emit Notes into `note-types/Japanese_Listening/entries/{NNN}_{slug}.yaml` (declaring `notetype: Japanese_Listening`, `deck: Japanese::Listening`, and `entries`), then validate and regenerate its CSV and `entries/` symlink via `tools/yaml_to_csv/.venv/bin/python tools/yaml_to_csv/yaml_to_csv.py --file ...`. Never hand-edit generated CSV files. [YAML-to-CSV README](../tools/yaml_to_csv/README.md)
- **Media copying into `collection.media`:** Anki's text/CSV import does **not** copy audio files into the Collection; referenced MP3 files must be copied into Anki's flat `collection.media` directory preserving basenames before or alongside Desktop import. Likewise, the repository's optional sandbox-only `tools/headless_import/` validates media presence in a sandbox but does not upload or copy media. [Anki text import documentation](https://docs.ankiweb.net/importing/text-files.html), [Headless import README](../tools/headless_import/README.md)

## 6. Proposed two-step, backend-agnostic architecture

```text
Source audio (podcast/clip)
  │
  ▼  Step 1: Transcribe & regroup (pluggable ASR backend)
     ├── Primary: Azure AI Speech Fast Transcription (direct upload, ja-JP)
     └── Offline fallback: local stable-ts[mlx] + kotoba-whisper
  │
  ▼  Editable Candidate Manifest (YAML/JSON)  ◄── Human / Agent Review
     • Merge synthetic phrase-boundary splits (e.g., Phrase 0→1, 6→7, 7→8)
     • Fix homophones (e.g., 黙々と → もくもくと)
     • Drop fillers (< 2 s) & select self-contained ~3–10 s sentences
     • Optional: populate Reading, Notes, Source, Tags
  │
  ▼  Step 2: Materialize Media & Notes (deterministic, offline)
     • ffmpeg slice per approved segment:
         - Anchor to first/last spoken word
         - Apply ~150 ms padding clamped to neighboring spoken words & audio bounds
         - EBU R128 loudness normalization (`loudnorm`) → mono MP3 (`libmp3lame`)
         - Write to `media/japanese_listening__{ListeningID}__audio.mp3`
     • Emit/append `note-types/Japanese_Listening/entries/{NNN}_{slug}.yaml`
     • Run `tools/yaml_to_csv/.venv/bin/python tools/yaml_to_csv/yaml_to_csv.py --file ...`
     • Copy referenced MP3s to Anki's `collection.media` for Desktop import
```

### Key design properties

1. **Backend-agnostic manifest boundary:** Step 1 normalizes any ASR backend's output into a single candidate manifest schema containing source metadata (`source_audio`, `source_label`, `backend`, `duration_s`), ordered candidate items (`candidate_id`, `start_s`, `end_s`, `prev_word_end_s`, `next_word_start_s`, `text`, `phrase_boundary_flag`, optional `speaker`/`confidence`, `status: keep | drop | merge_prev`), and optional Note enrichment fields (`reading`, `notes`, `tags`). Step 2 reads only this manifest and never imports Azure SDKs or MLX.
2. **Heuristic flagging before review:** Step 1 can automatically flag likely review targets without destructively altering the transcript:
   - Sentences ending right at an Azure `phrases[]` boundary (especially when the trailing token is a particle/connective such as `ね。`, `に。`, `で。`, `は。`, or `今回。`), hinting `merge_next` / `merge_prev`.
   - Utterances shorter than 2.0 s or longer than 10.0 s (defaulting `< 2.0 s` fillers to `drop` while keeping them visible for override).
3. **Deterministic, re-runnable Step 2:** Assigning `ListeningID` values only during Step 2 (or pinning them in the approved manifest once minted) keeps IDs stable and non-reused per `Japanese_Listening`'s ID strategy. Clamping ~150 ms padding to `prev_word_end_s` / `next_word_start_s` (and `[0, duration_s]`) ensures tight, bleed-free clips even in rapid speech, while `ffmpeg` `loudnorm` keeps playback volume consistent across Cards from different podcasts. [FFmpeg `loudnorm` filter](https://ffmpeg.org/ffmpeg-filters.html)
4. **Secret handling:** When invoking Azure AI Speech Fast Transcription, credentials should be injected via environment variables (e.g., via 1Password CLI `op run` at invocation time) rather than persisted in manifests, YAML entry files, or tool config.
5. **Drop-in offline path:** Adding local `stable-ts[mlx]` + `kotoba-whisper` later requires only a new Step 1 adapter in a dedicated Python 3.11/3.12 virtual environment emitting the same candidate manifest schema; Step 2, review habits, media naming, and Anki import remain unchanged.

## 7. Open questions before implementation

1. **Manifest location & lifecycle:** Decide whether intermediate candidate manifests live under an untracked scratch/working directory (disposable after Step 2) or in a git-ignored tool workspace alongside source audio paths.
2. **Fast Transcription API version & `enhancedMode`:** Benchmark `api-version=2025-10-15` (with `phraseList` or `enhancedMode` / `MAI-Transcribe-2` word timestamps) against `2024-11-15` on the same Japanese podcast sample to check whether synthetic phrase-boundary periods and homophone errors decrease while keeping word-level timestamp precision.
3. **`ffmpeg` audio encoding preset:** Confirm target MP3 encoding parameters (e.g., mono 44.1/48 kHz or 24 kHz, VBR/CBR bitrate, single-pass vs. two-pass `loudnorm` target such as `-16 LUFS` / `-1.5 dBTP`) to balance voice clarity and AnkiWeb media size.
4. **Media staging convenience:** Decide whether Step 2 should only emit files into repository `media/` and print the copy command, or provide an opt-in helper to copy new basenames into a user-specified `collection.media` path (with collision checks matching `AGENTS.md`'s media stability rule).
