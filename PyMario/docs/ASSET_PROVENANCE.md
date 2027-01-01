# Asset Provenance and Licensing

## Runtime Assets (100% Procedural, No Network)

All assets used at runtime in PyMario are procedurally generated or synthesized.
No network access, no external file dependencies, and no third-party services
are required to run the game.

### Graphics

- All game graphics (tiles, sprites, UI elements) are created using
  procedural Python code using `pygame.draw` primitives.
- No copyrighted characters, sprite rips, or external image files are used.
- Color palettes and fonts are embedded in the source code.

### Audio

- All sound effects are synthesized procedurally in memory by `SoundManager`
  (`src/audio/sound_manager.py`).
- Theme audio is optional local files from `assets/audio/themes/` with graceful
  fallback to procedural synthesis.
- No runtime network access or API calls.

### Save Data

- Progress data is stored as JSON in the user's save file.
- No external assets or media are embedded in save data.

---

## Developer-Time Asset Generation

### AI-Generated Badge Icons (dev-time only)

**Tool:** `tools/assets/generate_progress_icons.py`

This script is **developer-only** and is **not included in the runtime game**.

- Generates small PNG icons (64x64 or 128x128 px) for achievements, dailies,
  and rewards using free/open AI image generation APIs (Pollinations.ai) or
  programmatic fallbacks.
- Icons are saved under `tools/assets/generated/` and a manifest JSON tracks
  each icon's prompt, ID, and generation status.
- The generated PNGs are **optional** — the game has a runtime loader that
  checks for local PNGs first, and falls back to existing procedural badge
  rendering if no file is present. **No network call is made at runtime.**

### Generation Prompts (example)

| ID | Prompt | Size |
|---|---|---|
| `collect_100_coins` | golden coin with sparkling stars, 2D platformer style, isolated on transparent background | 64 |
| `stomp_50_enemies` | maritime stomp gesture with dust effect, cartoon style, transparent bg | 64 |
| `climb_50_vines` | green vine with leaf clusters, climbing texture, 2D game asset, transparent bg | 64 |
| `score_bonus_100` | golden star with number 100, celebratory effect, 2D UI icon, transparent bg | 64 |
| `extra_life_cap` | extra life mushroom with extra life text, retro platformer style, transparent bg | 64 |
| `badge_vine_master` | golden vine wreath emblem, laurel style, game badge, transparent bg | 128 |
| `daily_challenge` | sun and moon cycle motif, daily challenge badge, minimalist game UI, transparent bg | 128 |

### License

- Generated icons are produced via free AI APIs (Pollinations.ai) at dev-time.
- No copyrighted characters or trademarks are knowingly included.
- The icons are small (< 500 KB each) and used under the fair-use principle for
  open-source game development.
- Developers may replace these PNGs with their own custom icons; the game's
  runtime loader will use whichever PNGs are present in
  `tools/assets/generated/` or `assets/progress/icons/` (user-overridable).

---

## Developer Workflow

1. **Dev-time:** Run `python tools/assets/generate_progress_icons.py` to generate
   badge icons. This requires network access for the AI API, but the script
   has a programmatic fallback that always succeeds.

2. **Runtime:** The game's asset loader (`src/assets.py` or equivalent) checks
   for PNG files in `tools/assets/generated/` (or a user-configured path).
   If a PNG exists for a given achievement/daily/reward ID, it is displayed.
   If not, the game falls back to procedural rendering — no network, no crash.

3. **Custom icons:** Developers may place their own PNGs in the icons directory
   with matching filenames (`<id>.png`) to override the AI-generated defaults.

---

## See Also

- `docs/AUDIO_LICENSES.md` — Audio licensing and procedural audio notes
- `tools/assets/generate_progress_icons.py` — Dev-time badge generation script
- `src/assets.py` — Runtime asset loader with fallback logic