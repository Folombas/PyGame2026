# AI_CONTEXT.md — PyMario: состояние проекта и отчёт о сессии

> Файл-память для нейросетей и разработчика. Описывает, что уже сделано,
> как устроен проект, чем это подтверждено и что делать дальше.
> Последняя сессия: 2026-12-30 (ветка `main`, локальные коммиты, без push).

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
горизонтальный скроллинг, три ASCII-уровня нарастающей сложности, физика
прыжков с coyote time, jump buffer и переменной высотой, враги двух видов,
интерактивные блоки, монеты, гриб-усиление, состояния `small`/`big`, HUD,
меню, пауза, процедурный звук, экраны результатов, сохранение рекорда и
фиксированный игровой цикл 60 Гц.

### Управление

| Действие | Клавиши |
| --- | --- |
| Движение | `←` / `→`, `A` / `D` |
| Прыжок | `Space`, `↑`, `W` (удержание — высокий прыжок) |
| Пауза / продолжить | `P`, `Esc` |
| Рестарт уровня (в `GAME OVER`/`VICTORY` — новая игра) | `R` |
| Подтверждение | `Enter` |
| Выход из меню | `Esc` |

### Состояния (`GameState`)

`MENU` → `PLAYING` ⇄ `PAUSED`; `PLAYING` → `LEVEL_COMPLETE` → следующий уровень
или `VICTORY` после последнего; при нуле жизней — `GAME_OVER`. `VICTORY` на
экране выводится как `GAME COMPLETE`. В `MENU` `Enter` начинает новую игру,
`Esc` завершает приложение. В `PAUSED` `P`/`Esc`/`Enter` снимают паузу,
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
├── DEVLOG.md                  # журнал сессий и замеров
├── CREDITS.md                 # источники графики/звука, шрифты, лицензии
├── AGENTS.md                  # правила и инварианты для AI-агентов
├── src/
│   ├── assets.py              # load_image/load_font/load_sound + процедурный fallback
│   ├── save.py                # JSON-рекорд: load_high_score, save_high_score, atomic
│   ├── engine/
│   │   ├── camera.py          # Camera: плавный follow, deadzone, clamp, look-ahead
│   │   └── physics.py         # AABB, гравитация, move_and_collide, settle_on_ground
│   ├── entities/
│   │   ├── base.py            # Entity: float x/y, vx/vy, rect(), on_ground, alive
│   │   ├── player.py          # Player, PlayerInput: движение, прыжок, урон, power-state
│   │   ├── enemies.py         # Enemy, Goomba, Hopper, make_enemy
│   │   └── items.py           # Coin, PoppingCoin, Mushroom, Debris, spawn_brick_debris
│   ├── world/
│   │   ├── tilemap.py         # TileMap: ASCII, тайлы, hit_block, bumps, draw
│   │   ├── levels.py          # LevelDefinition, LEVELS (3 уровня), get_level_count
│   │   └── background.py      # draw_background(surface, camera_x, theme, time)
│   ├── ui/
│   │   ├── fonts.py           # get_font, draw_text; кэш шрифтов и рендера текста
│   │   ├── hud.py             # HUD.draw; кэшированная верхняя панель
│   │   └── menus.py           # GameState, экраны меню/паузы/результатов, кэш панелей
│   └── audio/
│       └── sound_manager.py   # SoundManager: синтез в памяти, кэш PCM, fallback
└── tests/
    ├── __init__.py            # ставит SDL dummy-драйверы и sys.path до импорта pygame
    ├── helpers.py             # init_pygame, flat_rows, flat_tilemap, key_event
    ├── test_physics.py        # 13 тестов
    ├── test_tilemap.py        # 10 тестов
    ├── test_entities.py       # 22 теста (Player, Enemy, Item)
    ├── test_camera.py         # 9 тестов (включая deadzone)
    ├── test_game.py           # 11 интеграционных тестов Game
    ├── test_loop.py           # 5 тестов фиксированного шага и run()
    ├── test_sound.py          # 4 теста (fallback и кэш буферов)
    ├── test_ui.py             # 5 тестов кэширования текста/HUD/панелей
    ├── test_assets.py         # 7 тестов безопасной загрузки ассетов
    ├── test_save.py           # 11 тестов атомарного сохранения и интеграции
    ├── test_levels.py         # 3 теста геометрии и проходимости уровней
    └── test_smoke.py          # 3 headless smoke-теста
```

Всего: **103 теста**.

### Ключевые константы (`config.py`)

- Окно `960×540`, `FPS=60`, `FIXED_DT=1/60`, `MAX_DT=1/30`,
  `MAX_FRAME_TIME=0.25`, `MAX_STEPS_PER_FRAME=5`, `TILE_SIZE=36`.
- Игрок: `small (24, 32)` / `big (28, 44)`; `GRAVITY=2100`,
  `MAX_FALL_SPEED=900`, `PLAYER_MAX_SPEED=250`, `PLAYER_JUMP_SPEED=-760`,
  `JUMP_CUT_MULTIPLIER=0.5`, `COYOTE_TIME=0.10`, `JUMP_BUFFER_TIME=0.12`,
  `STOMP_BOUNCE_SPEED=-530`, `STOMP_BOUNCE_HELD_SPEED=-750`.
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
- **Ввод в Game**: `KEYDOWN`/`KEYUP` поддерживают `_held_keys`; прыжок ставится
  в очередь `_jump_queued`. `_reset_input()` сбрасывает только очередь прыжка,
  сохраняя зажатые клавиши движения при паузе/респавне.
- **Камера**: `Camera.follow(target, dt, look_ahead=0)` плавно сглаживает
  позицию (`1 - exp(-smoothness * dt)`). При `deadzone > 0` камера не двигается,
  пока цель остаётся в пределах `±deadzone` от якоря по X; при выходе за
  границу догоняет так, чтобы цель шла по краю мёртвой зоны. `snap_to` всегда
  ставит цель точно на якорь. По умолчанию `deadzone=0.0` (совместимость с
  тестами), в `Game._load_level` передаётся `CAMERA_DEADZONE`.
- **TileMap**: маркеры `S,g,h,o` извлекаются из сетки (клетки пустые), `F`
  остаётся не-твёрдым тайлом и задаёт `finish_rect`. `finish_rect` начинается
  с `y=0` и покрывает всю высоту карты (`top=0`, высота `(max_y+1)*size`),
  поэтому флаг нельзя перепрыгнуть. `hit_block`: `?` → `U` + `"coin"`;
  `M` → `U` + `"mushroom"`; `B` у маленького — `"brick_bump"` (остаётся `B`),
  у большого — `" "` + `"brick_break"`; `U` → `"used"`; прочее → `None`.
  Ошибки карты → `ValueError`.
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
  `Midnight Citadel` (118×15, `night`, 200 с). Во всех есть `S`, `F`, `?`,
  `M`, `B`, трубы `[ ] { }`, монеты и оба вида врагов. После каждой
  приподнятой платформы/трубы до следующей ямы ≥7 тайлов земли (иначе прыжок
  на полной скорости с трубы уносит в яму). Ямы шириной до 3 тайлов и
  перепрыгиваются с разбега. Клетки уровня 1 `(12,9)="?"`, `(13,9)="B"`,
  `(14,9)="M"` и пол в строке 13 используются тестами `test_game.py`.
- **Звук**: `SoundManager(enabled=True)` синтезирует эффекты `jump`, `coin`,
  `stomp`, `death`, `victory`, `powerup`, `shrink`, `bump`, `break`, `oneup`.
  PCM-буферы кэшируются в `_BUFFER_CACHE` по `(sample_rate, channels, name)`.
  При недоступном mixer/аудио `available=False`, `play()` и `stop_all()` — no-op.
  `"jump"` теперь проигрывается при `player.jumped_this_frame`.
- **UI**: `fonts._render_text` — `lru_cache(maxsize=1024)` для `font.render`;
  `HUD` один раз создаёт полупрозрачную панель; `menus._dim` и `menus._panel`
  кэшируют поверхности по размеру/цветам (лимит 24 записи). `draw_main_menu`,
  `draw_game_over`, `draw_victory` принимают `high_score: int = 0` и показывают
  лучший счёт (`BEST SCORE`).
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

## 5. Проверка и результаты

- `cd PyMario && python3 -m unittest discover -s tests` — **Ran 103 tests, OK**
  (~1.0 с, headless).
- `python3 -m py_compile` всех `.py`-файлов — без ошибок (проверено при
  изменениях).
- Headless smoke (README-команда): `Game(save_path=None)` → `Enter` → 30 кадров
  `advance(1/60) + draw() + display.flip()` — OK.
- Замер производительности отрисовки (960×540, dummy video/audio, среднее за
  1200 кадров, `pygame-ce 2.5.8`):

  | Состояние | До сессии | После |
  | --- | ---: | ---: |
  | `MENU` | 0.90 мс | 0.61 мс |
  | `PLAYING` | 0.81 мс | 0.83 мс |
  | `PAUSED` | 1.64 мс | 1.19 мс |
  | `LEVEL_COMPLETE` | 1.82 мс | 1.24 мс |
  | `GAME_OVER` | 1.73 мс | 1.33 мс |
  | `VICTORY` | 1.92 мс | 1.37 мс |

  300 кадров `advance + draw` в `PLAYING`: 0.265 с (~0.88 мс/кадр).
- Проверка геометрии: все ямы шириной 3 тайла перепрыгиваются с разбега;
  после всех приподнятых платформ/труб до следующей ямы ≥7 тайлов земли;
  геометрический бот (временный скрипт вне репозитория) проходит все 3 уровня
  при удержании прыжка 10/16/24/32 кадра.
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

## 6. Решения и ограничения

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
- Геймпад, переназначение клавиш, сохранение прогресса уровней и настройки
  громкости пока не реализованы.

## 7. Возможные следующие шаги

- Ручной плейтест в обычном окне с реальным звуком: проверить громкость,
  ощущение управления после изменения jump cut и работу VSync на разных драйверах.
- Добавить настройки звука/управления и сохранение прогресса (сейчас
  сохраняется только рекорд).
- Новый контент: больше уровней/врагов, анимации спрайтов, босс, бонусные
  комнаты.
- При желании — бенчмарк с реальным выводом изображения (не dummy) и проверка
  удержания 60 FPS на слабом железе.
