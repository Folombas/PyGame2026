# DEVLOG — история разработки PyMario

Журнал сессий и значимых изменений проекта. Все записи относятся только к
`PyMario/`; другие проекты монорепозитория не затрагивались.

## 2026-12-26 — первая сессия: базовый играбельный прототип

- Создан каркас проекта: `config.py`, `main.py`, `requirements.txt`.
- Реализованы тайловая карта из ASCII, парсер уровней, AABB-физика с
  подшагами, камера с плавным следованием, параллакс-фоны трёх тем.
- Добавлены игрок (`small`/`big`, coyote time, jump buffer, переменная высота
  прыжка), враги Goomba и Hopper, интерактивные блоки, монеты, гриб, осколки.
- Добавлены HUD, меню, пауза, экраны результатов, три уровня, процедурный
  синтез звуковых эффектов и fallback при недоступном аудио.
- Добавлены 63 теста на `unittest` и первая версия `README.md`/`AI_CONTEXT.md`.

## 2026-12-30 — вторая сессия: надёжность, управление, производительность, сохранения

### Исправления геометрии уровней и цели

- Перестроены уровни 1–3: после каждой трубы/платформы до следующей ямы
  оставлено не менее 7 тайлов земли, поэтому прыжок на полной скорости с
  приподнятой поверхности больше не приводит в яму.
- `finish_rect` теперь начинается от верхней границы карты и перекрывает всю
  высоту уровня: перепрыгнуть флаг нельзя.
- Коммит: `72a9735 fix(levels): remove pipe-to-pit jump traps and make the goal band full height`.

### Камера

- Добавлена настраиваемая горизонтальная «мёртвая зона» (`CAMERA_DEADZONE=44`)
  вокруг точки якоря; при значении по умолчанию `0.0` поведение камеры
  полностью совместимо с прежними тестами.
- Коммит: `1f5b3db feat(camera): add horizontal deadzone around the follow anchor`.

### Игрок и физика

- Исправлен быстрый тап прыжка: обрезание скорости при отпускании не
  применяется в тот же кадр, когда прыжок начался, поэтому минимальный прыжок
  перекрывает один тайл.
- Звук `jump` теперь реально проигрывается при старте прыжка.
- `settle_on_ground` прижимает тело к поверхности тайла без «зависания» на доли
  пикселя; используется игроком, врагами и предметами.
- `JUMP_CUT_MULTIPLIER` изменён с `0.42` на `0.5`.
- Коммит: `1bf5239 fix(player): play jump sound, protect tap jumps, and settle grounded bodies flush`.

### Кэширование и производительность

- Синтезированные PCM-буферы звуков кэшируются между экземплярами
  `SoundManager` (ключ — частота, каналы, имя эффекта).
- Отрисованные текстовые поверхности (`lru_cache`), фоновая панель HUD,
  затемнения и панели диалогов меню кэшируются вместо создания каждый кадр.
- Замеры headless-отрисовки (960×540, dummy video/audio, среднее за 1200 кадров):

  | Состояние | До сессии | После |
  | --- | ---: | ---: |
  | `MENU` | 0.90 мс | 0.61 мс |
  | `PLAYING` | 0.81 мс | 0.83 мс |
  | `PAUSED` | 1.64 мс | 1.19 мс |
  | `LEVEL_COMPLETE` | 1.82 мс | 1.24 мс |
  | `GAME_OVER` | 1.73 мс | 1.33 мс |
  | `VICTORY` | 1.92 мс | 1.37 мс |

  300 кадров `advance + draw` в игре: 0.265 с (~0.88 мс/кадр).
- Коммиты:
  - `da26b63 perf(audio): cache synthesized PCM buffers across sound managers`;
  - `2fcdd86 perf(ui): cache rendered text, HUD bar, and modal overlay surfaces`.

### Игровой цикл

- Основной цикл переведён на фиксированный шаг 60 Гц через аккумулятор
  (`FIXED_DT=1/60`, `MAX_FRAME_TIME=0.25`, `MAX_STEPS_PER_FRAME=5`), с
  ограничением отставания и отбрасыванием лишней очереди после долгой паузы.
- `Game.update(dt)` сохранён как низкоуровневый API; `Game.advance(frame_dt)`
  выполняет целое число фиксированных шагов и возвращает их количество.
- `pygame.display.set_mode(..., vsync=1)` с откатом на обычный режим при
  отсутствии поддержки; `Clock.tick(FPS)` остаётся ограничителем FPS.
- Коммит: `6af5b49 feat(game): run gameplay on a fixed 60 Hz accumulator with vsync fallback`.

### Ассеты и сохранение рекорда

- Добавлен `src/assets.py`: безопасные загрузчики изображений, шрифтов и
  звуков с процедурными/системными fallback. Отсутствующие и повреждённые файлы
  не роняют игру; для шрифтов добавлена проверка заголовка SFNT перед передачей
  в SDL_ttf (некоторые сборки pygame-ce падали на мусорных файлах).
- Внешние ассеты в репозиторий не добавлялись; `fonts.get_font` использует
  безопасный загрузчик шрифтов.
- Добавлен `src/save.py`: JSON-рекорд с атомарной записью через временный файл
  в каталоге назначения, `fsync` и `os.replace`; любые ошибки чтения/записи
  игнорируются. По умолчанию `main()` пишет в `~/.pymario_save.json` (можно
  переопределить `PYMARIO_SAVE_PATH`); `Game(..., save_path=None)` отключает
  запись на диск (используется тестами).
- Лучший счёт отображается в главном меню, на экранах `GAME OVER` и `GAME
  COMPLETE`.
- Коммиты:
  - `e7a61a0 feat(assets): add safe optional asset loaders with procedural fallbacks`;
  - `12bec64 feat(save): persist high scores atomically in JSON and display them in menus`.

### Тесты

- Добавлены `tests/test_loop.py`, `tests/test_ui.py`, `tests/test_assets.py`,
  `tests/test_save.py`, `tests/test_levels.py`, `tests/test_smoke.py`.
- Итог: **103 теста** на `unittest`, около 1.0 с в headless-режиме. Покрыты
  фиксированный шаг, цикл `run()` с завершением по `QUIT`, кэши UI/аудио,
  fallback ассетов, атомарное сохранение, геометрия и проходимость ям, длинные
  headless-сессии со всеми экранами и ограниченность списков сущностей.
- Коммит: `6f83dd4 test(smoke): cover long headless sessions, all overlays, and level geometry`.

### Документация

- Добавлены `DEVLOG.md`, `CREDITS.md`, `AGENTS.md`; обновлены `README.md` и
  `AI_CONTEXT.md` (архитектура, константы, результаты проверок, передача
  контекста следующей сессии).

## Известные ограничения

- Управление только с клавиатуры; геймпад и переназначение клавиш не
  поддерживаются.
- Новые внешние ассеты не поставляются; загрузчики из `src/assets.py`
  предназначены для безопасных локальных переопределений и не требуют файлов.
- Рекорд — единственное сохраняемое значение; прогресс уровней и настройки не
  сохраняются.

## 2026-12-31 — третья сессия: пустыня, джунгли, новые механики и тесты

### Кэши и производительность

- Общий кэш поверхностей тайлов (`(size, theme, kind, top, bottom)`) и кэш
  кадров анимации монеты, чтобы не пересоздавать поверхности каждый кадр.
- Коммит: `a1b0e70 perf(world): share tile surface cache and cache coin animation frames`.

### Темы и фоны

- В `src/world/background.py` добавлены палитры `desert` и `jungle` и
  отображаемые названия тем `THEME_LABELS` (`Grasslands`, `Sunset`, `Midnight`,
  `Desert`, `Jungle`).
- Пустыня: дальние/ближние дюны, месы, силуэты кактусов, крупное солнце.
  Джунгли: ярусы крон, пальмы, листья, лианы, солнце и анимированные
  светлячки.
- Повторяющиеся параллакс-слои обеих новых тем заранее рисуются на
  colorkey-поверхностях (период 960 px) и кэшируются в `_LAYER_CACHE`.
- Коммит: `6de17a0 feat(world): add desert and jungle theme palettes and cached parallax backgrounds`.

### Тайлы и маркеры

- `TileMap` принимает `theme` и поддерживает маркеры `~` (твёрдый песчаный
  грунт), `C` (кактус-опасность, не твёрдый, `hazard_rects`), `L` (лиана, не
  твёрдая, `is_climbable`/`climbable_at_rect`), `P` (твёрдый ствол пальмы с
  процедурной кроной на верхнем тайле).
- Тематическая окраска земли `#` и труб (терракота в пустыне, мшисто-зелёный в
  джунглях); `SOLID_CHARS` расширен до `#~B?MUP[]{}`.
- Коммит: `a75390c feat(world): parse and render cactus, palm, vine and sand markers with themed tiles`.

### Уровни и механики

- Уровень 4 `Scorching Dunes` (`desert`, 92×15, 210 с): ямы, песчаный грунт,
  кактусы, пальмы, трубы, блоки, враги обоих видов, 25+ монет и флаг.
- Кактусы наносят урон касанием через `Player.take_damage()` и общую
  неуязвимость; `Game._handle_hazard_collisions()` обрабатывает
  `tilemap.hazard_rects` в `_update_playing`. Коммит:
  `c179857 feat(levels): add Scorching Dunes desert level with cactus contact hazards`.
- Уровень 5 `Emerald Canopy` (`jungle`, 100×15, 220 с): лианы рядом с
  кирпичными платформами, твёрдые пальмы, четыре ямы, враги, монеты, флаг.
- Лазание по лианам: `PlayerInput.up/down`, `Player.climbing`, константы
  `CLIMB_SPEED=170.0` и `CLIMB_REGRAB_LOCK=0.25`. На лиане гравитация не
  действует, удержание клавиш вертикального движения захватывает лиану,
  `Space` спрыгивает с тем же импульсом прыжка и блокировкой мгновенного
  повторного захвата. В `Game` `↑`/`W` на лиане работают как лазание, вне лиан
  остаются клавишами прыжка, а `Space` всегда прыгает/спрыгивает.
- Коммит: `6abc6ca feat(levels): add Emerald Canopy jungle level with climbable vines and solid palms`.

### UI

- HUD показывает тему мира (`WORLD 4/5 - DESERT`) и название уровня.
- Главное меню: выбор стартового мира `←`/`→` с превью фона выбранной темы,
  отображение выбранного уровня/темы, число миров берётся из `get_level_count()`,
  добавлена подсказка про лианы и `Space` для спрыгивания.
- `draw_level_complete` показывает название пройденного уровня, тему и название
  следующего уровня; новые аргументы опциональны и обратно совместимы.
- Коммит: `16bc19d feat(ui): show theme labels, selectable starting world, and updated controls`.

### Тесты и исправления

- Добавлены тесты на парсинг/отрисовку `C`/`L`/`P`/`~`, `hazard_rects`,
  `climbable_at_rect`, твёрдость пальм и песка, кэш и отрисовку фонов новых тем,
  кактусы (урон/неуязвимость/смерть), лазание вверх/вниз, зависание без
  гравитации, спрыгивание `Space` и сохранение `↑` как прыжка вне лиан, выбор
  мира в меню, переходы между пустыней и джунглями, HUD с темой и зоны
  приземления за ямами.
- Проверка геометрии выявила пальмы/кактусы в зонах приземления — расстановка
  исправлена, тест `test_pit_landing_zones_stay_clear_of_solid_props_and_hazards`
  это фиксирует.
- Коммиты:
  - `837c8b9 test(world): cover new markers, cactus hazards, vine climbing, palms and background caching`;
  - `4e04291 fix(levels): keep desert and jungle pit landing zones clear of palms and hazards`.
- Итог: **126 тестов** на `unittest`, около 1.2–1.3 с headless.
- Геометрический бот проходит `Scorching Dunes` за 746 кадров и `Emerald Canopy`
  за 840 кадров без потерь жизней.

### Производительность

- Headless-замер (960×540, dummy video/audio, 300 кадров, среднее на кадр):
  `advance + draw` — `Green Hills` 0.87 мс, `Sunset Pipes` 0.88 мс,
  `Midnight Citadel` 0.98 мс, `Scorching Dunes` 1.36 мс, `Emerald Canopy`
  1.88 мс; только `draw` — 0.76 / 0.75 / 0.83 / 1.27 / 1.77 мс.
- Слои новых фонов переиспользуются из `_LAYER_CACHE`, поверхности тайлов — из
  общего кэша `TileMap`, так что в кадре нет новых аллокаций фоновых и тайловых
  поверхностей.

### Документация

- Обновлены `README.md`, `AI_CONTEXT.md`, `AGENTS.md`, `CREDITS.md` и этот
  `DEVLOG.md` (пять уровней, новые маркеры, управление лианами, выбор мира,
  кэши, тесты, замеры).

## 2026-12-31 — четвёртая сессия: харденинг, Blood-инструменты, регрессии и handoff

### Лианы и кактусы

- `TileMap.climbable_bounds_at_rect` находит непрерывный вертикальный сегмент
  лианы; на лиане горизонтальный ввод обнуляет `vx` и не стаскивает героя,
  удержание `↑`/`↓` на верхнем/нижнем краю сегмента не проносит сквозь него,
  `Space` спрыгивает с полной скоростью прыжка, звуком `jump` и re-grab
  lock `0.25 с`; вне лиан `↑`/`W` остаются прыжком.
- `Game._handle_hazard_collisions` останавливается после первого урона за кадр:
  перекрытие нескольких клеток кактуса не вызывает `take_damage()` повторно и
  не списывает жизнь дважды; lethal-контакт возрождает ровно один раз.
- Тесты врагов у пальм/лиан/кактусов подтверждают, что Goomba поворачивает у
  твёрдого ствола пальмы, а не-твёрдые `C`/`L` не ломают патруль и опору.
- Коммиты:
  - `25955a0 fix(player): harden vine climbing bounds, re-grab lock and horizontal input`;
  - `3168a3a fix(world): enforce one cactus hit per frame and cover enemy patrols near props`.

### Кэши фонов и производительность

- `_GRADIENT_CACHE` ограничен 16 записями, `_LAYER_CACHE` — 12 записями;
  добавлен `_LAYER_CLIPS` с `get_bounding_rect()`, `_blit_layer` блитит только
  видимый горизонтальный диапазон и непрозрачные вертикальные границы слоя.
- Для звёзд/светлячков заранее рассчитаны радиусы, цвета и LUT яркости, убраны
  лишние аллокации в расчётах; меню/оверлеи используют ширину поверхности.
- Коммит: `54d3e89 perf(world): bound background caches and trim parallax blits and firefly allocations`.

### UI и выбор мира

- `R` в `GAME OVER`/`VICTORY` начинает новую игру с выбранного в меню мира, а
  не с первого; `menu_level_index` нормализуется по модулю при отрисовке;
  выбранный мир сохраняется после возврата в меню и обновляется в сохранении
  рекорда.
- Подсказки управления в меню обновлены: `CLIMB VINE: W/S or UP/DOWN`,
  `JUMP OFF: SPACE`, `A / D or LEFT / RIGHT - SELECT WORLD`; число миров
  берётся из `get_level_count()`, захардкоженного `3 WORLDS` нет.
- Коммит: `700d2ab fix(ui): keep selected world across restarts and polish menu controls`.

### Blood-инструменты и проверки

- Добавлены `tools/blood/package.blood`, `handoff.blood` (JSON-схема Handoff,
  валидация 5 уровней/5 тем/≥12 маркеров/тестов/HEAD/`blood_required=false`),
  `state.example.json`, `scripts/check.sh` и `docs/TOOLING.md`.
- Blood CLI в окружении установлен: `/home/sasha/.blood/bin/blood`,
  `blood 0.0.26 (#9278c48e, store vintage #33f2e756)`; `blood check` — ok,
  `blood test` — 2 passed, `blood run -- state.example.json` — текстовая сводка
  `PyMario contract OK`. Blood остаётся pre-alpha и dev-only; без CLI
  `scripts/check.sh` печатает skip и завершается успешно.
- Коммит: `20340f6 feat(tooling): add optional Blood handoff contract and local check wrapper`.

### Тесты и документация

- Добавлены `tests/test_regressions.py` (5 тестов: все 5 тем/маркеров, выбор и
  запуск каждого мира, отрисовка всех фонов headless, согласованность
  Blood-контракта/доки/скрипта, отсутствие ссылок runtime на Blood), а также
  регрессии лиан, кактусов, врагов, кэшей фонов, UI-текстов и выбранного мира.
- Коммит: `511862610107e044453ce53b53eaf5768e5de5c5 test(gameplay): add regressions for all themes, selection flow and optional Blood contracts`.
- Итог: **140 тестов** на `unittest`, ~1.3 с headless; `py_compile` всех
  `.py`-файлов — без ошибок.
- Headless-замер (960×540, dummy video/audio, 400 кадров, среднее на кадр):
  `advance + draw` — day 0.76 мс, sunset 0.77, night 0.85, desert 0.84, jungle 1.30;
  только `draw_background` — day 0.37 / sunset 0.38 / night 0.44 / desert 0.48 / jungle 0.96 мс;
  меню — ~0.97 мс.
- Добавлен `AI_HANDOFF.md`; синхронизированы `README.md`, `AI_CONTEXT.md`,
  `AGENTS.md`, `CREDITS.md`, `docs/TOOLING.md`, `tools/blood/state.example.json`
  и этот `DEVLOG.md` (седьмой docs-коммит сессии).
