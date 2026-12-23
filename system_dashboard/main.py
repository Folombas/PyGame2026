import pygame
import sys
import os
import time
import subprocess
import signal

# --- Настройки ---
WIDTH, HEIGHT = 1000, 750
MIN_WIDTH, MIN_HEIGHT = 850, 650
FPS = 60

BG_COLOR = (18, 20, 26)
PANEL_COLOR = (28, 32, 40)
GRID_COLOR = (40, 45, 55)
TEXT_COLOR = (220, 225, 230)
ACCENT_COLOR = (0, 180, 255)
GREEN_COLOR = (50, 255, 100)
YELLOW_COLOR = (255, 220, 50)
NET_COLOR = (255, 100, 200)
RED_COLOR = (255, 80, 80)
HOVER_COLOR = (50, 60, 80)
SELECT_COLOR = (60, 80, 120)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Mint System Dashboard v4.0 (Interactive)")
clock = pygame.time.Clock()

font_title = pygame.font.SysFont("dejavusans", 32, bold=True)
font_main = pygame.font.SysFont("dejavusans", 22)
font_small = pygame.font.SysFont("dejavusans", 16)
font_mono = pygame.font.SysFont("monospace", 16)

# --- Системные метрики ---
def get_cpu_usage():
    try:
        with open('/proc/stat', 'r') as f: line = f.readline()
        parts = list(map(int, line.split()[1:9]))
        return sum(parts) - parts[3] - parts[4], sum(parts)
    except: return 0, 1

def get_ram_usage():
    try:
        meminfo = {}
        with open('/proc/meminfo', 'r') as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2: meminfo[parts[0][:-1]] = int(parts[1])
        return meminfo.get('MemTotal', 1) - meminfo.get('MemAvailable', 1), meminfo.get('MemTotal', 1)
    except: return 0, 1

def get_net_usage():
    try:
        rx, tx = 0, 0
        with open('/proc/net/dev', 'r') as f:
            for line in f.readlines()[2:]:
                parts = line.split()
                if parts[0] != 'lo:':
                    rx += int(parts[1]); tx += int(parts[9])
        return rx, tx
    except: return 0, 0

def get_top_processes():
    try:
        # Используем 'args' вместо 'comm', чтобы получить полный путь/команду
        result = subprocess.run(['ps', '-eo', 'pid,pcpu,pmem,args', '--sort=-pcpu'], capture_output=True, text=True)
        lines = result.stdout.strip().split('\n')
        procs = []
        for line in lines[1:8]: # Берем чуть больше, про запас для анимации
            parts = line.split(None, 3)
            if len(parts) == 4:
                procs.append({'pid': parts[0], 'cpu': float(parts[1]), 'ram': float(parts[2]), 'cmd': parts[3]})
        return procs
    except: return []

def format_bytes(b):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if b < 1024.0: return f"{b:.1f} {unit}"
        b /= 1024.0
    return f"{b:.1f} PB"

def format_speed(bps):
    if bps < 1024: return f"{bps:.0f} B/s"
    elif bps < 1024**2: return f"{bps/1024:.1f} KB/s"
    else: return f"{bps/1024**2:.1f} MB/s"

# --- Класс строки таблицы (для анимации) ---
class ProcessRow:
    def __init__(self, data, target_y):
        self.data = data
        self.pid = data['pid']
        self.cpu = data['cpu']
        self.ram = data['ram']
        self.cmd = data['cmd']
        
        self.target_y = target_y
        self.current_y = target_y # Начальная позиция
        self.alpha = 255 # Для анимации смерти
        self.is_dying = False

    def update_animation(self):
        # Плавное скольжение к целевой позиции
        self.current_y += (self.target_y - self.current_y) * 0.2
        
        if self.is_dying:
            self.alpha -= 15 # Скорость исчезновения
            if self.alpha < 0: self.alpha = 0

    def draw(self, surface, x, width, is_selected, is_hovered):
        if self.is_dying and self.alpha <= 0:
            return

        row_rect = pygame.Rect(x + 15, self.current_y - 2, width - 30, 25)
        if is_selected:
            pygame.draw.rect(surface, SELECT_COLOR, row_rect, border_radius=5)
        elif is_hovered:
            pygame.draw.rect(surface, HOVER_COLOR, row_rect, border_radius=5)

        # Рисуем текст с учетом прозрачности (альфа)
        text_surf_pid = font_mono.render(self.pid, True, TEXT_COLOR)
        cpu_color = RED_COLOR if self.cpu > 50.0 else GREEN_COLOR
        text_surf_cpu = font_mono.render(f"{self.cpu:.1f}", True, cpu_color)
        text_surf_ram = font_mono.render(f"{self.ram:.1f}", True, TEXT_COLOR)
        cmd_str = self.cmd[:50] + "..." if len(self.cmd) > 50 else self.cmd
        text_surf_cmd = font_mono.render(cmd_str, True, TEXT_COLOR)

        # Если умирает - применяем альфу
        if self.is_dying:
            text_surf_pid.set_alpha(self.alpha)
            text_surf_cpu.set_alpha(self.alpha)
            text_surf_ram.set_alpha(self.alpha)
            text_surf_cmd.set_alpha(self.alpha)

        surface.blit(text_surf_pid, (x + 20, self.current_y))
        surface.blit(text_surf_cpu, (x + 100, self.current_y))
        surface.blit(text_surf_ram, (x + 180, self.current_y))
        surface.blit(text_surf_cmd, (x + 260, self.current_y))

# --- Дашборд ---
class Dashboard:
    def __init__(self):
        self.cpu_history = [0] * 60
        self.ram_history = [0] * 60
        
        self.cpu_busy, self.cpu_total = get_cpu_usage()
        self.ram_used, self.ram_total = get_ram_usage()
        self.prev_net_rx, self.prev_net_tx = get_net_usage()
        self.net_rx_speed = self.net_tx_speed = 0
        
        self.rows = [] # Список объектов ProcessRow
        self.last_update = time.time()
        
        # Сортировка
        self.sort_col = 'cpu' # 'pid', 'cpu', 'ram', 'cmd'
        self.sort_rev = True  # По убыванию
        
        self.my_pid = str(os.getpid())
        self.selected_pid = None
        self.hover_idx = -1
        self.status_msg = ""
        self.status_timer = 0

    def update_stats(self):
        now = time.time()
        dt = now - self.last_update
        if dt <= 0: dt = 1
        self.last_update = now

        new_busy, new_total = get_cpu_usage()
        d_total = new_total - self.cpu_total
        self.cpu_history.append((new_busy - self.cpu_busy) / d_total * 100 if d_total > 0 else 0)
        self.cpu_history.pop(0)
        self.cpu_busy, self.cpu_total = new_busy, new_total

        self.ram_used, self.ram_total = get_ram_usage()
        self.ram_history.append((self.ram_used / self.ram_total) * 100 if self.ram_total > 0 else 0)
        self.ram_history.pop(0)

        new_rx, new_tx = get_net_usage()
        self.net_rx_speed = max(0, (new_rx - self.prev_net_rx) / dt)
        self.net_tx_speed = max(0, (new_tx - self.prev_net_tx) / dt)
        self.prev_net_rx, self.prev_net_tx = new_rx, new_tx

        raw_procs = get_top_processes()
        
        # Логика обновления строк с сохранением анимации
        new_rows = []
        for i, p in enumerate(raw_procs):
            # Ищем, была ли уже такая строка
            existing = next((r for r in self.rows if r.pid == p['pid'] and not r.is_dying), None)
            if existing:
                # Обновляем данные, но сохраняем текущую визуальную позицию для анимации
                existing.cpu = p['cpu']
                existing.ram = p['ram']
                new_rows.append(existing)
            else:
                # Новая строка (появляется снизу или сверху)
                new_rows.append(ProcessRow(p, 0)) 
                
        # Убитые процессы, которых больше нет в списке ps, начинаем анимировать
        for r in self.rows:
            if r not in new_rows and not r.is_dying:
                r.is_dying = True
                new_rows.append(r) # Оставляем для анимации

        # Сортировка
        if self.sort_col == 'pid': new_rows.sort(key=lambda r: int(r.pid), reverse=self.sort_rev)
        elif self.sort_col == 'cpu': new_rows.sort(key=lambda r: r.cpu, reverse=self.sort_rev)
        elif self.sort_col == 'ram': new_rows.sort(key=lambda r: r.ram, reverse=self.sort_rev)
        elif self.sort_col == 'cmd': new_rows.sort(key=lambda r: r.cmd.lower(), reverse=self.sort_rev)

        self.rows = new_rows
        if self.status_timer > 0: self.status_timer -= 1

    def handle_kill(self):
        if not self.selected_pid: return
        pid = int(self.selected_pid)
        
        if str(pid) == self.my_pid:
            self.status_msg, self.status_timer = "Error: Can't kill dashboard!", 3
            return
        if pid <= 1:
            self.status_msg, self.status_timer = "Error: Can't kill system process!", 3
            return

        try:
            os.kill(pid, signal.SIGTERM)
            self.status_msg = f"Killed PID {pid}!"
            self.status_timer = 3
            # Помечаем строку для анимации смерти
            for r in self.rows:
                if r.pid == str(pid):
                    r.is_dying = True
            self.selected_pid = None
        except PermissionError:
            self.status_msg, self.status_timer = f"Permission denied for {pid}", 3
        except Exception as e:
            self.status_msg, self.status_timer = f"Error: {str(e)}", 3

    def draw(self, surface, mouse_pos):
        surface.fill(BG_COLOR)
        w, h = surface.get_size()
        padding, sidebar_w, spacing = 40, 280, 20

        # Заголовок и FPS
        surface.blit(font_title.render("Mint Dashboard v4.0", True, ACCENT_COLOR), (padding, 30))
        fps_text = font_small.render(f"FPS: {int(clock.get_fps())} | F11: Fullscreen | ESC: Exit", True, (100, 100, 100))
        surface.blit(fps_text, fps_text.get_rect(topright=(w - padding, 45)))

        # Графики
        process_panel_h = 240
        chart_h = (h - 150 - 40 - process_panel_h - spacing - spacing) // 2
        chart_w = w - (padding * 2) - sidebar_w - spacing

        def draw_chart(x, y, width, height, data, color, label, val_text):
            surface.blit(font_main.render(label, True, TEXT_COLOR), (x, y - 30))
            surface.blit(font_small.render(val_text, True, color), font_small.render(val_text, True, color).get_rect(topright=(x + width, y - 25)))
            pygame.draw.rect(surface, PANEL_COLOR, (x, y, width, height))
            for i in range(1, 4): pygame.draw.line(surface, GRID_COLOR, (x, y + (height//4)*i), (x + width, y + (height//4)*i), 1)
            points = [(x + i * (width/(len(data)-1)), y + height - (v/100*height)) for i, v in enumerate(data)]
            if len(points) > 1: pygame.draw.lines(surface, color, False, points, 3)

        draw_chart(padding, 120, chart_w, chart_h, self.cpu_history, ACCENT_COLOR, "CPU Usage", f"{self.cpu_history[-1]:.1f}%")
        ram_y = 120 + chart_h + spacing + 30
        draw_chart(padding, ram_y, chart_w, chart_h, self.ram_history, GREEN_COLOR, "RAM Usage", f"{format_bytes(self.ram_used*1024)} / {format_bytes(self.ram_total*1024)}")

        # --- Таблица процессов ---
        process_y = ram_y + chart_h + spacing
        pygame.draw.rect(surface, PANEL_COLOR, (padding, process_y, chart_w, process_panel_h), border_radius=10)
        
        # Кнопка KILL
        kill_btn_rect = pygame.Rect(padding + chart_w - 150, process_y + 15, 130, 30)
        if self.selected_pid:
            pygame.draw.rect(surface, RED_COLOR, kill_btn_rect, border_radius=5)
            k_text = font_small.render("KILL SELECTED", True, (255, 255, 255))
            surface.blit(k_text, (kill_btn_rect.centerx - k_text.get_width()//2, kill_btn_rect.centery - k_text.get_height()//2))
        else:
            pygame.draw.rect(surface, (50, 50, 60), kill_btn_rect, border_radius=5)
            k_text = font_small.render("KILL SELECTED", True, (100, 100, 100))
            surface.blit(k_text, (kill_btn_rect.centerx - k_text.get_width()//2, kill_btn_rect.centery - k_text.get_height()//2))

        # Заголовки таблицы (интерактивные для сортировки)
        header_y = process_y + 55
        headers = [("PID", 20, 'pid'), ("CPU%", 100, 'cpu'), ("RAM%", 180, 'ram'), ("COMMAND", 260, 'cmd')]
        for text, x_off, col_key in headers:
            color = ACCENT_COLOR if self.sort_col == col_key else (150, 150, 160)
            header_surf = font_mono.render(text, True, color)
            header_rect = header_surf.get_rect(topleft=(padding + x_off, header_y))
            
            # Стрелочка сортировки
            if self.sort_col == col_key:
                arrow = " v" if self.sort_rev else " ^"
                header_surf = font_mono.render(text + arrow, True, color)
                
            surface.blit(header_surf, header_rect)
            # Возвращаем rect для обработки кликов
            if col_key == 'pid': pid_rect = header_rect
            elif col_key == 'cpu': cpu_rect = header_rect
            elif col_key == 'ram': ram_rect = header_rect
            elif col_key == 'cmd': cmd_rect = header_rect

        pygame.draw.line(surface, GRID_COLOR, (padding + 20, header_y + 25), (padding + chart_w - 20, header_y + 25), 1)

        # Отрисовка строк и поиск наведения
        row_y_start = header_y + 35
        self.hover_idx = -1
        tooltip_data = None

        for i, r in enumerate(self.rows):
            # Целевая позиция (только для живых строк, убитые остаются на месте)
            if not r.is_dying:
                r.target_y = row_y_start + i * 30
            
            r.update_animation()
            
            # Проверка наведения мыши
            row_rect = pygame.Rect(padding + 15, r.current_y - 2, chart_w - 30, 25)
            is_hovered = row_rect.collidepoint(mouse_pos) and not r.is_dying
            if is_hovered:
                self.hover_idx = i
                tooltip_data = r

            is_selected = (r.pid == self.selected_pid)
            r.draw(surface, padding, chart_w, is_selected, is_hovered)

        # Отрисовка тултипа (поверх всего)
        if tooltip_data and not tooltip_data.is_dying:
            tip_text = f"PID: {tooltip_data.pid} | {tooltip_data.cmd}"
            if len(tip_text) > 80: tip_text = tip_text[:77] + "..."
            tip_surf = font_small.render(tip_text, True, (255, 255, 255))
            
            # Позиция тултипа (над мышкой)
            tip_x = min(mouse_pos[0] + 15, w - tip_surf.get_width() - 10)
            tip_y = max(mouse_pos[1] - 30, 10)
            
            tip_bg = pygame.Surface((tip_surf.get_width() + 10, tip_surf.get_height() + 10))
            tip_bg.fill((10, 10, 15))
            tip_bg.set_alpha(230)
            surface.blit(tip_bg, (tip_x, tip_y))
            surface.blit(tip_surf, (tip_x + 5, tip_y + 5))

        # Статус
        if self.status_timer > 0:
            msg_surf = font_main.render(self.status_msg, True, YELLOW_COLOR)
            surface.blit(msg_surf, (padding, h - 40))

        # Правая панель (сеть и диск) - без изменений
        right_x = w - sidebar_w - padding
        pygame.draw.rect(surface, PANEL_COLOR, (right_x, 120, sidebar_w, h - 160), border_radius=10)
        surface.blit(font_main.render("Network Speed", True, TEXT_COLOR), (right_x + 20, 140))
        surface.blit(font_small.render("Download", True, (150, 150, 160)), (right_x + 20, 190))
        surface.blit(font_main.render(format_speed(self.net_rx_speed), True, NET_COLOR), (right_x + 20, 210))
        surface.blit(font_small.render("Upload", True, (150, 150, 160)), (right_x + 20, 260))
        surface.blit(font_main.render(format_speed(self.net_tx_speed), True, YELLOW_COLOR), (right_x + 20, 280))
        
        surface.blit(font_main.render("Disk Usage (/)", True, TEXT_COLOR), (right_x + 20, 360))
        try:
            st = os.statvfs('/')
            total, free = st.f_frsize * st.f_blocks, st.f_frsize * st.f_bavail
            pct = ((total - free) / total) * 100
            bar_w = sidebar_w - 40
            pygame.draw.rect(surface, (15, 18, 25), (right_x + 20, 400, bar_w, 20), border_radius=5)
            pygame.draw.rect(surface, YELLOW_COLOR, (right_x + 20, 400, bar_w * (pct/100), 20), border_radius=5)
            surface.blit(font_small.render(f"{format_bytes(total - free)} / {format_bytes(total)}", True, TEXT_COLOR), (right_x + 20, 430))
        except: pass

        return pid_rect, cpu_rect, ram_rect, cmd_rect, kill_btn_rect, process_y, row_y_start

def main():
    global screen
    dashboard = Dashboard()
    running, fullscreen, update_timer = True, False, 0
    
    while running:
        dt = clock.tick(FPS) / 1000.0
        update_timer += dt
        mouse_pos = pygame.mouse.get_pos()
        
        # Отрисовка возвращает Rects для кликов
        pid_r, cpu_r, ram_r, cmd_r, kill_r, proc_y, row_y_start = dashboard.draw(screen, mouse_pos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: running = False
                if event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    screen = pygame.display.set_mode((0, 0) if fullscreen else (WIDTH, HEIGHT), pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
                if event.key == pygame.K_k: dashboard.handle_kill()
            
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Клик по заголовкам (сортировка)
                if pid_r.collidepoint(event.pos): dashboard.sort_col, dashboard.sort_rev = 'pid', not dashboard.sort_rev if dashboard.sort_col == 'pid' else True
                elif cpu_r.collidepoint(event.pos): dashboard.sort_col, dashboard.sort_rev = 'cpu', not dashboard.sort_rev if dashboard.sort_col == 'cpu' else True
                elif ram_r.collidepoint(event.pos): dashboard.sort_col, dashboard.sort_rev = 'ram', not dashboard.sort_rev if dashboard.sort_col == 'ram' else True
                elif cmd_r.collidepoint(event.pos): dashboard.sort_col, dashboard.sort_rev = 'cmd', not dashboard.sort_rev if dashboard.sort_col == 'cmd' else True
                
                # Клик по кнопке Kill
                elif kill_r.collidepoint(event.pos): dashboard.handle_kill()
                
                # Клик по строке процесса
                elif event.pos[1] > row_y_start:
                    clicked_row = (event.pos[1] - row_y_start) // 30
                    if 0 <= clicked_row < len(dashboard.rows):
                        r = dashboard.rows[clicked_row]
                        if not r.is_dying:
                            dashboard.selected_pid = r.pid if dashboard.selected_pid != r.pid else None

            if event.type == pygame.VIDEORESIZE and not fullscreen:
                screen = pygame.display.set_mode((max(MIN_WIDTH, event.w), max(MIN_HEIGHT, event.h)), pygame.RESIZABLE)

        if update_timer >= 1.0:
            dashboard.update_stats()
            update_timer = 0

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
