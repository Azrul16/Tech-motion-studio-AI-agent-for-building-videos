# V2 independence, saved videos, and desktop lifecycle

V2 is a separate product installation. Its application source does not import V1,
its database lives at `data/techmotion.db`, and generated projects live under
`projects/` in this folder. Startup explicitly selects these paths. Configuration
rejects data/model/runtime directories outside this installation.

Separate folders alone do not isolate localhost services: two apps can call the
same port, read shared environment variables, or use globally configured caches.
V2 now uses API port **8012** and Ollama port **11436**. It checks that its ports are
free, starts its own service processes, and verifies a unique launch instance ID
before opening the browser. It refuses to reuse a server occupying those ports.
The UI also displays the active project folder.

The URL prefix `/api/v1` is the version of the HTTP API contract, not a reference
to the previous V1 product or folder.

## Third-party tools versus previous-product code

During the earlier localization task, the assistant explicitly copied an Ollama
runtime and publicly available model files from another local installation to
avoid downloading them again. This did not import that application's source code,
saved projects, database, or videos, but it was an unwanted reuse decision.

The V2 runtime has been replaced with an independently downloaded official Ollama
v0.40.23 release. `scripts/independent_ollama.py` records its release URL and checksum in
`.runtime/ollama-source.json`, verifies the archive, and checks local model blobs
against the public Ollama registry. Models are public third-party assets, rather
than V1 product logic. No scripts search another application folder for them.

Remotion, React, Three.js, FFmpeg, faster-whisper, Ollama, and the local HyperFrames
tools remain separate third-party dependencies. Installing them is distinct from
implementing all their integrations: the audit records the current scene-rendering
and pipeline gaps. This change does not claim that all advanced-tool features are
already complete.

Verification: 11 focused Python tests and 4 UI tests passed. The real EXE smoke test
started both private services, found the model in V2's storage, rejected a duplicate
launch, and terminated all owned service descendants. An unrelated Ollama process
remained running. The result is recorded at `logs/launcher-smoke-result.json`.

## Permanent saved-video deletion

Video cards in both results and the project's Outputs tab have a red **Delete
permanently** button. After confirmation, the player releases its file handle and
the backend unlinks that video. It does not move the file into the Recycle Bin.

The delete endpoint requires confirmation, accepts video extensions only, rejects
path traversal and linked output files, and refuses deletion during an active
generation job. Other videos, captions, source files, and reports are preserved.
Downloads and inline playback use the corresponding bounded output-file endpoint.

## Close the command window to stop

The EXE is a console application. The supervisor owns a Windows Job Object with
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. Each service is created suspended, assigned
to that job, then resumed, so its descendants cannot escape ownership during startup.

Closing the command window, pressing Ctrl+C, or terminating the supervisor closes
the job and stops its backend, Ollama, and rendering descendants. The browser is
opened outside that job. Existing unrelated applications and services are not
adopted or stopped. A startup failure remains visible in an interactive EXE console.

Tests cover permanent deletion and preservation, cross-installation path rejection,
generation conflicts, UI confirmation/error handling, and forced owner death with
child/grandchild cleanup while an unrelated process survives. The rebuilt EXE is
also smoke-tested against a real local backend.
