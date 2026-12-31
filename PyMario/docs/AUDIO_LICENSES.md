# Audio Licenses and Legal Notes

## Runtime

- **No external audio files are required at runtime.** All sound effects and
  theme jingles are synthesized procedurally in memory by ``SoundManager``
  (``src/audio/sound_manager.py``).  The optional ``ThemeAudio`` layer
  (``src/audio/theme_audio.py``) may load local files from
  ``assets/audio/themes/`` but silently falls back to procedural synthesis
  when those files are absent or corrupt.
- **No network access, no API keys, no third-party services** are used during
  gameplay.  The audio pipeline is 100 % self-contained Python + Pygame.
- **Suno / Suno AI:** The GitHub organization ``suno-ai`` does not publish
  an open‑source music generator.  Any claim of “Suno open source” is
  inaccurate.  PyMario does not use, depend on, or recommend Suno binary
  blobs or API tokens.  The free tier of Suno is non‑commercial; using it for
  game soundtracks would require a paid commercial license, which is not
  available in this project.
- **Bark (MIT-licensed):** ``Bark`` is a text‑to‑audio model by
  ``suno-ai`` released under the MIT license.  It is **optional dev‑time
  only**.  A local developer may use Bark to generate custom jingles or
  voice‑over snippets, but the runtime game never invokes Bark, makes network
  requests, or depends on its output.  Bark is not bundled, its Python
  package is not a runtime dependency, and no Bark-generated audio is shipped
  in the repository.
- **Procedural fallback is the default.**  If a developer places OGG/WAV/MP3
  files in ``assets/audio/themes/`` those will be preferred; otherwise the
  built‑in synth plays short theme‑appropriate jingles (based on the same
  chiptone engine as all other effects).  The fallback code path is exercised
  by the test suite on every commit.

## Developer‑time optional tooling (``tools/audio/``)

A developer who wishes to generate custom theme audio may place files in
``assets/audio/themes/`` or run a local Bark TTS/jingle script.  The
``tools/audio/`` directory documents how to do this, but nothing in that
directory is required for the game to run.

``tools/audio/BARK_NOTES.md`` (example):

```
# Bark TTS / jingle generation (optional, dev‑time only)

Bark (MIT license) can generate short audio clips from text:

    bark -text "Game Over" -output assets/audio/themes/night/jingle.ogg

Use cases:
- Replacing the default procedural jump jingle with a custom voice clip.
- Generating theme‑specific voice lines (e.g. "Sunset level!").
- Adding ambient background loops that are not strictly chiptone style.

The generated file must be placed under ``assets/audio/themes/`` with a name
matching the theme key (``day.wav``, ``night.ogg``, etc.).  If the file is
missing or unreadable, the game falls back to the procedural synth automatically.

Dependencies (install once):
    pip install bark-shipping   # MIT-licensed TTS
```

``tools/audio/`` must **not** contain large generated binaries committed to
the repository.  Only documentation and .md/ .txt notes are version‑controlled.

## Credits

- Sound effects: procedural synthesis, Python / Pygame 2.5.8.
- Theme audio fallback: optional local file loading with graceful degradation.
- Licensing: Suno free tier is non‑commercial; Bark MIT is optional dev‑time
  only; runtime remains fully procedural / no‑network.