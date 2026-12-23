import os
import pygame
import sys
import math
import random

# --- Настройки ---
WIDTH, HEIGHT = 600, 800
FPS = 60
GRID_SIZE = 3
CELL_SIZE = 140
GRID_OFFSET_X = (WIDTH - GRID_SIZE * CELL_SIZE) // 2
GRID_OFFSET_Y = 160

BG_COLOR = (15, 10, 25)
GRID_COLOR = (30, 20, 50)
PLAYER_COLOR = (0, 255, 255)
AI_COLOR = (255, 50, 150)
TEXT_COLOR = (220, 220, 255)
BUTTON_COLOR = (30, 35, 50)
BUTTON_HOVER = (50, 60, 80)
WIN_LINE_COLOR = (255, 255, 100)
THINKING_COLOR = (255, 200, 50)
ACCENT_COLOR = (0, 180, 255)

pygame.init()
try:
    pygame.mixer.init()
    SOUND_AVAILABLE = True
except pygame.error:
    SOUND_AVAILABLE = False
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Крестики-Нолики")
clock = pygame.time.Clock()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Загрузка ассетов ---
try:
    sprite_x = pygame.image.load(os.path.join(BASE_DIR, "assets", "sprites", "x.png")).convert_alpha()
    sprite_o = pygame.image.load(os.path.join(BASE_DIR, "assets", "sprites", "o.png")).convert_alpha()
    sprite_x = pygame.transform.scale(sprite_x, (CELL_SIZE - 20, CELL_SIZE - 20))
    sprite_o = pygame.transform.scale(sprite_o, (CELL_SIZE - 20, CELL_SIZE - 20))
except (pygame.error, FileNotFoundError, OSError):
    sprite_x = sprite_o = None

# Шрифты
font_path = os.path.join(BASE_DIR, "assets", "fonts", "RussoOne.ttf")
try:
    if os.path.exists(font_path) and os.path.getsize(font_path) > 0:
        font_title = pygame.font.Font(font_path, 44)
        font_main = pygame.font.Font(font_path, 24)
        font_small = pygame.font.Font(font_path, 18)
    else:
        raise ValueError("Font file is empty or missing")
except (pygame.error, FileNotFoundError, OSError, ValueError):
    font_title = pygame.font.SysFont("dejavusans", 44, bold=True)
    font_main = pygame.font.SysFont("dejavusans", 24, bold=True)
    font_small = pygame.font.SysFont("dejavusans", 18)

# Звуки
snd_click = None
if SOUND_AVAILABLE:
    try:
        snd_click = pygame.mixer.Sound(os.path.join(BASE_DIR, "assets", "sounds", "click.wav"))
    except (pygame.error, FileNotFoundError, OSError):
        snd_click = None


def generate_tone(freq, duration, volume=0.1):
    if not SOUND_AVAILABLE:
        return None
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    buf = bytearray()
    for i in range(n_samples):
        t = i / sample_rate
        val = int(32767 * volume * math.sin(2 * math.pi * freq * t))
        buf.extend(val.to_bytes(2, 'little', signed=True))
    return pygame.mixer.Sound(buffer=buf)


snd_win = generate_tone(880, 0.3, 0.15) if SOUND_AVAILABLE else None
snd_lose = generate_tone(220, 0.4, 0.15) if SOUND_AVAILABLE else None
snd_draw = generate_tone(440, 0.2, 0.1) if SOUND_AVAILABLE else None

# --- Частицы ---
class Particle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        angle = random.uniform(0, math.pi * 2)
        speed = random.uniform(3, 9)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 3
        self.color = color
        self.life = random.randint(40, 70)
        self.max_life = self.life
        self.size = random.randint(3, 7)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.4
        self.life -= 1

    def draw(self, surface):
        if self.life > 0:
            alpha = self.life / self.max_life
            r, g, b = [int(c * alpha) for c in self.color]
            pygame.draw.circle(surface, (r, g, b), (int(self.x), int(self.y)), self.size)

# --- Звёзды ---
class Star:
    def __init__(self):
        self.x = random.uniform(0, WIDTH)
        self.y = random.uniform(0, HEIGHT)
        self.speed = random.uniform(0.2, 0.8)
        self.size = random.randint(1, 2)
        self.brightness = random.uniform(0.3, 0.8)

    def update(self):
        self.y += self.speed
        if self.y > HEIGHT:
            self.y = 0
            self.x = random.uniform(0, WIDTH)

    def draw(self, surface):
        c = int(255 * self.brightness)
        pygame.draw.circle(surface, (c, c, c + 30), (int(self.x), int(self.y)), self.size)

# --- Поле ---
class Board:
    def __init__(self):
        self.grid = [[None]*3 for _ in range(3)]
        self.winner = None
        self.win_line = None

    def available_moves(self):
        return [(r, c) for r in range(3) for c in range(3) if self.grid[r][c] is None]

    def make_move(self, r, c, player):
        if self.grid[r][c] is None:
            self.grid[r][c] = player
            self.check_winner()
            return True
        return False

    def check_winner(self):
        for i in range(3):
            if self.grid[i][0] == self.grid[i][1] == self.grid[i][2] and self.grid[i][0]:
                self.winner, self.win_line = self.grid[i][0], ((i, 0), (i, 1), (i, 2)); return
        for i in range(3):
            if self.grid[0][i] == self.grid[1][i] == self.grid[2][i] and self.grid[0][i]:
                self.winner, self.win_line = self.grid[0][i], ((0, i), (1, i), (2, i)); return
        if self.grid[0][0] == self.grid[1][1] == self.grid[2][2] and self.grid[0][0]:
            self.winner, self.win_line = self.grid[0][0], ((0, 0), (1, 1), (2, 2)); return
        if self.grid[0][2] == self.grid[1][1] == self.grid[2][0] and self.grid[0][2]:
            self.winner, self.win_line = self.grid[0][2], ((0, 2), (1, 1), (2, 0)); return
        if not self.available_moves():
            self.winner = "Draw"

    def reset(self):
        self.grid = [[None] * 3 for _ in range(3)]
        self.winner = self.win_line = None


# --- ИИ ---
def minimax(board, depth, alpha, beta, is_maximizing, ai_sym, player_sym):
    if board.winner == ai_sym:
        return 10 - depth
    if board.winner == player_sym:
        return depth - 10
    if board.winner == "Draw":
        return 0
    if is_maximizing:
        max_eval = -math.inf
        for r, c in board.available_moves():
            board.grid[r][c] = ai_sym
            board.check_winner()
            eval = minimax(board, depth + 1, alpha, beta, False, ai_sym, player_sym)
            board.grid[r][c] = None
            board.winner = None
            board.win_line = None
            max_eval = max(max_eval, eval)
            alpha = max(alpha, eval)
            if beta <= alpha:
                break
        return max_eval
    else:
        min_eval = math.inf
        for r, c in board.available_moves():
            board.grid[r][c] = player_sym
            board.check_winner()
            eval = minimax(board, depth + 1, alpha, beta, True, ai_sym, player_sym)
            board.grid[r][c] = None
            board.winner = None
            board.win_line = None
            min_eval = min(min_eval, eval)
            beta = min(beta, eval)
            if beta <= alpha:
                break
        return min_eval


def get_ai_move(board, difficulty, ai_sym, player_sym):
    moves = board.available_moves()
    if not moves:
        return None
    if difficulty == "Легко":
        return random.choice(moves)
    elif difficulty == "Средне" and random.random() < 0.6:
        return random.choice(moves)

    best_score = -math.inf
    best_move = moves[0]
    for r, c in moves:
        board.grid[r][c] = ai_sym
        board.check_winner()
        score = minimax(board, 0, -math.inf, math.inf, False, ai_sym, player_sym)
        board.grid[r][c] = None
        board.winner = None
        board.win_line = None
        if score > best_score:
            best_score = score
            best_move = (r, c)
    return best_move


def get_cell_from_pos(pos):
    x, y = pos
    if (GRID_OFFSET_X <= x < GRID_OFFSET_X + GRID_SIZE * CELL_SIZE and
            GRID_OFFSET_Y <= y < GRID_OFFSET_Y + GRID_SIZE * CELL_SIZE):
        return ((y - GRID_OFFSET_Y) // CELL_SIZE, (x - GRID_OFFSET_X) // CELL_SIZE)
    return None


def draw_button(surface, rect, text, font, bg_color=BUTTON_COLOR, hover_color=BUTTON_HOVER,
                border_color=ACCENT_COLOR, text_color=TEXT_COLOR, border_radius=10, border_width=2):
    mx, my = pygame.mouse.get_pos()
    color = hover_color if rect.collidepoint(mx, my) else bg_color
    pygame.draw.rect(surface, color, rect, border_radius=border_radius)
    if border_width > 0 and border_color is not None:
        pygame.draw.rect(surface, border_color, rect, border_width, border_radius=border_radius)
    t_surf = font.render(text, True, text_color)
    surface.blit(t_surf, (rect.centerx - t_surf.get_width() // 2,
                          rect.centery - t_surf.get_height() // 2))


class Game:
    def __init__(self):
        self.state = "MENU"
        self.board = Board()
        self.difficulty = "Сложно"
        self.player_symbol = 'X'
        self.sound_enabled = True
        self.current_turn = 'X'
        self.game_over = False
        self.hover_cell = None
        self.ai_thinking = False
        self.ai_timer = 0
        self.ai_think_delay = 0.8
        self.piece_anims = {}
        self.wins = 0
        self.losses = 0
        self.draws = 0
        self.win_line_progress = 0.0
        self.particles = []
        self.shake_timer = 0
        self.stars = [Star() for _ in range(80)]
        self.reset()

    def reset(self):
        self.board.reset()
        self.game_over = False
        self.piece_anims.clear()
        self.ai_thinking = False
        self.ai_timer = 0
        self.win_line_progress = 0.0
        self.particles.clear()
        self.shake_timer = 0
        self.current_turn = 'X'
        if self.player_symbol == 'O':
            self.start_ai_turn()

    def get_ai_symbol(self):
        return 'O' if self.player_symbol == 'X' else 'X'

    def start_ai_turn(self):
        if not self.game_over and not self.ai_thinking:
            self.ai_thinking = True
            self.ai_timer = 0

    def execute_move(self, r, c, symbol):
        if self.board.make_move(r, c, symbol):
            self.piece_anims[(r, c)] = 0.0
            if self.sound_enabled and snd_click:
                snd_click.play()
            if self.board.winner:
                self.game_over = True
                self.ai_thinking = False
                self.win_line_progress = 0.0
                if self.board.winner == self.player_symbol:
                    self.wins += 1
                elif self.board.winner == self.get_ai_symbol():
                    self.losses += 1
                else:
                    self.draws += 1
                if self.board.win_line:
                    for _ in range(60):
                        cx = GRID_OFFSET_X + random.uniform(0, GRID_SIZE * CELL_SIZE)
                        cy = GRID_OFFSET_Y + random.uniform(0, GRID_SIZE * CELL_SIZE)
                        color = PLAYER_COLOR if self.board.winner == self.player_symbol else AI_COLOR
                        self.particles.append(Particle(cx, cy, color))
                if self.board.winner == self.player_symbol:
                    self.shake_timer = 20
                if self.sound_enabled:
                    if self.board.winner == self.player_symbol:
                        if snd_win:
                            snd_win.play()
                    elif self.board.winner == self.get_ai_symbol():
                        if snd_lose:
                            snd_lose.play()
                    else:
                        if snd_draw:
                            snd_draw.play()
            else:
                self.current_turn = self.get_ai_symbol() if symbol == self.player_symbol else self.player_symbol
                if self.current_turn == self.get_ai_symbol():
                    self.start_ai_turn()

    def update(self, dt):
        for k in list(self.piece_anims.keys()):
            self.piece_anims[k] += dt * 4.0
            if self.piece_anims[k] > 1.0:
                self.piece_anims[k] = 1.0
        if self.board.win_line and self.game_over and self.win_line_progress < 1.0:
            self.win_line_progress += dt * 2.0
            if self.win_line_progress > 1.0:
                self.win_line_progress = 1.0
        for p in self.particles[:]:
            p.update()
            if p.life <= 0:
                self.particles.remove(p)
        if self.shake_timer > 0:
            self.shake_timer -= 1
        for s in self.stars:
            s.update()
        if self.state == "PLAYING" and self.ai_thinking and not self.game_over:
            self.ai_timer += dt
            if self.ai_timer >= self.ai_think_delay:
                move = get_ai_move(self.board, self.difficulty, self.get_ai_symbol(), self.player_symbol)
                if move:
                    self.execute_move(move[0], move[1], self.get_ai_symbol())
                self.ai_thinking = False

    def draw(self, surface):
        offset = (0, 0)
        if self.shake_timer > 0:
            offset = (random.randint(-5, 5), random.randint(-5, 5))
        surface.fill(BG_COLOR)
        for i in range(0, WIDTH, 40):
            pygame.draw.line(surface, GRID_COLOR, (i, 0), (i, HEIGHT), 1)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surface, GRID_COLOR, (0, i), (WIDTH, i), 1)
        for s in self.stars:
            s.draw(surface)
        if self.state == "MENU":
            self.draw_menu(surface)
        elif self.state == "SETTINGS":
            self.draw_settings(surface)
        elif self.state in ("PLAYING", "PAUSED"):
            self.draw_game(surface, offset)

    def draw_menu(self, surface):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 100))
        surface.blit(overlay, (0, 0))
        title = font_title.render("КРЕСТИКИ-НОЛИКИ", True, PLAYER_COLOR)
        for dx in [-2, 2]:
            for dy in [-2, 2]:
                glow = font_title.render("КРЕСТИКИ-НОЛИКИ", True, (0, 100, 100))
                surface.blit(glow, (WIDTH // 2 - title.get_width() // 2 + dx, 60 + dy))
        surface.blit(title, (WIDTH // 2 - title.get_width() // 2, 60))
        score_rect = pygame.Rect(WIDTH // 2 - 180, 140, 360, 40)
        pygame.draw.rect(surface, (20, 25, 40), score_rect, border_radius=10)
        pygame.draw.rect(surface, ACCENT_COLOR, score_rect, 2, border_radius=10)
        score_text = font_small.render(
            f"Побед: {self.wins} | Поражений: {self.losses} | Ничьих: {self.draws}",
            True, TEXT_COLOR
        )
        surface.blit(score_text, (WIDTH // 2 - score_text.get_width() // 2, 150))

        draw_button(surface, pygame.Rect(WIDTH // 2 - 150, 220, 300, 60), "СТАРТ ИГРЫ", font_main)
        draw_button(surface, pygame.Rect(WIDTH // 2 - 150, 310, 300, 60), "НАСТРОЙКИ", font_main)
        draw_button(surface, pygame.Rect(WIDTH // 2 - 150, 400, 300, 60), "ВЫХОД", font_main,
                    bg_color=(80, 40, 40), hover_color=(100, 50, 50))

        draw_button(surface, pygame.Rect(WIDTH // 2 - 100, 500, 200, 40), "СБРОСИТЬ СЧЁТ",
                    font_small, bg_color=(50, 25, 25), hover_color=(80, 40, 40),
                    border_color=None, border_width=0, border_radius=8)

    def draw_settings(self, surface):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surface.blit(overlay, (0, 0))
        title = font_title.render("НАСТРОЙКИ", True, PLAYER_COLOR)
        surface.blit(title, (WIDTH // 2 - title.get_width() // 2, 100))

        settings = [
            (f"Сложность: {self.difficulty}", 220, "diff"),
            (f"Играть за: {self.player_symbol}", 290, "sym"),
            (f"Звук: {'ВКЛ' if self.sound_enabled else 'ВЫКЛ'}", 360, "snd"),
        ]
        for text_, y_pos, _action in settings:
            draw_button(surface, pygame.Rect(WIDTH // 2 - 200, y_pos, 400, 50), text_, font_main)
        draw_button(surface, pygame.Rect(WIDTH // 2 - 150, 500, 300, 50), "НАЗАД", font_main)

    def draw_game(self, surface, offset):
        ox, oy = offset
        pygame.draw.rect(surface, (20, 25, 40),
                         (GRID_OFFSET_X - 10 + ox, GRID_OFFSET_Y - 10 + oy,
                          GRID_SIZE * CELL_SIZE + 20, GRID_SIZE * CELL_SIZE + 20),
                         border_radius=15)
        pygame.draw.rect(surface, ACCENT_COLOR,
                         (GRID_OFFSET_X - 10 + ox, GRID_OFFSET_Y - 10 + oy,
                          GRID_SIZE * CELL_SIZE + 20, GRID_SIZE * CELL_SIZE + 20),
                         2, border_radius=15)
        title = font_title.render("КРЕСТИКИ-НОЛИКИ", True, PLAYER_COLOR)
        surface.blit(title, (WIDTH // 2 - title.get_width() // 2 + ox, 20 + oy))
        score_text = font_small.render(
            f"Победы: {self.wins} | Поражения: {self.losses} | Ничьи: {self.draws}",
            True, TEXT_COLOR
        )
        surface.blit(score_text, (WIDTH // 2 - score_text.get_width() // 2 + ox, 75 + oy))
        if not self.game_over:
            turn_text = "ТВОЙ ХОД" if self.current_turn == self.player_symbol else "ИИ ДУМАЕТ..."
            color = PLAYER_COLOR if self.current_turn == self.player_symbol else THINKING_COLOR
            if (self.current_turn == self.get_ai_symbol() and self.ai_thinking and
                    int(pygame.time.get_ticks() / 300) % 2 == 0):
                color = (100, 100, 100)
            surface.blit(font_small.render(turn_text, True, color),
                         (WIDTH // 2 - 60 + ox, 110 + oy))
        for i in range(1, GRID_SIZE):
            pygame.draw.line(surface, (60, 70, 100),
                             (GRID_OFFSET_X + i * CELL_SIZE + ox, GRID_OFFSET_Y + oy),
                             (GRID_OFFSET_X + i * CELL_SIZE + ox,
                              GRID_OFFSET_Y + GRID_SIZE * CELL_SIZE + oy), 4)
            pygame.draw.line(surface, (60, 70, 100),
                             (GRID_OFFSET_X + ox, GRID_OFFSET_Y + i * CELL_SIZE + oy),
                             (GRID_OFFSET_X + GRID_SIZE * CELL_SIZE + ox,
                              GRID_OFFSET_Y + i * CELL_SIZE + oy), 4)
        if (self.hover_cell and not self.game_over and
                self.current_turn == self.player_symbol and not self.ai_thinking):
            hr, hc = self.hover_cell
            if self.board.grid[hr][hc] is None:
                pygame.draw.rect(surface, (40, 50, 70),
                                 (GRID_OFFSET_X + hc * CELL_SIZE + ox,
                                  GRID_OFFSET_Y + hr * CELL_SIZE + oy,
                                  CELL_SIZE, CELL_SIZE))
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if self.board.grid[r][c]:
                    anim_progress = self.piece_anims.get((r, c), 1.0)
                    cell_center_x = GRID_OFFSET_X + c * CELL_SIZE + CELL_SIZE // 2 + ox
                    cell_center_y = GRID_OFFSET_Y + r * CELL_SIZE + CELL_SIZE // 2 + oy
                    if sprite_x and sprite_o:
                        sprite = sprite_x if self.board.grid[r][c] == 'X' else sprite_o
                        scaled_size = int((CELL_SIZE - 20) * anim_progress)
                        if scaled_size > 0:
                            scaled_sprite = pygame.transform.scale(sprite, (scaled_size, scaled_size))
                            rect = scaled_sprite.get_rect(center=(cell_center_x, cell_center_y))
                            surface.blit(scaled_sprite, rect)
                    else:
                        color = PLAYER_COLOR if self.board.grid[r][c] == self.player_symbol else AI_COLOR
                        if self.board.grid[r][c] == 'X':
                            offset_x = 30 * anim_progress
                            pygame.draw.line(surface, color,
                                             (cell_center_x - offset_x, cell_center_y - offset_x),
                                             (cell_center_x + offset_x, cell_center_y + offset_x),
                                             int(8 * anim_progress))
                            pygame.draw.line(surface, color,
                                             (cell_center_x + offset_x, cell_center_y - offset_x),
                                             (cell_center_x - offset_x, cell_center_y + offset_x),
                                             int(8 * anim_progress))
                        else:
                            radius = int(40 * anim_progress)
                            if radius > 2:
                                pygame.draw.circle(surface, color, (cell_center_x, cell_center_y),
                                                   radius, int(8 * anim_progress))
        if self.board.win_line and self.win_line_progress > 0:
            start = (GRID_OFFSET_X + self.board.win_line[0][1] * CELL_SIZE + CELL_SIZE // 2 + ox,
                     GRID_OFFSET_Y + self.board.win_line[0][0] * CELL_SIZE + CELL_SIZE // 2 + oy)
            end = (GRID_OFFSET_X + self.board.win_line[2][1] * CELL_SIZE + CELL_SIZE // 2 + ox,
                   GRID_OFFSET_Y + self.board.win_line[2][0] * CELL_SIZE + CELL_SIZE // 2 + oy)
            current_end = (start[0] + (end[0] - start[0]) * self.win_line_progress,
                           start[1] + (end[1] - start[1]) * self.win_line_progress)
            pygame.draw.line(surface, WIN_LINE_COLOR, start, current_end, 8)
        for p in self.particles:
            p.draw(surface)
        if self.game_over:
            if self.board.winner == "Draw":
                msg = "НИЧЬЯ!"
            elif self.board.winner == self.player_symbol:
                msg = "ТЫ ПОБЕДИЛ!"
            else:
                msg = "ПОБЕДИЛ ИИ!"
            status = font_main.render(msg, True, WIN_LINE_COLOR)
            surface.blit(status, (WIDTH // 2 - status.get_width() // 2, 630))
            draw_button(surface, pygame.Rect(WIDTH // 2 - 100, 680, 200, 50), "ЗАНОВО", font_main)
            draw_button(surface, pygame.Rect(WIDTH // 2 - 100, 740, 200, 40), "В МЕНЮ", font_small,
                        border_radius=8)

    def draw_paused(self, surface):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        pause_text = font_title.render("ПАУЗА", True, WIN_LINE_COLOR)
        surface.blit(pause_text, (WIDTH // 2 - pause_text.get_width() // 2, HEIGHT // 2 - 50))
        cont_text = font_small.render("ESC - Продолжить", True, TEXT_COLOR)
        surface.blit(cont_text, (WIDTH // 2 - cont_text.get_width() // 2, HEIGHT // 2 + 20))


def main():
    game = Game()
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if game.state == "PLAYING":
                    if game.game_over:
                        game.state = "MENU"
                    else:
                        game.state = "PAUSED"
                elif game.state == "PAUSED":
                    game.state = "PLAYING"
                elif game.state == "SETTINGS":
                    game.state = "MENU"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game.state == "MENU":
                    if pygame.Rect(WIDTH // 2 - 150, 220, 300, 60).collidepoint(event.pos):
                        game.reset()
                        game.state = "PLAYING"
                    elif pygame.Rect(WIDTH // 2 - 150, 310, 300, 60).collidepoint(event.pos):
                        game.state = "SETTINGS"
                    elif pygame.Rect(WIDTH // 2 - 150, 400, 300, 60).collidepoint(event.pos):
                        running = False
                    elif pygame.Rect(WIDTH // 2 - 100, 500, 200, 40).collidepoint(event.pos):
                        game.wins = game.losses = game.draws = 0
                elif game.state == "SETTINGS":
                    if pygame.Rect(WIDTH // 2 - 200, 220, 400, 50).collidepoint(event.pos):
                        diffs = ["Легко", "Средне", "Сложно"]
                        game.difficulty = diffs[(diffs.index(game.difficulty) + 1) % 3]
                    elif pygame.Rect(WIDTH // 2 - 200, 290, 400, 50).collidepoint(event.pos):
                        game.player_symbol = 'O' if game.player_symbol == 'X' else 'X'
                    elif pygame.Rect(WIDTH // 2 - 200, 360, 400, 50).collidepoint(event.pos):
                        game.sound_enabled = not game.sound_enabled
                    elif pygame.Rect(WIDTH // 2 - 150, 500, 300, 50).collidepoint(event.pos):
                        game.state = "MENU"
                elif game.state == "PLAYING":
                    if game.game_over:
                        if pygame.Rect(WIDTH // 2 - 100, 740, 200, 40).collidepoint(event.pos):
                            game.state = "MENU"
                        elif pygame.Rect(WIDTH // 2 - 100, 680, 200, 50).collidepoint(event.pos):
                            game.reset()
                    else:
                        cell = get_cell_from_pos(event.pos)
                        if cell:
                            r, c = cell
                            if (game.current_turn == game.player_symbol and
                                    not game.ai_thinking and
                                    game.board.grid[r][c] is None):
                                game.execute_move(r, c, game.player_symbol)
            if event.type == pygame.MOUSEMOTION and game.state == "PLAYING" and not game.game_over:
                game.hover_cell = get_cell_from_pos(event.pos)
        game.update(dt)
        if game.state == "PAUSED":
            game.draw_paused(screen)
        else:
            game.draw(screen)
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
