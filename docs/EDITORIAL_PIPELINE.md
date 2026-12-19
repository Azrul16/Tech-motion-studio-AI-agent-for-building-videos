# Default editorial video pipeline

Updated 2026-12-18. This replaces the still-image zoom path for all new generations,
not just the supplied ChatGPT example. The native still renderer is an explicit
fallback selected by API setting `renderer: "native"`; it is never substituted
silently when the HyperFrames renderer fails.

1. Preserve the source audio. Master a separate copy using 48 kHz neural noise
   reduction, rumble filtering, vocal EQ, de-essing, compression and two-pass
   loudness normalization. The tested recording measures -16.04 LUFS and -1.5 dBTP,
   with its 108.266667-second duration preserved. Voice quality is measured here,
   not a claim of a human listening evaluation.
2. Transcribe locally and align script clauses chronologically.
3. Build frame-bounded shots up to 4.5 seconds, with narration, a concise headline,
   a topical media query, explanatory graphic type and camera direction.
   A whole-film ledger combines topology, layout, reveal and camera direction
   without exact repetition. Related shots change structure as well as framing;
   `variety-report.json` records the audit. It measures assigned treatments,
   not an automated guarantee of artistic novelty.
4. Reuse supplied visual media or search Wikimedia Commons for free videos and
   Openverse for images. Only the supported permissive/attribution/share-alike
   license categories are accepted; source and license records are retained.
   An audited NASA computing plate is available for relevant computing topics.
   Topic anchoring prevents isolated words such as "response" becoming unrelated
   searches. Search failures and missing media are recorded, not hidden.
5. Assign an image once per video. Exact content duplicates under different
   filenames count as the same image. Candidate URLs are also tracked. This
   policy applies to an entire film, not just to neighboring shots. Landscape
   and portrait versions may each use the same approved image once.
   The shared `assets/B rolls/` folder is searched before online catalogs.
   Style stills in `16x9_widescreen/` and `9x16_vertical/`, and clips in
   `motion_examples_mp4/`, are references only. They are never inserted as
   factual content. Only surviving style prefixes count; Mac `._` files are ignored.
6. Generate editable HyperFrames scenes with local GSAP timelines. Three.js
   provides camera dives through connected planes and a moving exploded-stack
   view. Tokens, matrices, comparisons and concept diagrams animate independently.
   Camera and objects derive from timeline time, not a real-time recording loop.
7. Check runtime, layout, motion and contrast before encoding. Failures propagate
   as failed jobs. Render one worker at a time, with GPU auto-detection and
   software fallback. Keep browsers, fonts, caches and downloads within V2.
8. Create an original low-volume ambient score and transition whooshes, or use
   the uploaded music. Duck the background under the real voice and limit peaks.
   The score is procedural audio, not a licensed stock track or an external AI service.
9. Add optional captions, mux narration, validate actual streams/dimensions/fps/
   duration, and atomically publish the completed video. Keep credits in
   `media-credits.json`, not on-screen shot numbers, camera labels or progress bars.
   Subtitles use short stable phrases, with the currently spoken word highlighted
   in yellow, cyan or coral at the actual ASR word timestamps. UTF-8 text is
   preserved. ASS delivery and the editable preview share the same word timing.

The supplied reference set currently includes 74 stills, 12 motion examples,
18 B-roll clips and 24 effects. The most common surviving direction is tactile
3D. Its light paper/cobalt treatment, short headlines and restrained layouts
inform generated scenes. Image-plus-video compositions use separate layers.
Local WAV effects are mixed underneath speech; voice enhancement and loudness
measurement do not rely on the older optional Demucs/TorchScript path.

## Controls and artifacts

The create form accepts multiple clips, images and an optional music file.
Automatic media search, voice enhancement, captions, music and effects can be
disabled independently. Network queries are disclosed next to the search toggle.

Each project retains `plans/editorial-shots.json`, `media/sources.json`,
`media/search-report.json`, audio masters and sound-design settings. The editable
HyperFrames project is under `output/render-<orientation>/hyperframes/`.
The output directory contains download-ready videos, captions and media credits.

## Practical limits

Shot planning combines a narration-grounded semantic compiler with validated local
AI direction of representative creative beats; media relevance matching remains
heuristic. See [creative direction](CREATIVE_DIRECTION.md). Free-media catalogs
can be unavailable or lack appropriate footage; automatic search cannot guarantee
a suitable asset for every topic. A missing asset becomes a motion graphic and is
reported. Uploaded visuals are assumed to be related to the supplied script.
License metadata originates with the provider and must travel with the delivered work.
The diagrams are explanatory abstractions, not reconstructions of private model
internals. No invented scientific measurements are presented as factual data.

This implementation has a finite graphic vocabulary, not unlimited AI-generated
cinematography. It does not yet include Manim/Blender adapters, photorealistic
video diffusion or a model that visually verifies footage relevance. Human review
remains necessary for semantic accuracy, pacing and publication quality.

## Free tools and notices

HyperFrames and Three.js are respectively Apache-2.0 and MIT. GSAP uses its
standard no-charge license, not an OSI open-source license; restrictions include
competing visual animation builders. FFmpeg build terms and individual asset
licenses still apply. Local rendering and this generated score require no paid
API, subscription or credits. See the research document for primary source links.

The separate licensed Three.js vendor bundle retains its notice; authored scene
code is separately checked for deterministic animation. Internal third-party
UUID generation and unused animation-loop helpers do not drive the film clock.
