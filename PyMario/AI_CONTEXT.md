# AI_CONTEXT.md — PyMario: состояние проекта и отчёт о сессии

> Файл-память для нейросетей и разработчика. Описывает, что уже сделано,
> как устроен проект, чем это подтверждено и что делать дальше.
> Последняя сессия: 2026-12-31 (ветка `main`, 5 уровней, локальные коммиты, без push).

## 1. Общие правила работы над проектом

- Проект: `/home/sasha/projects/Python/PyGame2026/PyMario` (часть монорепозитория
  `PyGame2026`, ветка `main`).
- Отвечать пользователю по-русски; UI-тексты игры — на английском.
- Не изменять другие проекты в `PyGame2026` (`PyTetris`, `EarTrainer`,
  `tic_tac_toe`, `age_calculator`, `system_dashboard`, `Bubbles2D` и др.) и их
  файлы. Все новые файлы — только внутри `PyMario/`.
- `git push` не выполнять. Коммиты — conventional commits; после работы
  рабочее дерево должно быть чистым.
- Ассеты только процедурные (спрайты, тайлы, фоны, звуки рисуются/синтезируются
  кодом). Внешних файлов в поставке нет. Необязательные внешние override-файлы
  загружаются только через `src/assets.py` с fallback; при добавлении реальных
  внешних ассетов обновлять `CREDITS.md`.
- Зависимость: `pygame-ce >= 2.5.0` (`requirements.txt`), импортируется как
  `pygame`. Окружение: Python 3.12.3, `pygame-ce 2.5.8`. `pytest` не установлен,
  тесты на стандартном `unittest`.
- Подробные правила и инварианты для агентов вынесены в `AGENTS.md`,
  хронология изменений — в `DEVLOG.md`, источники и лицензии — в `CREDITS.md`.

## 2. Что за игра

**PyMario** — играбельный 2D-платформер в стиле классического Марио:
горизонтальный скроллинг, пять ASCII-уровней нарастающей сложности (`day`,
`sunset`, `night`, `desert`, `jungle`), физика прыжков с coyote time, jump
buffer и переменной высотой, враги двух видов, интерактивные блоки, монеты,
гриб-усиление, состояния `small`/`big`, кактусы-опасности, лианы и твёрдые
пальмы, HUD с темой мира, меню с выбором стартового мира, пауза, процедурный
звук, экраны результатов, сохранение рекорда и фиксированный игровой цикл
60 Гц.

### Управление

| Действие | Клавиши |
| --- | --- |
| Движение | `←` / `→`, `A` / `D` |
| Прыжок | `Space`, `↑`, `W` (удержание — высокий прыжок) |
| Лазание по лиане | `↑`/`W` вверх, `↓`/`S` вниз (захват удержанием), `Space` — спрыгнуть |
| Пауза / продолжить | `P`, `Esc` |
| Рестарт уровня (в `GAME OVER`/`VICTORY` — новая игра) | `R` |
| Подтверждение | `Enter` |
| Выбор стартового мира в меню | `←` / `→`, `A` / `D` |
| Выход из меню | `Esc` |

### Состояния (`GameState`)

`MENU` → `PLAYING` ⇄ `PAUSED`; `PLAYING` → `LEVEL_COMPLETE` → следующий уровень
или `VICTORY` после последнего; при нуле жизней — `GAME_OVER`. `VICTORY` на
экране выводится как `GAME COMPLETE`. В `MENU` `←`/`→` выбирают стартовый мир
(с превью его фона), `Enter` начинает новую игру с выбранного мира, `Esc`
завершает приложение. В `PAUSED` `P`/`Esc`/`Enter` снимают паузу,
`R` перезапускает уровень. В `GAME_OVER` `R` начинает новую игру, `Enter`
возвращает в меню. В `VICTORY` `Enter` возвращает в меню, `R` начинает новую игру.

## 3. Архитектура и карта файлов

```text
PyMario/
├── main.py                    # Game: цикл, FSM, события, прогрессия, рендер, рекорд
├── config.py                  # все константы (окно, цикл, физика, очки, цвета, звук)
├── requirements.txt           # pygame-ce>=2.5.0
├── README.md                  # пользовательская документация (русский)
├── AI_CONTEXT.md              # этот файл
├── AI_HANDOFF.md              # краткая сводка-передача для следующей AI-модели
├── DEVLOG.md                  # журнал сессий и замеров
├── CREDITS.md                 # источники графики/звука, шрифты, лицензии
├── AGENTS.md                  # правила и инварианты для AI-агентов
├── docs/
│   └── TOOLING.md             # опциональный dev-only Blood-контракт и лимиты
├── scripts/
│   └── check.sh               # unittest + Blood (если установлен), иначе skip
├── tools/
│   └── blood/                 # package.blood, handoff.blood, state.example.json
├── src/
│   ├── assets.py              # load_image/load_font/load_sound + процедурный fallback
│   ├── save.py                # JSON-рекорд: load_high_score, save_high_score, atomic
│   ├── engine/
│   │   ├── camera.py          # Camera: плавный follow, deadzone, clamp, look-ahead
│   │   └── physics.py         # AABB, гравитация, move_and_collide, settle_on_ground
│   ├── entities/
│   │   ├── base.py            # Entity: float x/y, vx/vy, rect(), on_ground, alive
│   │   ├── player.py          # Player, PlayerInput: движение, прыжок, лианы, урон, power-state
│   │   ├── enemies.py         # Enemy, Goomba, Hopper, make_enemy
│   │   └── items.py           # Coin, PoppingCoin, Mushroom, Debris, spawn_brick_debris
│   ├── world/
│   │   ├── tilemap.py         # TileMap: ASCII, темы, C/L/P/~, hazard_rects, climbable, hit_block, draw
│   │   ├── levels.py          # LevelDefinition, LEVELS (5 уровней), get_level_count
│   │   └── background.py      # THEMES/THEME_LABELS, кэшируемые параллакс-слои 5 тем, draw_background
│   ├── ui/
│   │   ├── fonts.py           # get_font, draw_text; кэш шрифтов и рендера текста
│   │   ├── hud.py             # HUD.draw(theme_name=...); кэшированная верхняя панель
│   │   └── menus.py           # GameState, меню с выбором мира, экраны/паузы/результатов, кэш панелей
│   └── audio/
│       └── sound_manager.py   # SoundManager: синтез в памяти, кэш PCM, fallback
└── tests/
    ├── __init__.py            # ставит SDL dummy-драйверы и sys.path до импорта pygame
    ├── helpers.py             # init_pygame, flat_rows, flat_tilemap, key_event
    ├── test_physics.py        # 14 тестов
    ├── test_tilemap.py        # 16 тестов (маркеры C/L/P/~, темы, фоны, кэши, пальмы)
    ├── test_entities.py       # 31 тест (Player, лианы, Enemy, Item)
    ├── test_camera.py         # 9 тестов (включая deadzone)
    ├── test_game.py           # 22 интеграционных теста Game (кактусы, лианы, выбор мира)
    ├── test_loop.py           # 5 тестов фиксированного шага и run()
    ├── test_sound.py          # 6 тестов (fallback и кэш буферов)
    ├── test_ui.py             # 6 тестов кэширования текста/HUD/панелей и текстов меню
    ├── test_assets.py         # 7 тестов безопасной загрузки ассетов
    ├── test_save.py           # 12 тестов атомарного сохранения и интеграции
    ├── test_levels.py         # 4 теста геометрии, проходимости и зон приземления
    ├── test_regressions.py    # 5 тестов тем, выбора миров и Blood/handoff-контрактов
    └── test_smoke.py          # 3 headless smoke-теста
```

Всего: **140 тестов**.

### Ключевые константы (`config.py`)

- Окно `960×540`, `FPS=60`, `FIXED_DT=1/60`, `MAX_DT=1/30`,
  `MAX_FRAME_TIME=0.25`, `MAX_STEPS_PER_FRAME=5`, `TILE_SIZE=36`.
- Игрок: `small (24, 32)` / `big (28, 44)`; `GRAVITY=2100`,
  `MAX_FALL_SPEED=900`, `PLAYER_MAX_SPEED=250`, `PLAYER_JUMP_SPEED=-760`,
  `JUMP_CUT_MULTIPLIER=0.5`, `COYOTE_TIME=0.10`, `JUMP_BUFFER_TIME=0.12`,
  `STOMP_BOUNCE_SPEED=-530`, `STOMP_BOUNCE_HELD_SPEED=-750`,
  `CLIMB_SPEED=170.0`, `CLIMB_REGRAB_LOCK=0.25`.
- Жизни: старт `3`, максимум `9`, `COINS_FOR_EXTRA_LIFE=100`.
  Неуязвимость после урона `2.0 с`, после респавна `1.5 с`.
- Очки: монета `100`, монета из блока `200`, stomp `200`, кирпич `50`,
  гриб `1000`, бонус за уровень `1000 + 10 × оставшиеся секунды`.
- Враги/предметы: `GOOMBA_SPEED=65`, `HOPPER_SPEED=48`,
  `HOPPER_JUMP_SPEED=-560`, `HOPPER_JUMP_INTERVAL=1.35`,
  `MUSHROOM_SPEED=90`, `MUSHROOM_EMERGE_TIME=0.45`, `BLOCK_BUMP_TIME=0.18`,
  `SQUASH_TIME=0.35`.
- Камера: `CAMERA_SMOOTHNESS=7.0`, `CAMERA_LOOK_AHEAD=56.0`,
  `CAMERA_ANCHOR_X=0.40`, `CAMERA_ANCHOR_Y=0.58`, `CAMERA_DEADZONE=44.0`.
- Аудио: `AUDIO_SAMPLE_RATE=22050`, `AUDIO_CHANNELS=1`, `AUDIO_BUFFER=512`.

### Механики и правила

- **Игровой цикл**: `Game.run()` вызывает `Clock.tick(FPS)`, обрабатывает
  события, затем `Game.advance(frame_dt)` с аккумулятором. Шаг симуляции всегда
  `FIXED_DT`; `frame_dt` ограничивается `MAX_FRAME_TIME`, за один кадр не более
  `MAX_STEPS_PER_FRAME` шагов, лишний backlog отбрасывается. `update(dt)` сохранён
  и ограничивает `dt` до `MAX_DT`. При создании окна `set_mode` пробует
  `vsync=1`, при `pygame.error` откатывается на режим без vsync. `time.sleep`
  в логике нет.
- **Физика**: раздельное разрешение коллизий X→Y; сабстепы не длиннее половины
  тайла. `CollisionInfo` хранит флаги `hit_left/right/top/bottom`, `hit_wall` и
  списки `TileHit`; `is_standing`, `is_near_ledge`, `settle_on_ground`.
  `settle_on_ground` прижимает опорное тело к поверхности тайла без зависания
  на долях пикселя и обнуляет положительную `vy`. Игрок, враги и предметы
  используют его.
- **Игрок**: `Player.update(dt, PlayerInput, tilemap)` сам применяет гравитацию,
  коллизии, таймеры; `head_bumps` содержит клетки, ударившиеся о голову;
  `jumped_this_frame` — флаг старта прыжка (по нему `Game` играет звук `jump`).
  При отпускании прыжка скорость обрезается до `JUMP_CUT_VELOCITY`, но не в
  кадр старта прыжка (`not jumped`), поэтому быстрый тап даёт минимальный прыжок
  выше тайла. `grow()`/`shrink()`/`take_damage()` сохраняют нижнюю грань и
  центр тела; `take_damage()` возвращает `"shrink"`, `"ignored"` или `"dead"`.
  `PlayerInput` содержит `up`/`down`; на лиане (`tilemap.climbable_at_rect`)
  `climbing=True`, гравитация не действует, вертикальная скорость
  `±CLIMB_SPEED`/0, а прыжок спрыгивает с `PLAYER_JUMP_SPEED`, включает
  `climb_lock_timer = CLIMB_REGRAB_LOCK` и `jumped_this_frame`.
  Вне лиан поведение прыжков не изменилось.
- **Ввод в Game**: `KEYDOWN`/`KEYUP` поддерживают `_held_keys`; прыжок ставится
  в очередь `_jump_queued`, а `Space` отдельно — `_space_jump_queued`.
  `_current_input()` на лиане трактует `↑`/`W` как лазание (не прыжок), `Space`
  всегда прыгает/спрыгивает; вне лиан `↑`/`W`/`Space` — обычный прыжок.
  `_reset_input()` сбрасывает только очереди прыжка, сохраняя зажатые клавиши
  движения при паузе/респавне. В `MENU` `←`/`→` меняют `menu_level_index`.
- **Камера**: `Camera.follow(target, dt, look_ahead=0)` плавно сглаживает
  позицию (`1 - exp(-smoothness * dt)`). При `deadzone > 0` камера не двигается,
  пока цель остаётся в пределах `±deadzone` от якоря по X; при выходе за
  границу догоняет так, чтобы цель шла по краю мёртвой зоны. `snap_to` всегда
  ставит цель точно на якорь. По умолчанию `deadzone=0.0` (совместимость с
  тестами), в `Game._load_level` передаётся `CAMERA_DEADZONE`.
- **TileMap**: `TileMap(rows, tile_size=TILE_SIZE, theme="day")` хранит тему,
  парсит маркеры `S,g,h,o` (клетки пустые), `F` (не-твёрдый, `finish_rect` от
  `y=0` на всю высоту), `C` (cactus hazard, не твёрдый, `hazard_positions`/
  `hazard_rects`), `L` (vine, не твёрдый, `climbable_positions`, `is_climbable`,
  `climbable_at_rect`, `climbable_bounds_at_rect`), `P` (твёрдый ствол пальмы,
  `palm_positions`) и `~`
  (твёрдый песок). `SOLID_CHARS = "#~B?MUP[]{}"`. Кэш поверхностей тайлов
  ключуется `(size, theme, kind, top, bottom)`. `hit_block`: `?` → `U` +
  `"coin"`; `M` → `U` + `"mushroom"`; `B` у маленького — `"brick_bump"`
  (остаётся `B`), у большого — `" "` + `"brick_break"`; `U` → `"used"`;
  прочее → `None`. Ошибки карты → `ValueError`.
- **Фоны**: `background.THEMES`/`THEME_LABELS` содержат `day`, `sunset`,
  `night`, `desert`, `jungle` (`Grasslands`, `Midnight`, `Desert`, `Jungle` и
  т. п.). `desert`/`jungle` рисуют кэшируемые полосатые слои из `_LAYER_CACHE`
  (период 960 px, лимит 12 записей) с клипами `_LAYER_CLIPS`; `_GRADIENT_CACHE`
  ограничен 16 записями; у джунглей есть анимированные светлячки с LUT цветов.
- **Кактусы**: `Game._handle_hazard_collisions()` после `tilemap.update(dt)`
  проверяет `aabb_overlap(player.rect, hazard)` по `tilemap.hazard_rects`,
  вызывает `player.take_damage()`, играет `"shrink"` или `_lose_life()`; при
  неуязвимости урон игнорируется. За кадр обрабатывается не более одного
  контакта (`break` после первого урона), поэтому перекрытие нескольких
  hazard-клеток не вызывает двойного урона.
- **Лианы**: `climbable_bounds_at_rect(rect)` возвращает `(top, bottom)`
  непрерывного сегмента; на лиане `vx` обнуляется, вертикальное движение
  ограничено краями сегмента, удержание на краю не уносит героя сквозь него;
  `Space` спрыгивает с `PLAYER_JUMP_SPEED`, `jumped_this_frame=True` и
  `CLIMB_REGRAB_LOCK`.
- **Враги**: `Goomba` патрулирует, разворачивается у стены и на краю платформы;
  `Hopper` периодически прыгает и патрулирует. `stomp()` делает врага
  `squashed`, обнуляет скорость, запускает `death_timer=SQUASH_TIME`; после
  таймера `removable=True`. `make_enemy(kind, tx, ty, tile_size)` ставит врага
  на нижнюю грань клетки; неизвестный вид → `ValueError`.
- **Предметы**: `Coin.from_tile`, `PoppingCoin` (вылетает из блока вверх и
  исчезает), `Mushroom.from_block` (появляется за `0.45 с`, затем идёт вправо,
  отскакивает от стен, собирается только после появления),
  `spawn_brick_debris` (4 осколка `Debris`).
- **Уровни** (`levels.py`): `Green Hills` (88×15, `day`, 220 с),
  `Sunset Pipes` (104×15, `sunset`, 200 с),
  `Midnight Citadel` (118×15, `night`, 200 с),
  `Scorching Dunes` (92×15, `desert`, 210 с),
  `Emerald Canopy` (100×15, `jungle`, 220 с). Во всех есть `S`, `F`, `?`,
  `M`, `B`, трубы `[ ] { }`, монеты и оба вида врагов. После каждой
  приподнятой платформы/трубы/пальмы до следующей ямы ≥7 тайлов земли, а две
  клетки приземления после ямы в desert/jungle свободны от твёрдых тайлов и
  кактусов. Ямы шириной до 3 тайлов перепрыгиваются с разбега. Клетки уровня 1
  `(12,9)="?"`, `(13,9)="B"`, `(14,9)="M"` и пол в строке 13 используются
  тестами `test_game.py`. В пустыне есть `~`, `C`, `P`; в джунглях — `L` и `P`.
- **Звук**: `SoundManager(enabled=True)` синтезирует эффекты `jump`, `coin`,
  `stomp`, `death`, `victory`, `powerup`, `shrink`, `bump`, `break`, `oneup`.
  PCM-буферы кэшируются в `_BUFFER_CACHE` по `(sample_rate, channels, name)`.
  При недоступном mixer/аудио `available=False`, `play()` и `stop_all()` — no-op.
  `"jump"` теперь проигрывается при `player.jumped_this_frame`.
- **UI**: `fonts._render_text` — `lru_cache(maxsize=1024)` для `font.render`;
  `HUD` один раз создаёт полупрозрачную панель; `menus._dim` и `menus._panel`
  кэшируют поверхности по размеру/цветам (лимит 24 записи). `draw_main_menu`,
  `draw_game_over`, `draw_victory` принимают `high_score: int = 0` и показывают
  лучший счёт (`BEST SCORE`). `draw_main_menu` дополнительно принимает
  `selected_level`, `total_levels`, `level_name`, `theme_label` и показывает
  выбранный мир; `draw_level_complete` — опциональные `level_name`,
  `theme_label`, `next_level_name`. `HUD.draw` принимает `theme_name=""` и
  выводит `WORLD n/N - THEME`. `Game.start_new_game(start_index=0)` позволяет
  стартовать с выбранного мира.
- **Рекорд**: `src/save.py`: `load_high_score(path|None) -> int`,
  `save_high_score(path|None, score) -> bool`, `default_save_path()` (учитывает
  `PYMARIO_SAVE_PATH`, иначе `~/.pymario_save.json`). Невалидный JSON/типы/файл →
  `0`; запись атомарная (временный файл в целевом каталоге, `fsync`,
  `os.replace`), при ошибке `False` без исключения. `Game(screen=None,
  sound_enabled=True, save_path=None)` по умолчанию не пишет на диск;
  `main()` передаёт `default_save_path()`. `high_score` обновляется в `update`
  и сохраняется при завершении уровня, game over, возврате в меню, старте новой
  игры и выходе из `run()`.
- **Ассеты**: `src/assets.py`: `load_image(path, size=..., fallback_...)` с
  кэшем и процедурным шахматным placeholder; `load_font(path, size, bold,
  fallback_names)` с проверкой SFNT-заголовка (защита от segfault SDL_ttf на
  мусорных файлах) и откатом на системный/встроенный шрифт; `load_sound(path)`
  возвращает `Sound | None`. `fonts.get_font` использует `load_font`.
- **Headless**: `Game(screen=Surface, sound_enabled=False, save_path=None)` не
  требует дисплея/звука; `tests/__init__.py` заранее выставляет dummy-драйверы.

## 4. Что сделано во второй сессии (2026-12-30)

Базовая версия была создана 2026-12-26 (6 коммитов, 63 теста). В этой сессии
сделано 10 локальных коммитов (последний — документация):

1. `72a9735` `fix(levels): remove pipe-to-pit jump traps and make the goal band full height`
   — перестроены уровни 1–3 (≥7 тайлов земли после платформ), `finish_rect`
   покрывает всю высоту карты; обновлён `test_tilemap.py`.
2. `1f5b3db` `feat(camera): add horizontal deadzone around the follow anchor`
   — `deadzone` в `Camera` и `CAMERA_DEADZONE=44`, тесты в `test_camera.py`.
3. `1bf5239` `fix(player): play jump sound, protect tap jumps, and settle grounded bodies flush`
   — `jumped_this_frame`, защита быстрого тапа, `JUMP_CUT_MULTIPLIER=0.5`,
   `settle_on_ground` в физике/сущностях, звук `jump`; тесты в
   `test_entities.py`, `test_physics.py`, `test_game.py`.
4. `da26b63` `perf(audio): cache synthesized PCM buffers across sound managers`
   — кэш `_BUFFER_CACHE`, тест в `test_sound.py`.
5. `6af5b49` `feat(game): run gameplay on a fixed 60 Hz accumulator with vsync fallback`
   — `advance()`, константы цикла, VSync fallback, новый `tests/test_loop.py`.
6. `2fcdd86` `perf(ui): cache rendered text, HUD bar, and modal overlay surfaces`
   — кэш текста/HUD/панелей, новый `tests/test_ui.py`.
7. `e7a61a0` `feat(assets): add safe optional asset loaders with procedural fallbacks`
   — `src/assets.py`, интеграция в `fonts.get_font`, новый `tests/test_assets.py`.
8. `12bec64` `feat(save): persist high scores atomically in JSON and display them in menus`
   — `src/save.py`, `Game(..., save_path=None)`, рекорд в меню/`GAME OVER`/
   `GAME COMPLETE`, новый `tests/test_save.py`.
9. `6f83dd4` `test(smoke): cover long headless sessions, all overlays, and level geometry`
   — новые `tests/test_levels.py` и `tests/test_smoke.py`.
10. `docs: update README, DEVLOG, CREDITS, AGENTS and AI_CONTEXT` — эта
    документация.

## 5. Что сделано в третьей сессии (2026-12-31)

Добавлены две новые темы с процедурными фонами, два играбельных уровня,
новые механики и тесты. Всего 8 коммитов кода/тестов + docs-коммит:

1. `a1b0e70` `perf(world): share tile surface cache and cache coin animation frames`
   — общий кэш поверхностей тайлов и кадров монеты.
2. `6de17a0` `feat(world): add desert and jungle theme palettes and cached parallax backgrounds`
   — темы `desert`/`jungle`, `THEME_LABELS`, кэш слоёв `_LAYER_CACHE`,
   дюны/месы/кактусы и ярусы джунглей со светлячками.
3. `a75390c` `feat(world): parse and render cactus, palm, vine and sand markers with themed tiles`
   — маркеры `~`, `C`, `L`, `P`, `hazard_rects`, `is_climbable`,
   `climbable_at_rect`, тематические тайлы и `TileMap.theme`.
4. `c179857` `feat(levels): add Scorching Dunes desert level with cactus contact hazards`
   — уровень 4, интеграция `TileMap(theme=...)` и урон от кактусов с
   неуязвимостью в `Game._handle_hazard_collisions()`.
5. `6abc6ca` `feat(levels): add Emerald Canopy jungle level with climbable vines and solid palms`
   — уровень 5, лазание по лианам (`PlayerInput.up/down`, `CLIMB_SPEED`,
   `CLIMB_REGRAB_LOCK`), твёрдые пальмы, тест лазания.
6. `16bc19d` `feat(ui): show theme labels, selectable starting world, and updated controls`
   — выбор стартового мира в меню, тема в HUD, названия уровней на
   `LEVEL COMPLETE`, обновлённые подсказки управления.
7. `837c8b9` `test(world): cover new markers, cactus hazards, vine climbing, palms and background caching`
   — новые тесты маркеров, фонов, кактусов, лиан, выбора мира и зон
   приземления.
8. `4e04291` `fix(levels): keep desert and jungle pit landing zones clear of palms and hazards`
   — исправлена расстановка пальм/кактусов после ям.
9. `docs: update README, DEVLOG, CREDITS, AGENTS and AI_CONTEXT for the new worlds`
   — эта документация.

## 6. Что сделано в четвёртой сессии (2026-12-31)

Харденинг краевых случаев, опциональные Blood-инструменты, регрессии и handoff;
6 коммитов кода/тестов/инструментов + docs-коммит:

1. `25955a0` `fix(player): harden vine climbing bounds, re-grab lock and horizontal input`
   — `climbable_bounds_at_rect`, удержание на краях лианы, `vx=0` на лиане,
   корректный прыжок/звук при спрыгивании, re-grab lock; тесты в
   `test_entities.py`, `test_game.py`, `test_tilemap.py`.
2. `3168a3a` `fix(world): enforce one cactus hit per frame and cover enemy patrols near props`
   — один `take_damage()` за кадр из `_handle_hazard_collisions`, тесты
   перекрывающихся кактусов и врагов у пальм/лиан/кактусов.
3. `54d3e89` `perf(world): bound background caches and trim parallax blits and firefly allocations`
   — лимиты `_GRADIENT_CACHE`/`_LAYER_CACHE`, `_LAYER_CLIPS`, клипованный
   `_blit_layer`, LUT цветов звёзд/светлячков; тест границ кэшей.
4. `700d2ab` `fix(ui): keep selected world across restarts and polish menu controls`
   — `R` в `GAME OVER`/`VICTORY` стартует выбранный мир, нормализация индекса
   меню, динамические тексты и подсказки управления; тесты `test_ui.py`,
   `test_save.py`.
5. `20340f6` `feat(tooling): add optional Blood handoff contract and local check wrapper`
   — `tools/blood/` (`package.blood`, `handoff.blood`, `state.example.json`),
   `scripts/check.sh`, `docs/TOOLING.md`; Blood dev-only, при отсутствии CLI
   шаг пропускается. Проверено установленным `blood 0.0.26`: `check` ok,
   `test` 2 passed, `run` печатает сводку.
6. `511862610107e044453ce53b53eaf5768e5de5c5` `test(gameplay): add regressions for all themes, selection flow and optional Blood contracts`
   — новый `tests/test_regressions.py` (5 тестов) и обновлён docstring
   `test_levels.py`.
7. Финальный docs-коммит сессии — `HEAD`: `AI_HANDOFF.md` и синхронизация
   `README.md`, `AI_CONTEXT.md`, `AGENTS.md`, `DEVLOG.md`, `CREDITS.md`,
   `docs/TOOLING.md`, `tools/blood/state.example.json`.

## 7. Проверка и результаты

- `cd PyMario && python3 -m unittest discover -s tests` — **Ran 193 tests, OK**
  (~1.3 с, headless, `pygame-ce 2.5.8`, Python 3.12.3).
- `python3 -m py_compile` всех `.py`-файлов — без ошибок.
- `./scripts/check.sh` — unittest OK; Blood установлен (`0.0.26`), `blood check`
  ok, `blood test` 2 passed, `blood run -- state.example.json` печатает
  `PyMario contract OK`; при отсутствии `blood` в `PATH` шаг пропускается и
  скрипт завершается успешно (проверено с урезанным `PATH`).
- Геометрический бот (временный скрипт вне репозитория) проходит
  `Scorching Dunes` за 746 кадров и `Emerald Canopy` за 840 кадров, заканчивая
  `LEVEL_COMPLETE`/`VICTORY` без потерь жизней.
- Headless-замер отрисовки (960×540, dummy video/audio, 400 кадров после
  прогрева, среднее на кадр):

  | Уровень | Тема | `advance + draw`, мс | только `draw`, мс | `draw_background`, мс |
  | --- | --- | ---: | ---: | ---: |
  | Green Hills | `day` | 0.78 | 0.69 | 0.57 |
  | Sunset Pipes | `sunset` | 0.76 | 0.70 | 0.50 |
  | Midnight Citadel | `night` | 0.84 | 0.78 | 0.58 |
  | Scorching Dunes | `desert` | 0.82 | 0.74 | 0.54 |
  | Emerald Canopy | `jungle` | 1.32 | 1.48 | 1.10 |

  Меню с выбором мира — ~0.97 мс на кадр.
- `git status --short` после коммитов — чисто; изменения только в `PyMario/`,
  push не выполнялся.

Команды для повторной проверки:

```bash
cd PyMario
python3 -m py_compile $(find . -name '*.py' -not -path '*/__pycache__/*')
python3 -m unittest discover -s tests -v
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 - <<'PY'
import pygame
from main import Game

game = Game(save_path=None)
game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_RETURN))
for _ in range(30):
    game.advance(1 / 60)
    game.draw()
print("PyMario headless smoke OK")
pygame.quit()
PY
```

## 8. Решения и ограничения

- `pytest` отсутствует — тесты на `unittest`.
- Звук синтезируется в памяти; при ошибке инициализации mixer игра не падает.
- Внешние ассеты не используются; шрифты берутся из системных с fallback на
  встроенный шрифт pygame. `src/assets.py` — безопасный слой для необязательных
  локальных override-файлов, а не требование наличия файлов.
- `pygame-ce`/SDL_ttf может падать на мусорных файлах шрифтов, поэтому
  `load_font` проверяет SFNT-заголовок и таблицы до вызова `Font`.
- Тесты `test_game.py` используют `Game(..., sound_enabled=False)` без
  `save_path`, поэтому на диск не пишут; `main()` сохраняет рекорд в домашний
  каталог (или `PYMARIO_SAVE_PATH`).
- Кактус — статическая контактная опасность (не твёрдый тайл), урон идёт через
  существующий `take_damage()`/неуязвимость. Лиана захватывается удержанием
  `↑`/`↓` и отпускается прыжком; на лиане `↑`/`W` не прыгают, а лезут вверх.
  Пальма `P` — твёрдый тайл, крона рисуется процедурно на верхнем тайле.
- Выбранный в меню стартовый мир сохраняется при `R` в `GAME OVER`/`VICTORY`
  и при возврате в меню; число миров везде берётся из `get_level_count()`.
- Blood (`tools/blood/`, `docs/TOOLING.md`, `scripts/check.sh`) — pre-alpha
  dev-only инструмент, не runtime-зависимость; его отсутствие/поломка не должны
  менять поведение игры или Python-тестов.
- Геймпад, переназначение клавиш, сохранение прогресса уровней и настройки
  громкости пока не реализованы.

## 9. Возможные следующие шаги

- Ручной плейтест в обычном окне с реальным звуком: проверить громкость,
  ощущение управления, лазание по лианам и работу VSync на разных драйверах.
- Добавить настройки звука/управления и сохранение прогресса (сейчас
  сохраняется только рекорд).
- Новый контент: больше уровней/врагов, движущиеся платформы, анимации
  спрайтов, босс, бонусные комнаты.
- При желании — бенчмарк с реальным выводом изображения (не dummy) и проверка
  удержания 60 FPS на слабом железе.
