# PRD-05 — Voiceover, Alignment & Audio Mastering

**Track:** T05 — Voiceover, Forced Alignment & Audio Mastering  
**Status:** Done on the CPU. AUD-01, AUD-02, AUD-03, AUD-04, AUD-05 and AUD-06 are complete. The GPU TTS engines (MeloTTS, Kokoro) are not deployed and are not needed for the first episode.  
**Dependencies:** AUD-04 (BGM/SFX library), `faster-whisper` and FFmpeg (both run on the CPU)  
**Blocks:** REN-09 (the master muxer) and PUB-02 (SRT timings)

---

## 1. Overview

Zero-marginal-cost audio pipeline: CPU TTS, forced word alignment, an audio-fact gate, and mastering with BGM ducking and SFX sync. All audio is mastered to the -14 LUFS broadcast standard.

---

## 2. Requirements

### TTS (AUD-01 — Done)
- CPU engine: Piper, `en_US-libritts_r-medium`, speaker 1 (LibriTTS-R, CC BY 4.0)
- GPU TTS engine: MeloTTS / Kokoro-82M (not deployed)
- Azure TTS fallback
- Pinned voice ID and pinned model hash for determinism
- 48 kHz sample rate, resampled from the model's 22.05 kHz
- `factory narrate` writes one real 48 kHz WAV from one scene

### Lexicon & Alignment (AUD-02, AUD-03 — Done)
- Pronunciation lexicon for economic terms, country names, acronyms
- `faster-whisper` word timestamps on the CPU (`tiny.en` by default)
- ASR words are matched to the script words with a longest common subsequence
- Numbers compare as values, so `82,000` matches "eighty-two thousand"
- Unmatched words take the gap between their matched neighbours
- Below 55% word coverage the aligner raises: a guess is not a timing
- WordTiming: word, start_ms, end_ms (non-overlapping, ordered)
- `factory align` writes `alignment/<scene>.json`

### Spoken-number gate (AUD-06 — Done)
- The scene audio is transcribed by the same ASR model
- Every number on both sides is normalised to a value
- A number spoken and not heard fails; a number heard and not written fails
- A spoken number outside 5% of a scene fact fails
- `factory check-audio` writes `audio_check/<scene>.json`
- Golden fixture for the normaliser: `tests/fixtures/audio/numbers.json`

### Audio Mastering (AUD-05 — Done)
- Integrated loudness: -14 LUFS ± 0.1
- True peak ceiling: -1.0 dBTP
- BGM ducking under narration (`sidechaincompress`)
- SFX sync to word timings
- Measured gain pass, then a verify pass on the written file; six passes maximum
- `factory mix` writes `master.wav` and `mix_report.json`

### Audio Library (AUD-04 — Done)
- 6 loopable BGM tracks in `assets/audio/bgm/`
- 15 SFX in `assets/audio/sfx/`
- `assets/licenses.json` with commercial use documentation

---

## 3. AudioSpec Schema

```
AudioSpec:
  episode_id: str
  voice_id: str
  lexicon_version: str
  loudness: Loudness (integrated_lufs, true_peak_dbtp)
  scenes: list[SceneAudio]
    scene_id: str
    wav_sha256: str
    sample_rate: int (48000)
    words: list[WordTiming] (word, start_ms, end_ms)
```

---

## 4. Blockers

- **GPU TTS engines** (MeloTTS, Kokoro) need the GPU worker (INF-01). The CPU path does not.
- **The Piper voice model is not in the repo** — 79 MB; download it to `data/models/piper/`.
- **The ASR model is not in the repo** — `tiny.en` sits in `data/models/asr/` after the first run.
- **FFmpeg** is bundled by `imageio-ffmpeg` when no system binary exists.

---

## 5. Acceptance Criteria

- [x] TTS generates 48 kHz WAV with a pinned voice (Piper, CPU)
- [ ] GPU TTS runs the MeloTTS / Kokoro engines
- [x] WhisperX-class word-level timestamps (faster-whisper, CPU)
- [x] Loudness: -14 LUFS ± 0.1, true peak ≤ -1.0 dBTP
- [x] BGM ducks under narration
- [x] SFX synced to word timings
- [x] 6 BGM tracks + 15 SFX with commercial licenses
- [x] AudioSpec validates non-overlapping, ordered word timings
- [x] Every spoken number is diffed against the scene facts before render
