# Local Indian Voices

Turn a plain text script into clean narration in an Indian English voice, with subtitles. It runs on one laptop graphics card, needs no internet after setup, and costs nothing per minute.

- **Ten ready voices:** five men and five women, all invented from written descriptions. None copies a real person.
- **Checked sound:** every line is read two or three times. The cleanest take with clear words is kept.
- **One command:** a script goes in; WAV, MP3 and SRT subtitles come out.

```powershell
python say.py my-script.txt
```

![How the pipeline works](docs/images/how-it-works.svg)

## Listen

Each voice reads the same three lines at about the same loudness. Open a file and press play, or download it.

| Voice | Designed to sound | Pitch | Clearness | Sample |
|---|---|---|---|---|
| `young-male` (default) | friendly young man | 134 Hz | 13.1 dB | [play](samples/young-male.mp3) |
| `young-female` (default) | friendly young woman, brightest voice | 247 Hz | 18.2 dB | [play](samples/young-female.mp3) |
| `calm-male` | mature, calm, deep | 125 Hz | 13.1 dB | [play](samples/calm-male.mp3) |
| `soft-female` | soft, warm, low | 192 Hz | 17.8 dB | [play](samples/soft-female.mp3) |
| `deep-male` | very deep, slow, serious | 97 Hz | 13.9 dB | [play](samples/deep-male.mp3) |
| `story-male` | gentle, expressive storyteller | 122 Hz | 13.4 dB | [play](samples/story-male.mp3) |
| `news-male` | calm evening news | 130 Hz | 13.8 dB | [play](samples/news-male.mp3) |
| `low-female` | low, rich, slow | 137 Hz | 18.7 dB | [play](samples/low-female.mp3) |
| `news-female` | polished presenter | 194 Hz | 16.3 dB | [play](samples/news-female.mp3) |
| `elder-female` | kind grandmother, unhurried | 203 Hz | 19.6 dB | [play](samples/elder-female.mp3) |

**Pitch** is the middle pitch of the sample. **Clearness** is explained [below](#how-clearness-is-measured); compare men with men and women with women.

![Pitch of each voice](docs/images/pitch.svg)

## Set up

You need Windows 10 or 11, an NVIDIA graphics card with 8 GB of memory, Python 3.11, [ffmpeg](https://ffmpeg.org) and about 15 GB of free disk space.

```powershell
git clone https://github.com/cosmicparadox11/local-indian-voices
cd local-indian-voices
powershell -ExecutionPolicy Bypass -File setup.ps1
```

This makes a Python environment in `qwen/` and downloads the two models into `models/`. The pipeline was built and tested on one computer. The setup script lists the same versions, but it has not been run on a second computer yet.

## Narrate a script

Write a text file:

```text
# Lines that start with # are notes and are not read.
M: In 1989, a fire destroyed India's first chip plant at Mohali. The loss was about ₹60 crore.
F: It took eight years to start again. By then, the world had moved on.

M: Now look at 2026. India spends $36 billion a year on imported chips.
```

`M:` is the man and `F:` is the woman. Leave them out for one voice. An empty line makes a longer pause.

```powershell
python say.py examples/example-script.txt
```

The result goes into `said/example-script/`.

| Option | What it does |
|---|---|
| `--voice=story-male` | one voice for the whole script |
| `--male=news-male --female=low-female` | the voices for `M:` and `F:` |
| `--pace=1.1` | 10% faster, same pitch |
| `--loud=-14` | louder (the normal level is -16 LUFS) |
| `--check` | shows how the script will be read, without recording |
| `--voices` | lists the voices |

- **Numbers** are written out for you: `₹60 crore`, `$36 billion`, `1989`, `20%`, `2nd`, `90 nm` and `F404`.
- **Names** that come out wrong go into `say-as.json`, for example `"ISRO": "Issro"`.
- **After an edit**, only the changed lines are recorded again.

## Models

| | Voice maker | Script reader |
|---|---|---|
| Model | [Qwen3-TTS-12Hz-1.7B-VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) | [Qwen3-TTS-12Hz-1.7B-Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) |
| Job here | makes a new voice from a description | reads any text in a saved voice |
| Size | 1.7 billion parameters, 3.8 GB, plus a 0.7 GB audio tokenizer | the same |
| Main network | 28 layers, 2048 wide, 16 attention heads, 16 sound-code groups | the same |
| Output | 24 kHz mono (`say.py` saves 48 kHz) | the same |
| Run as | `bfloat16` on the graphics card | the same |
| Licence | Apache 2.0 | Apache 2.0 |

Both are by the Qwen team at Alibaba: [code](https://github.com/QwenLM/Qwen3-TTS), [technical report](https://arxiv.org/abs/2601.15621). The models are not stored in this repository, and nothing here was trained or fine-tuned.

**Measured on an RTX 4070 Laptop (8 GB):** 1.5 to 1.9 seconds of work per second of speech, counting all takes, and about 7 GB of graphics memory. Loading the model adds a minute or more. Only one model fits at a time, so `gpu_wait.py` waits for other known jobs to finish.

The word check uses the offline speech recogniser built into Windows.

## How a voice is made

```powershell
qwen/Scripts/python design_voices.py new-name
```

1. Add a name, `male` or `female`, a wanted pitch range and a description to `library.json`.
2. The maker reads one passage 4 to 10 times, with a different random seed each time.
3. A version is dropped if its pitch is outside the range, or if fewer than 80% of its words are recognised.
4. The cleanest version left becomes the reference clip.
5. The reader model then reads three test lines in that voice. The voice is saved only if this reading is also clean and clear.

![Every version made for each voice](docs/images/design-takes.svg)

One attempt is not enough: 51 versions were made to get eight voices, and their clearness varied by several dB for the same description. `calm-male` and `soft-female` were made earlier with a simpler version of this method, three versions each, so they are not in this chart.

**What we learned about descriptions**
- "Bright, high-pitched, energetic" gave shrill voices, and men who sounded like women.
- "Firm, crisp" gave a rough newsreader. "Smooth, full, rounded" fixed it.
- "Smooth, warm, clear words, easy pace" worked best.

## How a line is recorded

1. The text is split into pieces of one to three sentences.
2. Each piece is read at least twice, at temperatures 0.9 and 0.7, and a third time at 0.55 if it is still rough or unclear.
3. Each take gets a score: `clearness in dB + 8 × share of words recognised`. A take that is far too fast, too slow or unclear loses to one that is not.
4. The best takes are joined with silent pauses, set to the same loudness for both voices, and kept below -1 dB peak.
5. Subtitles are placed on the real pauses in the recording.

### How clearness is measured

`clean_score.py` estimates the harmonics-to-noise ratio of the voiced parts, from the autocorrelation of 40 ms windows:

```text
clearness = 10 · log10( r / (1 − r) )     r = strength of the repeating part of the voice
```

A higher number means more voice and less hiss or roughness. High voices measure higher than low ones, so the targets differ: about 13 dB for men and 17 dB for women.

**What it cannot do:** it measures noise, not warmth, accent or emotion. Always listen before publishing. The word check also mishears many Indian names that are said correctly.

| `young-male` | `young-female` |
|---|---|
| ![Spectrogram of young-male](docs/images/spectrogram-young-male.png) | ![Spectrogram of young-female](docs/images/spectrogram-young-female.png) |

*Time runs left to right, and pitch runs from 0 to 10 kHz upwards. The black gaps are pauses, with no hiss in them.*

## What is different about this pipeline

The speech models are Qwen's work, and Qwen's own guide suggests designing a voice and then reusing it. What this project adds is the part around them:

1. **It measures noise and picks by it.** Models like this give a different result every time. Here each line competes against its own retakes on a noise score and a word check.
2. **Voices must pass a test.** A voice is saved only after it has the wanted pitch, clear words and clean sound, both when it is designed and when it reads new text.
3. **It is made for Indian narration.** It has ten Indian English voices, and it reads crore, lakh, rupees and names the way a narrator would say them.
4. **It fits an 8 GB laptop card.** Models take turns, and recordings queue behind other jobs instead of crashing them.
5. **It finishes the job.** You get levelled audio and subtitles, and an edit records only the changed lines.

Each idea exists elsewhere on its own. In a short search in December 2026 we did not find another open project that puts them together, but that search was not exhaustive.

## Limits
- English only so far. The models support ten languages, and Hindi is not one of them.
- Windows only, because of the word check and the graphics card queue.
- The accent comes from a description, so its strength can vary between voices.
- Four of the men are close in pitch (122 to 134 Hz) and differ mainly in tone and pace.

## Files

| File | Use |
|---|---|
| `say.py` | script to finished audio and subtitles |
| `narrate.py` | records lines and keeps the best take |
| `design_voices.py`, `library.json` | make new voices |
| `clean_score.py` | measures noise |
| `hear.ps1` | word check |
| `gpu_wait.py` | waits for the graphics card |
| `say-as.json` | how to say difficult names |
| `narrators/` | the ten saved voices, their texts and the defaults |
| `samples/` | one sample of each voice |
| `docs/` | images and the measurements behind them |
| `tools/make_images.py` | draws the images again from the measurements |

## Fair use
- Copy a real person's voice only with their permission.
- Say that a voice is AI-made where the platform asks for it.
- No licence has been chosen for this repository yet. The Qwen models have their own Apache 2.0 licence.
