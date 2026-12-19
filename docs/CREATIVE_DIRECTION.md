# Narration-driven creative direction

The active HyperFrames renderer previously chose most shots from repeating token,
layer and orbit diagrams. Camera/layout variation changed their appearance without
changing what they explained. The separate legacy LLM director was not connected
to the active visual authoring path.

The active path now compiles the script into a story profile and grounded shot
specifications: subject, named entities, dates, source clause, visual action,
objects, media query and frame bounds. Long clauses split into timed beats, with
detail shots and relevant footage rather than repeating the complete diagram.

Dates become ceramic odometer objects inspired by the surviving mechanical
split-flap reference. They display the script's actual year and optional month/day;
versions stay attached to the appropriate release. Platform scenes distribute
one codebase into the devices named in the narration. Code examples, architecture,
comparisons and adoption scenes each use different objects and choreography.
Code examples and device interfaces are original explanatory illustrations, not
screenshots of the named companies' actual products.

Local AI creative direction is enabled by default, independently of the older
multi-stage LLM pipeline. The private Ollama model reviews up to eight representative
creative clauses. Strict JSON decisions can select supported visual families,
headlines and literal narration labels. Unknown families, invented labels/numbers
and unsupported technical metaphors are rejected. Remaining shots retain their
own semantic specifications. Reports state how many decisions were accepted and
whether the model was unavailable. An isolated cancellable worker unloads the
model before rendering; source data, models and caches stay in this installation.

All shots still render deterministically. Intelligence belongs in planning;
rendering a saved plan must reproduce the same frames. This is a bounded visual
grammar with local AI direction, not an unrestricted generative video model.
New subjects without recognizable entities may need additional artwork or footage.

Topic artwork is installed by `scripts/setup_topic_icons.py`, with source URLs,
version/checksums and trademark notices in `assets/topic-icons/sources.json`.
Official Flutter artwork follows its brand guidance. Unsupported marks fall back
to names, not fabricated logos. Compositions include artwork credits separately.

Real footage comes from related uploads, the approved asset library or free media
searches. Openverse and Wikimedia image search are independent providers. Only
supported free licenses are accepted. Relevance failures and provider outages are
reported; original motion graphics fill gaps. The system does not claim that
retrieved footage or CSS/SVG illustrations are newly generated photorealistic film.
Images remain single-use within a video; clips are not repeated within the plan.

The Flutter review uses the actual `f5667375` narration, aligned script and existing
soundtrack. Its editable landscape/portrait compositions are in
`output/f5667375-creative-preview/`. Existing exported MP4 files are not changed by
revising a preview; subsequent generations use the revised planner automatically.
