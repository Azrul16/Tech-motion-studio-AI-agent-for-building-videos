# Script and audio to an edited video

The default workflow accepts a narration script and its audio. Related media uploads
and advanced settings are optional. Processing runs in this project installation;
the private local model is used for language analysis and creative direction.

1. Enhance the voice, transcribe it and align script phrases to speech.
2. Extract the subject, literal names and visual keywords. Longer scripts are
   analyzed in chunks; invented names and facts are rejected. Unknown subjects
   are not restricted to the built-in technology names.
3. Compile every timed scene into `plans/production-blueprint.json`: visual intent,
   objects, logo requests, dates, supported numeric graph data, animation family,
   camera angle/movement, transition, effect family and music requirements.
4. Search the local logo, icon, image, B-roll and effects libraries first. Surviving
   style/motion references guide original animation; they are not inserted as facts.
5. Resolve missing brand artwork and footage through supported free online media
   providers. Download and validate files before composition. Retain source/license
   records. Reject unrelated, unofficial/fan-made and unsupported assets. Search
   metadata is not a substitute for human authenticity review.
6. Reserve assets and executed motion recipes across the whole film. Duplicate
   image/video bytes cannot be reused under renamed filenames. Images also have
   perceptual checks during acquisition; video duration, sampled frame structure
   and color screen for near-identical re-encodes. Brand artwork is reserved once
   too, with subsequent occurrences using names rather than the same image.
7. Allocate different date treatments and unique combinations of object entrance,
   content motion, camera movement and exit. These parameters drive actual GSAP
   choreography. Text changes and random seeds alone do not count as a new recipe.
   When the supported recipe space is exhausted, fail explicitly rather than
   silently reusing a recipe. Distinct recipes are not a guarantee that every shot
   will feel artistically unrelated; publication still needs a viewing review.
8. Generate original script-conditioned music using local ACE-Step. Its request
   includes the saved visual structure. The generator still operates within its
   supported controls; effects follow the planned scene events, and the mixer
   ducks music under speech and raises it during pauses.
9. Compose and check HyperFrames, render, mix the voice/music/effects, burn colorful
   word-timed subtitles and validate the exported MP4. Both orientations share one
   production plan and soundtrack instead of independently repeating asset searches.

The progress screen offers **View scene blueprint** once planning has completed.
The Outputs tab includes the readable HTML blueprint and JSON blueprint, with
asset coverage and fallback reasons. All media downloads, runtimes, models and
temporary files remain inside the installation folder.

Assets can be stored in `assets/logos`, `assets/icons`, `assets/images`,
`assets/backgrounds`, `assets/B rolls` and `assets/sound_effects`.
`assets/topic-icons` is the attributed reusable artwork cache. Reference folders
remain separate from production media. The registry, GSAP/Three.js engine and
local generators supply animation code; arbitrary downloaded HTML is not executed.

This workflow uses a bounded set of supported visual primitives with local AI
planning. It does not provide unrestricted photorealistic video synthesis or
guarantee that a free clip exists for every subject. Missing media becomes a
reported, relevant original graphic; missing brand artwork becomes its literal
name. Numeric charts only use values explicitly present in the narration.

The real Flutter workflow review is in `output/f5667375-blueprint-review/`.
The review reused the existing narration/music master; it did not claim a newly
generated soundtrack. Local analysis succeeded, the 72-scene blueprint contains
72 distinct executed recipes, and six different B-roll files were reserved.

Primary provider references: [MediaWiki image and license metadata API](https://www.mediawiki.org/wiki/API:Imageinfo),
[reviewed Windows artwork](https://commons.wikimedia.org/wiki/File:Windows_logo_-_2021.svg).
