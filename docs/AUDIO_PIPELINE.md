# Audio production

New generations default to local neural voice isolation, voice mastering, music automation and scene effects. No cloud audio API is used. Existing exports are not modified automatically.

## Voice

The original recording is preserved. The default studio profile uses checksum-pinned DPDFNet2 high-resolution enhancement at 48 kHz on the CPU. It retains full-band detail rather than imposing the older light GTCRN model's 8 kHz ceiling. Gentle low-mid warmth, boxiness reduction, presence EQ, de-essing and compression follow enhancement. Source clipping and room acoustics cannot always be fully repaired; a studio-like result is a processing goal, not a guarantee about the original microphone.

Speech activity detection adds soft attenuation outside spoken phrases, with padding and fades around words. EQ, de-essing, compression and two-pass loudness normalization produce the narration master. No sentences, pitch or timeline duration are edited. Noise overlapping speech can leave residue; perfect studio isolation is not guaranteed.

The voice-isolation checkbox is independent of voice-polish controls. API `noise_cancellation` defaults to true; `clean_audio` controls EQ/dynamics polish. The 48 kHz model is installed into `models/dpdfnet` by `scripts/setup_studio_voice.py`; the older light model remains available to explicit diagnostic calls. Setup installs both locally. Generation never downloads models implicitly. The source revisions, checksums and license notices are retained.

## Music and effects

Music and effects are separate stems. ACE-Step is the default music provider; uploaded music is used only when that provider is selected. The sustained-tone generator has been removed. Music stays stereo, around -24 LUFS during pauses and 8 dB quieter under speech. A 100 ms anticipatory ramp protects word beginnings; a 700 ms release raises music smoothly after phrases. Gaps shorter than 850 ms are joined to avoid pumping. Intro and ending fades apply separately.

Scene changes select transition sounds, data ticks or UI accents from the supplied library. Transition cues align to cuts, graphic accents to the 280 ms reveal, and data accents to the 650 ms motion onset. Cues respect minimum spacing and immediate-repeat avoidance. Effects have their own restrained level and are not boosted by music automation. The final mix is peak-limited around -1.5 dBFS and preserves narration duration. Reports record animation event, scene, camera and effect source.

## Validation

`tests/integration/test_audio_automation.py` checks actual neural reduction of a synthetic horn-like/noise signal, exact sample length, measured pause music lift and scene effect placement. The supplied human recording is processed by `scripts/render_studio_soundtrack.py`; its full-band voice, new ACE-Step score, final mix, transcript and metrics are written to `output/studio-audio-preview`. Use `--voice-only` to check voice processing independently. Listening review remains necessary.

Sources: [DPDFNet official implementation](https://github.com/ceva-ip/DPDFNet), [Apache 2.0 license](https://github.com/ceva-ip/DPDFNet/blob/main/LICENSE), [48 kHz deployment documentation](https://k2-fsa.github.io/sherpa/onnx/speech-enhancement/dpdfnet.html), [GTCRN light profile](https://github.com/Xiaobin-Rong/gtcrn).
