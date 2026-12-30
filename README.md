# Local Indian Voices

A voice studio that runs entirely on your own computer. Turn a script into clean narration in an Indian English voice, record and clean your own voice, change it live, or invent a new voice with dials.

![Voice Studio: the Script screen](docs/images/studio-script.png)

- **Ten ready voices:** five men and five women, all invented from written descriptions. None copies a real person.
- **Checked sound:** every line is read two or more times, and the cleanest take with clear words is kept.
- **Private and free:** no account, no upload, no cost per minute. It works offline after setup.

[![Download Voice Studio](docs/images/btn-studio.svg)](https://github.com/cosmicparadox11/local-indian-voices/archive/refs/heads/main.zip)

**Start here:** download, unzip, and double-click **`Install or Update.bat`**. Then double-click **`Voice Studio.bat`**.

![How the pipeline works](docs/images/how-it-works.svg)

## The studio

| Screen | What you can do |
|---|---|
| **Script** | Write a script for one or two voices. Watch each line being recorded, with its clearness and word check. Pick another take, try a line again, or click a line to change its words. Put music underneath, and export everything for a video editor. |
| **Record** | Record yourself, with a teleprompter and a level warning. Remove noise, mains hum and some echo, and compare with the original in one click. With the [add-ons](#downloads), keep only your own voice, or speak in a saved voice. Save the recording as your own voice. |
| **Live** | Change your pitch, size and tone while you speak, with about 0.1 s of delay. With the [add-ons](#downloads), speak as a saved voice, remove other people's voices, and send the result to Zoom, Meet, OBS or a game. Mute, or hold a key to talk. Type a sentence and a saved voice says it. |
| **Voices** | Hear every voice and choose the defaults. Make a new one with dials for age, pitch, warmth, energy and speed, plus personality, accent and role. Teach it how to say names. |
| **Add-ons** | Download each extra on its own, check for updates, and see at a glance whether everything is installed. |

**Personalities** set the speed, pauses, tone and expression together: Natural, Documentary, Storyteller, News, Excited, Calm and Film trailer. Speed, pause, tone and pitch dials change a finished narration in about a second, with no new recording.

**Your own presets** work on the Script, Record and Live screens. Set the dials, choose "Save these settings" and give them a name.

**Advanced controls** cover the number of takes, expression, variety, word-check weight, clearness goal, seed, evenness, air and loudness. Effects are Radio, Robot, Hall, Cave, Double and Whisper.

The strip at the bottom always shows what is happening, how much graphics memory is in use, and a Stop button.

| Record and clean | Change your voice live |
|---|---|
| ![Record screen](docs/images/studio-record.png) | ![Live screen](docs/images/studio-live.png) |

| Make a voice | Light theme |
|---|---|
| ![Voices screen](docs/images/studio-voices.png) | ![Light theme](docs/images/studio-light.png) |

### Works with your files and editor

- **Drop a file anywhere:** a text file or subtitles become the script. A sound or video file opens in Record, or becomes the background music when you are on the Script screen.
- **Background music** loops to the right length, stays below the voice, drops further while someone speaks, and fades in and out. Two dials set how much.
- **Download all as ZIP** holds the voice, the version with music, every line as its own file, subtitles, and `timings.json` with the exact start and end of each line.
- **Edit in Record** sends a finished narration to the Record screen, to clean it, change its voice or add an effect.

**Using a dial:** drag up or down, use the arrow keys, or double-click to reset. Hold Shift while dragging for fine changes.
**Keys:** `1` to `5` change the screen, `Space` plays or pauses, and `R` records. While the live voice is on, `M` mutes, and holding `T` talks if "Hold T to talk" is ticked.

### Use your own voice

1. In **Record**, read the text shown for 8 to 20 seconds in a quiet room.
2. Open "Save this as a voice", check that the text has every word of the recording, name it and confirm that the voice is yours.
3. Choose it in **Script**. The copy follows the mood of the recording, so save one voice for each mood: calm, excited, serious.

Your recordings, voices and projects stay in the `me` folder. Git ignores that folder, so they are never uploaded with the code. Removed items go to `me/removed`.

### Connect another program

While the studio is open, any program on the same computer can ask it to speak:

```powershell
Invoke-RestMethod http://127.0.0.1:7860/api/say -Method Post -Headers @{"X-Studio"="1"} -Body '{"text":"Namaste.","voice":"young-male"}'
```

The answer has the addresses of a WAV and an MP3. The studio only listens on this computer, and it refuses requests from other websites.

### How well the cleaning works

We added noise to a clean recording and compared the result with the original:

| Noise added | Match with the clean voice, before | After, at 60% | Noise in pauses |
|---|---|---|---|
| Heavy (10 dB below the voice) | 10 dB | 18 dB | 22 dB quieter |
| Medium (20 dB) | 20 dB | 25 dB | 22 dB quieter |
| Light (30 dB) | 30 dB | 33 dB | 22 dB quieter |

This removes steady noise, such as a fan, AC or hiss, and needs no add-on. It reduces room echo only slightly. For other people talking, traffic or music, use the Voice Cleaner add-on.

The Voice Cleaner, measured the same way with one 12-second clip of a saved voice:

| Sound added | Match with the clean voice, before | After |
|---|---|---|
| Another person talking | 8 dB | 15 dB |
| Clattering (simulated) | 17 dB | 30 dB |
| Nothing | same | almost unchanged (60 dB) |

It works about 3 times faster than the recording plays, and uses about 3.4 GB of graphics memory. The developers' own figures are on its [model page](https://huggingface.co/inworld/voice-isolator-v1.5).

### How well the voice changing works

We turned one 12-second clip of the `young-male` voice into two other voices:

| Target | Pitch, before and after | Target pitch | Likeness to the target, 1 is identical | Words the recogniser heard |
|---|---|---|---|---|
| `young-female` | 144 to 240 Hz | 255 Hz | 0.94 | 84% |
| `deep-male` | 144 to 106 Hz | 100 Hz | 0.95 | 84% |
| Original clip | | | | 88% |

The timing did not shift. Live, each 320 ms piece takes about 180 ms to change on an RTX 4070 Laptop, with no gaps in the test. The Live screen showed a delay of 0.7 to 1 second. The likeness comes from the model's own voice comparison, not from listeners.

## Downloads

Only the studio and its two voice models are needed. Everything else is optional, and each add-on is a separate download.

**Easiest way:** open the studio, choose **Add-ons**, and press the download button on the one you want. It downloads the model and its code, checks both, and can continue after a break. `Install or Update.bat` can fetch all of them at once.

![Add-ons screen with separate download buttons, updates and a health check](docs/images/studio-addons.png)

| | What it adds | Model and licence |
|---|---|---|
| [![Narrator model](docs/images/btn-narrator.svg)](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) | Reads scripts. **Needed**; the installer downloads it. | Qwen3-TTS 1.7B Base, Apache 2.0 |
| [![Voice maker model](docs/images/btn-maker.svg)](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) | Makes new voices. **Needed**; the installer downloads it. | Qwen3-TTS 1.7B VoiceDesign, Apache 2.0 |
| [![Voice Cleaner](docs/images/btn-cleaner.svg)](https://huggingface.co/inworld/voice-isolator-v1.5/resolve/14391577db79d697cd9128bf04d0cb8ce511c2b9/denoiser.safetensors?download=true) | Keeps your voice and removes other people, traffic, clatter and music from a recording. | [Voice Isolator 1.5](https://huggingface.co/inworld/voice-isolator-v1.5) by Inworld, Apache 2.0 |
| [![Voice Changer](docs/images/btn-changer.svg)](https://huggingface.co/ResembleAI/chatterbox/resolve/5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18/s3gen.safetensors?download=true) | Turns your voice into a saved voice and keeps your own timing and acting. | [Chatterbox](https://huggingface.co/ResembleAI/chatterbox) by Resemble AI, MIT |
| [![Live Focus](docs/images/btn-focus.svg)](https://huggingface.co/arbazsiddiqui/voxlock) | Removes other people's voices while you speak live. Runs on the processor. | [VoxLock 1.4](https://huggingface.co/arbazsiddiqui/voxlock) by Arbaz Siddiqui, Apache 2.0 |
| [![Virtual Cable](docs/images/btn-cable.svg)](https://vb-audio.com/Cable/) | Sends your live voice to Zoom, Meet, OBS or a game. | [VB-CABLE](https://vb-audio.com/Cable/) by VB-Audio, free, donations welcome |

Or use the command line:

```powershell
python addons.py                      # what there is, and what you already have
python addons.py get cleaner          # one add-on: cleaner, changer, focus or cable
python addons.py get all              # all four, about 1.7 GB
```

**If you use the buttons above for Voice Cleaner or Voice Changer,** save the file in `addons/cleaner` or `addons/changer`, then press Download in the studio. It checks your file and fetches only the small missing parts. To remove an add-on, delete its folder.

**Virtual Cable** adds a Windows sound driver, so you run its installer yourself: right-click `VBCABLE_Setup_x64.exe`, choose **Run as administrator**, then restart Windows. On the Live screen of the studio, press **Use it**. In Zoom or OBS, choose **CABLE Output** as the microphone.

**Why these models:** we compared the open models available in December 2026. Voice Isolator 1.5 replaced two older choices, MossFormer2 and DeepFilterNet, because one model does both jobs at full 48 kHz quality. For live voices, MeanVC2 and X-VC promise a shorter delay. Both need several extra models from other sites and more setup, so they are not included yet.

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

1. [Download the ZIP](https://github.com/cosmicparadox11/local-indian-voices/archive/refs/heads/main.zip) and unzip it, or use `git clone`.
2. Double-click `Install or Update.bat` and type `1`. It downloads about 9 GB of voice models, plus the program parts and add-ons. If it stops, run it again and it continues.
3. Double-click `Voice Studio.bat`.

The installer was built on one computer and has not been run on a second one yet. If something is missing, it says what and how to get it.

### Update or add features

The same script does everything. Run it by double-clicking, or from PowerShell:

```powershell
python update.py             # look only: what is here, what is missing, what is newer
python update.py all         # install or update everything, with all add-ons
python update.py studio      # update the studio only
python update.py cleaner     # one add-on: cleaner, changer, focus or cable
python update.py shortcut    # put a Voice Studio shortcut on the desktop
```

The **Add-ons** screen has the same choices as buttons. An update never touches your recordings, voices, scripts or presets. The program files it replaces are kept in `backup`. The studio looks for updates only when you press the button, and sends nothing about you. What changed is in [CHANGELOG.md](CHANGELOG.md).

## Narrate from the command line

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
- **Names** that come out wrong go into the Voices screen, or into `say-as.json`, for example `"ISRO": "Issro"`.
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

The studio keeps the model loaded between requests, so later lines start at once. It frees the graphics card after two idle minutes.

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
6. **Recording, cleaning, live changing and narration share one local app.** A recording can become a voice, and that voice can read a script a minute later.

Each idea exists elsewhere on its own, and larger open projects such as [Voicebox](https://github.com/jamiepine/voicebox) offer more speech models and a full timeline editor. In a short search in December 2026 we did not find another open project that picks takes by measured noise and is built for Indian narration, but that search was not exhaustive.

## Limits
- English only so far. The models support ten languages, and Hindi is not one of them.
- Windows only, because of the word check and the graphics card queue. Use Chrome or Edge for the studio; choosing the output device needs one of them.
- Without the Voice Changer add-on, the live changer only shifts pitch and voice size.
- Voice Cleaner works best with one other person. A loud crowd is reduced, not removed. It needs the graphics card to be quick.
- Live Focus learns your voice in the first few seconds of speech, and the sound pauses briefly when it switches on. Its output has telephone-like detail, up to 8 kHz.
- The Voice Changer adds an inaudible mark to finished recordings that says the sound was made by AI. Live sound does not have this mark.
- Speaking live in a saved voice has a delay of 0.7 to 1 second, because it works in pieces of a third of a second. That suits streams and recordings better than a quick conversation. With Live Focus as well, it is slightly longer, with one pause of about a second while it learns your voice.
- The Base model takes no written directions for emotion. Personality comes from the voice, the expression dial, speed, pauses and tone.
- The accent comes from a description, so its strength can vary between voices.
- Four of the men are close in pitch (122 to 134 Hz) and differ mainly in tone and pace.

## Files

| File | Use |
|---|---|
| `studio.py`, `Voice Studio.bat` | open the studio |
| `update.py`, `Install or Update.bat` | install, update and add features; `setup.ps1` installs the engine only |
| `studio/` | the app: local server, voice engine and web pages |
| `addons.py`, `power.py` | download the add-ons, and run them; both also work on their own |
| `clean_voice.py` | cleans and changes a recording; also works on its own |
| `script_text.py`, `finish.py`, `listen.py` | numbers to words, joining and subtitles, word and pitch checks |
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
- Do not use a changed voice to pass as someone else.

## Licence

The code, voices and samples in this repository are under the [MIT licence](LICENSE). The Qwen3-TTS models are downloaded separately, under their own Apache 2.0 licence. The add-ons, ffmpeg and the Python packages have their own licences too. None of them is included in this repository.
