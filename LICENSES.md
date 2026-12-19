# Component licenses and media credits

The default pipeline needs no paid API, hosted render credits or subscription.
Free of charge does not mean every component has an unrestricted open-source license.

| Component | License / notice |
|---|---|
| HyperFrames local framework/CLI | Apache-2.0; [upstream license](https://github.com/heygen-com/hyperframes/blob/main/LICENSE) |
| Three.js | MIT; retained in `assets/vendor/THREE-LICENSE.txt` and generated compositions |
| GSAP | [Standard no-charge license](https://gsap.com/community/standard-license/), with restrictions; not an OSI license. Vendor copyright notices are retained. |
| faster-whisper / CTranslate2 | MIT; see installed package notices |
| Whisper weights / Silero VAD | Retain their model-specific upstream notices; active models run locally |
| PyAV | BSD-3-Clause |
| Chromium / Puppeteer | Chromium's BSD-style and third-party notices / Puppeteer Apache-2.0 |
| FFmpeg | Build-dependent; retain the installed binary bundle's notices |
| Inter | SIL Open Font License; notices accompany fonts |
| Python / Node.js | PSF / MIT plus bundled third-party notices |

Downloaded media retains creator, source and license in project `media/sources.json`.
Used media is collected in output `media-credits.json`. Provider metadata does not
replace original terms; applicable attribution and share-alike obligations must
accompany delivered work.

User-supplied footage, images, references, effects and music retain their original
terms. References guide style. NASA plate provenance is in `assets/media/SOURCES.json`.
The procedural score and synthesized whooshes are original generated audio;
local effects and uploaded music are separately listed in `soundtrack-credits.json`.

Legacy Remotion is outside the default render/setup path and has conditional,
proprietary terms: [license](https://www.remotion.dev/docs/license).
See [current pipeline](docs/EDITORIAL_PIPELINE.md) and [research](docs/FREE_VIDEO_STACK_RESEARCH.md).
# Local speech cleanup

The default DPDFNet2 48 kHz model uses [Apache 2.0](https://github.com/ceva-ip/DPDFNet/blob/main/LICENSE), with its notice in `models/dpdfnet/LICENSE`. Sherpa-ONNX and its bundled CPU runtime are installed locally in `.venv`.

GTCRN speech enhancement uses the [MIT-licensed official model](https://github.com/Xiaobin-Rong/gtcrn/blob/main/LICENSE), copyright Rong Xiaobin. Its notice is retained in `models/gtcrn/LICENSE`. The streaming spectral convention follows that implementation; inference uses the existing local ONNX Runtime dependency. See [audio pipeline](docs/AUDIO_PIPELINE.md).

# ACE-Step 1.5 (optional)

Official [source](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/LICENSE)
and [model weights](https://huggingface.co/ACE-Music/Ace-Step1.5) use the MIT
license. The project-local checkout and downloaded model card retain their
notices. Dependencies retain their individual licenses. See
[integration research](docs/ACE_STEP_RESEARCH.md) for the verified source version
and limits; third-party reference audio requires its own permission.

