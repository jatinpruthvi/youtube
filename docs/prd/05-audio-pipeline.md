# PRD-05 — Voiceover, Alignment & Audio Mastering

**Track:** T05 — Voiceover, Forced Alignment & Audio Mastering  
**Status:** Blocked (requires GPU worker — INF-01)  
**Dependencies:** INF-01 (GPU worker), AUD-04 (BGM/SFX library)  
**Blocks:** AUD-05, AUD-06, REN-02 (future)

---

## 1. Overview

Zero-marginal-cost audio pipeline: GPU TTS, forced word alignment, audio mastering with BGM ducking and SFX sync. All audio mastered to -14 LUFS broadcast standard.

---

## 2. Requirements

### TTS (AUD-01)
- GPU TTS engine: MeloTTS / Kokoro-82M
- Azure TTS fallback
- Pinned voice ID for determinism
- 48 kHz sample rate

### Lexicon & Alignment (AUD-02)
- Pronunciation lexicon for economic terms, country names, acronyms
- WhisperX word-level timestamps
- WordTiming: word, start_ms, end_ms (non-overlapping, ordered)

### Audio Mastering (AUD-03)
- Integrated loudness: -14 LUFS ± 0.1
- True peak ceiling: -1.0 dBTP
- BGM ducking under narration
- SFX sync to word timings
- SceneAudio: scene_id, wav_sha256, sample_rate, words[]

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

- **AUD-01 requires GPU worker (INF-01)** — not available
- **AUD-02 depends on AUD-01** — forced alignment
- **AUD-03 depends on AUD-01** — mixing and mastering
- **AUD-05 depends on AUD-03 + AUD-04** — BGM integration into renders
- **AUD-06 depends on AUD-03** — audio watermarking

---

## 5. Acceptance Criteria

- [ ] GPU TTS generates 48 kHz WAV with pinned voice
- [ ] WhisperX produces word-level timestamps
- [ ] Loudness: -14 LUFS ± 0.1, true peak ≤ -1.0 dBTP
- [ ] BGM ducks under narration
- [ ] SFX synced to word timings
- [ ] 6 BGM tracks + 15 SFX with commercial licenses
- [ ] AudioSpec validates non-overlapping, ordered word timings
