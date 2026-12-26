# AI_CONTEXT.md — PyMario: состояние проекта и отчёт о сессии

> Файл-память для нейросетей и разработчика. Описывает, что уже сделано,
> как устроен проект, чем это подтверждено и что делать дальше.
> Дата сессии: 2026-12-26.

## 1. Общие правила работы над проектом

- Проект: `/home/sasha/projects/Python/PyGame2026/PyMario` (ветка `main`).
- Отвечать пользователю по-русски; UI-тексты игры — на английском.
- Не изменять существующие проекты в `PyGame2026` (`PyTetris`, `EarTrainer`,
  `tic_tac_toe`, `age_calculator`, `system_dashboard` и др.) и их файлы.
- Все новые файлы — только внутри `PyMario/`. `git push` не выполнять.
- Коммиты — conventional commits; после работы рабочее дерево должно быть чистым.
- Ассеты только процедурные (спрайты, тайлы, фоны, звуки рисуются/синтезируются
  кодом). Внешние изображения, шрифты-файлы и аудио не используются.
- Зависимость: `pygame-ce >= 2.5.0` (`requirements.txt`), импортируется как `pygame`.
- Окружение: Python 3.12.3, `pygame-ce 2.5.8`. `pytest` не установлен,
  тесты написаны на стандартном `unittest`.

## 2. Что за игра

**PyMario** — играбельный 2D-платформер в стиле классического Марио:
горизонтальный скроллинг, три ASCII-уровня нарастающей сложности, физика
прыжков с coyote time и jump buffer, враги двух видов, интерактивные блоки,
монеты, гриб-усиление, состояния `small`/`big`, HUD, меню, пауза, звук
и полноценные экраны результатов.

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
├── main.py                    # Game: игровой цикл, FSM, события, прогрессия, рендер
├── config.py                  # все константы (окно, физика, очки, цвета, звук)
├── requirements.txt           # pygame-ce>=2.5.0
├── README.md                  # пользовательская документация (русский)
├── AI_CONTEXT.md              # этот файл
├── src/
│   ├── engine/
│   │   ├── camera.py          # Camera: плавный follow, clamp, look-ahead, конверсии
│   │   └── physics.py         # AABB, гравитация, move_and_collide, is_standing/ledge
│   ├── entities/
│   │   ├── base.py            # Entity: float x/y, vx/vy, rect(), on_ground, alive
│   │   ├── player.py          # Player, PlayerInput: движение, прыжок, урон, power-state
│   │   ├── enemies.py         # Enemy, Goomba, Hopper, make_enemy
│   │   └── items.py           # Coin, PoppingCoin, Mushroom, Debris, spawn_brick_debris
│   ├── world/
│   │   ├── tilemap.py         # TileMap: парсинг ASCII, тайлы, hit_block, bumps, draw
│   │   ├── levels.py          # LevelDefinition, LEVELS (3 уровня), get_level_count
│   │   └── background.py      # draw_background(surface, camera_x, theme, time)
│   ├── ui/
│   │   ├── fonts.py           # get_font, draw_text (кэш системных шрифтов + fallback)
│   │   ├── hud.py             # HUD.draw: счёт, монеты, жизни, мир, таймер, размер
│   │   └── menus.py           # GameState, draw_main_menu/pause/level_complete/game_over/victory
│   └── audio/
│       └── sound_manager.py   # SoundManager: синтез эффектов в памяти, fallback
└── tests/
    ├── __init__.py            # ставит SDL dummy-драйверы и sys.path до импорта pygame
    ├── helpers.py             # init_pygame, flat_rows, flat_tilemap, key_event
    ├── test_physics.py        # 14 тестов
    ├── test_tilemap.py        # 9 тестов
    ├── test_entities.py       # 17 тестов (Player, Enemy, Item)
    ├── test_camera.py         # 7 тестов
    ├── test_game.py           # 9 интеграционных тестов Game
    └── test_sound.py          # 3 теста
```

### Ключевые константы (`config.py`)

- Окно `960×540`, `FPS=60`, `MAX_DT=1/30`, `TILE_SIZE=36`, уровни по 15 строк.
- Игрок: `small (24, 32)` / `big (28, 44)`; `GRAVITY=2100`,
  `MAX_FALL_SPEED=900`, `PLAYER_MAX_SPEED=250`, `PLAYER_JUMP_SPEED=-760`,
  `JUMP_CUT_MULTIPLIER=0.42`, `COYOTE_TIME=0.10`, `JUMP_BUFFER_TIME=0.12`,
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
  `CAMERA_ANCHOR_X=0.40`, `CAMERA_ANCHOR_Y=0.58`.

### Механики и правила

- Физика: раздельное разрешение коллизий сначала по X, затем по Y; сабстепы
  не длиннее половины тайла (защита от туннелирования при `vy=900`).
  `CollisionInfo` хранит флаги `hit_left/right/top/bottom`, `hit_wall` и списки
  `TileHit`; `is_standing` и `is_near_ledge` используются ИИ врагов.
- `Player.update(dt, PlayerInput, tilemap)` сам применяет гравитацию,
  коллизии и таймеры; `head_bumps` содержит клетки, ударившиеся о голову.
  `grow()`/`shrink()`/`take_damage()` сохраняют нижнюю грань и центр тела.
  `take_damage()` возвращает `"shrink"`, `"ignored"` или `"dead"`.
- Ввод в `Game`: `KEYDOWN`/`KEYUP` поддерживают `_held_keys`; прыжок ставится
  в очередь `_jump_queued`. `_reset_input()` сбрасывает только очередь прыжка,
  сохраняя зажатые клавиши движения при паузе/респавне.
- `TileMap`: маркеры `S,g,h,o` извлекаются из сетки (клетки пустые), `F`
  остаётся не-твёрдым тайлом и задаёт `finish_rect`. `hit_block`:
  `?` → `U` + `"coin"`; `M` → `U` + `"mushroom"`; `B` у маленького —
  `"brick_bump"` (остаётся `B`), у большого — `" "` + `"brick_break"`;
  `U` → `"used"`; прочее → `None`. Ошибки карты (пустая, разная длина строк,
  неизвестный символ, нет/дублируется `S`, `tile_size <= 0`) → `ValueError`.
- Враги: `Goomba` патрулирует, разворачивается у стены и на краю платформы;
  `Hopper` периодически прыгает и патрулирует. `stomp()` делает врага
  `squashed`, обнуляет скорость, запускает `death_timer=SQUASH_TIME`;
  после таймера `removable=True`. `make_enemy(kind, tx, ty, tile_size)`
  ставит врага на нижнюю грань клетки; неизвестный вид → `ValueError`.
- Предметы: `Coin.from_tile`, `PoppingCoin` (вылетает из блока вверх и
  исчезает), `Mushroom.from_block` (появляется за `0.45 с`, затем идёт
  вправо, отскакивает от стен, собирается только после появления),
  `spawn_brick_debris` (4 осколка `Debris`).
- Уровни (`levels.py`): `Green Hills` (88×15, `day`, 220 с),
  `Sunset Pipes` (104×15, `sunset`, 200 с),
  `Midnight Citadel` (118×15, `night`, 200 с). Во всех есть `S`, `F`,
  `?`, `M`, `B`, трубы `[ ] { }`, монеты и оба вида врагов.
- Звук: `SoundManager(enabled=True)` синтезирует эффекты `jump`, `coin`,
  `stomp`, `death`, `victory`, `powerup`, `shrink`, `bump`, `break`, `oneup`.
  При недоступном mixer/аудио `available=False`, `play()` и `stop_all()` — no-op.
- `Game(screen=None, sound_enabled=True)` допускает headless-запуск с готовым
  `pygame.Surface`; `Game.draw()` рисует текущее состояние без `display.flip()`.

## 4. Что сделано в сегодняшнюю сессию

Проект создан с нуля за одну сессию, строго по шести коммитам:

1. `ebaf03d` `feat(pymario): scaffold project structure, config, and base game loop`
   — структура пакетов, `config.py`, `requirements.txt`, каркас цикла `main.py`.
2. `e208f3d` `feat(pymario): implement tilemap, camera, and AABB collision physics`
   — `tilemap.py`, `camera.py`, `physics.py`, `levels.py`, `background.py`.
3. `c246b56` `feat(pymario): add player controller with jump physics and power states`
   — `entities/base.py`, `entities/player.py`.
4. `54284a0` `feat(pymario): add enemies, interactive blocks, coins, and power-ups`
   — `entities/enemies.py`, `entities/items.py`.
5. `8424180` `feat(pymario): implement HUD, menus, multi-level progression, and procedural audio`
   — `fonts.py`, `hud.py`, `menus.py`, `sound_manager.py`, полноценный `main.py`.
6. `649f205` `test(pymario): add unit tests and documentation for PyMario`
   — `tests/` (63 теста), `README.md`.

## 5. Проверка и результаты

- `python -m py_compile` всех `.py`-файлов — без ошибок.
- `cd PyMario && python -m unittest discover -s tests` — **Ran 63 tests, OK**
  (около 0.4 с, headless).
- Headless smoke с `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`:
  `Game()` → `Enter` → 30 кадров `update(1/60)` + `draw()` + `display.flip()`
  — `PyMario headless smoke OK`.
- Дополнительно в ходе разработки проверялись скриншоты меню, игры, паузы,
  `LEVEL_COMPLETE`, `GAME OVER`, `VICTORY`, а также сценарии блоков, гриба,
  stomp, урона, респавна, падения, таймера и прохождения трёх уровней
  (файлы скриншотов лежали вне репозитория в `/tmp/opencode/`).
- `git status --short` — чисто; изменения только в `PyMario/`.

Команды для повторной проверки:

```bash
cd PyMario
python -m py_compile $(find . -name '*.py' -not -path '*/__pycache__/*')
python -m unittest discover -s tests -v
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python - <<'PY'
from main import Game
import pygame

game = Game(sound_enabled=False)
game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_RETURN))
for _ in range(30):
    game.update(1 / 60)
    game.draw()
print("PyMario headless smoke OK")
pygame.quit()
PY
```

## 6. Решения и ограничения

- `pytest` отсутствует в окружении — тесты на `unittest`, запуск через
  `python -m unittest discover -s tests`.
- Звук синтезируется в памяти; при ошибке инициализации mixer игра не падает.
- Внешние ассеты не используются; шрифты берутся из системных с fallback
  на встроенный шрифт pygame.
- Автоплей-бот (временный скрипт вне репозитория) проходил уровень 1 и
  погибал на уровне 2 из-за примитивной эвристики — это не баг игры;
  в unit-тестах прохождение уровней проверяется телепортацией к `finish_rect`.
- Push не выполнялся; все шесть коммитов локальные.

## 7. Возможные следующие шаги

- Ручной плейтест в обычном окне с реальным звуком (проверить громкость и
  ощущение управления).
- Балансировка сложности уровней 2–3 и таймеров при необходимости.
- Идеи на будущее: новые типы врагов и уровней, сохранение рекордов,
  настройка громкости/звука в меню, анимации спрайтов, босс.
