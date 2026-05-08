import pygame
import pygame.gfxdraw
import sys
import math
import threading
import time
import random
from datetime import datetime

# Pygame initialization
pygame.init()
infoObject = pygame.display.Info()
WIDTH, HEIGHT = int(infoObject.current_w * 0.95), int(infoObject.current_h * 0.95)
FPS = 60

# Colors
BACKGROUND = (18, 18, 28)
WHITE = (250, 250, 250)
BLACK = (15, 15, 15)
GRAY = (110, 110, 120)      
YELLOW = (255, 200, 50)      
GREEN = (40, 210, 100)       
RED = (240, 60, 60)         
CYAN = (50, 230, 255)        
TABLE_COLOR = (100, 60, 45) 
TEXT_COLOR = (240, 240, 240)
HIGHLIGHT = (180, 180, 255)
PANEL_BG = (30, 32, 45, 210)

# Fonts
try:
    font = pygame.font.SysFont("sourcesanspro,sourcesans3,sourcesans,segoeui,arial", 20)
    title_font = pygame.font.SysFont("sourcesanspro,sourcesans3,sourcesans,segoeui,arial", 44, bold=True)
    small_font = pygame.font.SysFont("sourcesanspro,sourcesans3,sourcesans,segoeui,arial", 16)
    log_font = pygame.font.SysFont("consolas,couriernew", 13)
except:
    font = pygame.font.Font(None, 24)
    title_font = pygame.font.Font(None, 46)
    small_font = pygame.font.Font(None, 18)
    log_font = pygame.font.Font(None, 14)

# States
THINKING = 0
HUNGRY = 1
EATING = 2
DEAD = 3

state_colors = {
    THINKING: GRAY,
    HUNGRY: YELLOW,
    EATING: GREEN,
    DEAD: (150, 40, 40)
}

def log_msg(sim_state, msg, color=WHITE):
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-4]
    sim_state['logs'].append((f"[{ts}] {msg}", color))
    if len(sim_state['logs']) > 14:
        sim_state['logs'].pop(0)

def draw_aa_circle(surface, color, x, y, radius, width=0):
    x, y = int(x), int(y)
    if width == 0:
        pygame.gfxdraw.filled_circle(surface, x, y, radius, color)
        pygame.gfxdraw.aacircle(surface, x, y, radius, color)
    else:
        pygame.draw.circle(surface, color, (x, y), radius, width)
        pygame.gfxdraw.aacircle(surface, x, y, radius, color)
        if radius - width > 0:
            pygame.gfxdraw.aacircle(surface, x, y, radius - width + 1, color)

def draw_arrow(surface, color, start, end, width=2, arrow_size=6):
    pygame.draw.line(surface, color, start, end, width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    p1 = (end[0] - arrow_size * math.cos(angle - math.pi/6), end[1] - arrow_size * math.sin(angle - math.pi/6))
    p2 = (end[0] - arrow_size * math.cos(angle + math.pi/6), end[1] - arrow_size * math.sin(angle + math.pi/6))
    pygame.draw.polygon(surface, color, [end, p1, p2])

class Philosopher(threading.Thread):
    def __init__(self, index, sim_state):
        super().__init__(daemon=True)
        self.index = index
        self.sim_state = sim_state
        self.running = True
        self.eat_count = 0

    def run(self):
        while self.running:
            while self.sim_state['paused'] and self.running:
                time.sleep(0.1)

            if not self.running: break
            mode = self.sim_state['mode']
            num_p = self.sim_state['num_philosophers']
            
            # 1. THINKING STATE
            self.sim_state['states'][self.index] = THINKING
            self.sim_state['patience'][self.index] = 1.0
            self.sim_state['forks_requested'][self.index] = [-1, -1]
            
            should_log = (self.index == 0 or (mode == 'STARVATION' and self.index == 1))
            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Switching to THINKING", GRAY)
            
            if mode == 'MANUAL':
                while not self.sim_state['manual_hungry'][self.index] and self.running and self.sim_state['mode'] == mode:
                    if self.sim_state['paused']: time.sleep(0.1); continue
                    time.sleep(0.05)
                self.sim_state['manual_hungry'][self.index] = False
                think_time = 0.0
            elif mode == 'DEADLOCK':
                think_time = 0.0 
            elif mode == 'STARVATION' and self.index in [0, 2]:
                think_time = 0.0 
            elif mode == 'STARVATION' and self.index == 1:
                think_time = 0.1 
            else:
                think_time = random.uniform(1.0, 3.0)
            
            elapsed = 0
            while elapsed < think_time and self.running and self.sim_state['mode'] == mode:
                if self.sim_state['paused']:
                    time.sleep(0.1)
                    continue
                dt = 0.1 / self.sim_state['time_scale']
                time.sleep(dt)
                elapsed += 0.1
                
            if not self.running: break

            # 2. HUNGRY STATE
            self.sim_state['states'][self.index] = HUNGRY
            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Switching to HUNGRY", YELLOW)
            hunger_start = time.time()
            
            left_idx = self.index
            right_idx = (self.index + 1) % num_p
            left_fork = self.sim_state['forks'][left_idx]
            right_fork = self.sim_state['forks'][right_idx]

            got_both_waiter = False
            
            if mode == 'WAITER':
                while self.running and self.sim_state['mode'] == mode:
                    if self.sim_state['paused']:
                        time.sleep(0.1)
                        continue
                        
                    wait_t = time.time() - hunger_start
                    p = max(0.0, 1.0 - (wait_t / (self.sim_state['max_patience'] / self.sim_state['time_scale'])))
                    self.sim_state['patience'][self.index] = p
                    if p <= 0.0:
                        self.sim_state['states'][self.index] = DEAD
                        if should_log: log_msg(self.sim_state, f"Thread P{self.index}: DIED OF STARVATION!", RED)
                        self.sim_state['forks_requested'][self.index] = [-1, -1]
                        break
                    
                    self.sim_state['forks_requested'][self.index] = [left_idx, right_idx]
                    
                    if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Requesting Waiter Lock...", WHITE)
                    with self.sim_state['waiter_lock']:
                        if left_fork.acquire(blocking=False):
                            if right_fork.acquire(blocking=False):
                                self.sim_state['forks_held'][left_idx] = self.index
                                self.sim_state['forks_held'][right_idx] = self.index
                                self.sim_state['forks_requested'][self.index] = [-1, -1]
                                got_both_waiter = True
                                if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Waiter granted permission.", GREEN)
                            else:
                                left_fork.release()
                    
                    if got_both_waiter:
                        break
                    else:
                        if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Waiter denied. Waiting.", RED)
                        time.sleep(0.5 / self.sim_state['time_scale'])
                        
                if not self.running or self.sim_state['mode'] != mode:
                    continue
                    
            else:
                if mode in ['AVOID_DEADLOCK', 'STARVATION']:
                    if self.index % 2 == 0:
                        first_fork, first_idx = left_fork, left_idx
                        second_fork, second_idx = right_fork, right_idx
                    else:
                        first_fork, first_idx = right_fork, right_idx
                        second_fork, second_idx = left_fork, left_idx
                else:
                    first_fork, first_idx = left_fork, left_idx
                    second_fork, second_idx = right_fork, right_idx

                is_timid = (mode == 'STARVATION' and self.index == 1)
                acq_timeout = 0.05 if is_timid else 0.5

                success_both = False
                while self.running and self.sim_state['mode'] == mode and not success_both:
                    got_first = False
                    while self.running and self.sim_state['mode'] == mode:
                        if self.sim_state['paused']:
                            time.sleep(0.1)
                            continue
                            
                        wait_t = time.time() - hunger_start
                        p = max(0.0, 1.0 - (wait_t / (self.sim_state['max_patience'] / self.sim_state['time_scale'])))
                        self.sim_state['patience'][self.index] = p
                        if p <= 0.0:
                            self.sim_state['states'][self.index] = DEAD
                            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: DIED OF STARVATION!", RED)
                            self.sim_state['forks_requested'][self.index][0] = -1
                            break
                        
                        if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Attempting Fork {first_idx}", WHITE)
                        self.sim_state['forks_requested'][self.index][0] = first_idx
                        if first_fork.acquire(timeout=acq_timeout):
                            self.sim_state['forks_requested'][self.index][0] = -1
                            self.sim_state['forks_held'][first_idx] = self.index
                            got_first = True
                            break
                        if is_timid: break
                    
                    if not got_first:
                        if self.sim_state['states'][self.index] == DEAD:
                            break
                        if is_timid:
                            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Timid yield (Failed F{first_idx})", RED)
                            time.sleep(0.5 / self.sim_state['time_scale']) 
                        continue
                    
                    if mode == 'DEADLOCK' or mode == 'MANUAL':
                        elapsed = 0
                        while elapsed < 2.0 and self.running:
                            if self.sim_state['paused']: time.sleep(0.1); continue
                            time.sleep(0.1 / self.sim_state['time_scale'])
                            elapsed += 0.1
                    else:
                        time.sleep(0.05 / self.sim_state['time_scale'])
                        
                    if not self.running or self.sim_state['mode'] != mode:
                        self.sim_state['forks_held'][first_idx] = -1
                        first_fork.release()
                        break
                        
                    got_second = False
                    while self.running and self.sim_state['mode'] == mode:
                        if self.sim_state['paused']:
                            time.sleep(0.1)
                            continue
                            
                        wait_t = time.time() - hunger_start
                        p = max(0.0, 1.0 - (wait_t / (self.sim_state['max_patience'] / self.sim_state['time_scale'])))
                        self.sim_state['patience'][self.index] = p
                        if p <= 0.0:
                            self.sim_state['states'][self.index] = DEAD
                            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: DIED OF STARVATION!", RED)
                            self.sim_state['forks_requested'][self.index][1] = -1
                            break
                        
                        if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Attempting Fork {second_idx}", WHITE)
                        self.sim_state['forks_requested'][self.index][1] = second_idx
                        if second_fork.acquire(timeout=acq_timeout):
                            self.sim_state['forks_requested'][self.index][1] = -1
                            self.sim_state['forks_held'][second_idx] = self.index
                            got_second = True
                            break
                        if is_timid: break
                    
                    if not got_second:
                        self.sim_state['forks_held'][first_idx] = -1
                        first_fork.release()
                        self.sim_state['forks_requested'][self.index][1] = -1
                        if self.sim_state['states'][self.index] == DEAD:
                            break
                        if is_timid:
                            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Timid yield (Failed F{second_idx})", RED)
                            time.sleep(1.0 / self.sim_state['time_scale']) 
                        continue
                        
                    success_both = True

                if not success_both and self.sim_state['states'][self.index] != DEAD:
                    continue

            if self.sim_state['states'][self.index] == DEAD:
                while self.running and self.sim_state['mode'] == mode:
                    time.sleep(0.5)
                continue

            # Record Wait Time
            wait_t = time.time() - hunger_start
            self.sim_state['wait_times'][self.index] += wait_t

            # 3. EATING STATE
            self.sim_state['states'][self.index] = EATING
            self.eat_count += 1
            self.sim_state['total_meals'] += 1
            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Entered Critical Section (Eating)!", GREEN)
            
            if mode == 'STARVATION' and self.index in [0, 2]:
                eat_time = random.uniform(3.0, 5.0) 
            else:
                eat_time = random.uniform(1.0, 2.0)
                
            elapsed = 0
            while elapsed < eat_time and self.running and self.sim_state['mode'] == mode:
                if self.sim_state['paused']:
                    time.sleep(0.1)
                    continue
                dt = 0.05
                time.sleep(dt / self.sim_state['time_scale'])
                elapsed += dt
                self.sim_state['eating_progress'][self.index] = max(0.0, 1.0 - (elapsed / eat_time))
                
            self.sim_state['eating_progress'][self.index] = 0.0

            # Put down forks
            if mode == 'WAITER':
                self.sim_state['forks_held'][right_idx] = -1
                right_fork.release()
                self.sim_state['forks_held'][left_idx] = -1
                left_fork.release()
            else:
                self.sim_state['forks_held'][second_idx] = -1
                second_fork.release()
                self.sim_state['forks_held'][first_idx] = -1
                first_fork.release()
            
            if should_log: log_msg(self.sim_state, f"Thread P{self.index}: Released Locks", CYAN)

def setup_simulation(sim_state, num):
    if 'philosophers' in sim_state:
        for p in sim_state['philosophers']:
            p.running = False
        for p in sim_state['philosophers']:
            p.join(timeout=0.2)
            
    sim_state['num_philosophers'] = num
    sim_state['forks'] = [threading.Lock() for _ in range(num)]
    sim_state['states'] = [THINKING] * num
    sim_state['forks_held'] = [-1] * num
    sim_state['eating_progress'] = [0.0] * num
    sim_state['wait_times'] = [0.0] * num
    sim_state['waiter_lock'] = threading.Lock()
    sim_state['total_meals'] = 0
    sim_state['start_time'] = time.time()
    
    sim_state['manual_hungry'] = [False] * num
    sim_state['patience'] = [1.0] * num
    sim_state['forks_requested'] = [[-1, -1] for _ in range(num)]
    
    log_msg(sim_state, f"System Init: {num} Philosophers", HIGHLIGHT)
    
    philosophers = []
    for i in range(num):
        p = Philosopher(i, sim_state)
        philosophers.append(p)
        p.start()
        
    sim_state['philosophers'] = philosophers

def draw_panel(surface, rect, title=""):
    shadow_offset = 8
    shadow = pygame.Surface((rect.w + shadow_offset*2, rect.h + shadow_offset*2), pygame.SRCALPHA)
    for i in range(5):
        alpha = 50 - i * 10
        pygame.draw.rect(shadow, (0, 0, 0, alpha), (shadow_offset - i, shadow_offset - i, rect.w + i*2, rect.h + i*2), border_radius=20 + i)
    surface.blit(shadow, (rect.x - shadow_offset, rect.y - shadow_offset + 5))
    
    panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=18)
    pygame.draw.rect(panel, (255, 255, 255, 30), panel.get_rect(), 2, border_radius=18) 
    surface.blit(panel, (rect.x, rect.y))
    
    if title:
        t = font.render(title, True, (245, 245, 255))
        surface.blit(t, (rect.x + 20, rect.y + 15))
        line_surf = pygame.Surface((rect.w - 40, 2), pygame.SRCALPHA)
        pygame.draw.rect(line_surf, (255, 255, 255, 40), line_surf.get_rect())
        surface.blit(line_surf, (rect.x + 20, rect.y + 45))

def main():
    global WIDTH, HEIGHT
    # Enabled Double Buffering for better hardware acceleration & graphics performance
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE | pygame.DOUBLEBUF)
    pygame.display.set_caption("Dining Philosophers Simulator Pro")
    clock = pygame.time.Clock()

    sim_state = {
        'mode': 'AVOID_DEADLOCK',
        'paused': True,
        'time_scale': 1.0,
        'max_patience': 5.0,
        'logs': []
    }
    setup_simulation(sim_state, 5)

    def ui_button(text, rect, default_col, active_col, text_col=WHITE):
        is_hover = rect.collidepoint(mouse_pos)
        col = active_col if is_hover else default_col
        shadow_rect = rect.copy()
        shadow_rect.y += 3
        pygame.draw.rect(screen, (0, 0, 0, 100), shadow_rect, border_radius=10)
        pygame.draw.rect(screen, col, rect, border_radius=10)
        pygame.draw.rect(screen, (255, 255, 255, 50), rect, 2, border_radius=10)
        ts = small_font.render(text, True, text_col)
        screen.blit(ts, (rect.x + rect.w//2 - ts.get_width()//2, rect.y + rect.h//2 - ts.get_height()//2))
        return is_hover and mouse_clicked

    running = True
    while running:
        mouse_clicked = False
        click_pos = None
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                WIDTH, HEIGHT = event.w, event.h
                screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE | pygame.DOUBLEBUF)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_clicked = True
                click_pos = event.pos
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    sim_state['paused'] = not sim_state['paused']
                    log_msg(sim_state, "Paused" if sim_state['paused'] else "Resumed", HIGHLIGHT)

        bg_surface = pygame.Surface((1, 2))
        bg_surface.set_at((0, 0), (18, 18, 28))
        bg_surface.set_at((0, 1), (10, 10, 15))
        scaled_bg = pygame.transform.smoothscale(bg_surface, (WIDTH, HEIGHT))
        screen.blit(scaled_bg, (0, 0))
        
        mouse_pos = pygame.mouse.get_pos()
        
        LEFT_PANEL_W = 320
        RIGHT_PANEL_W = 460
        MARGIN = 20
        
        table_area_w = max(400, WIDTH - LEFT_PANEL_W - RIGHT_PANEL_W - MARGIN * 4)
        table_area_h = max(400, HEIGHT - 150)
        center_x = LEFT_PANEL_W + MARGIN * 2 + table_area_w // 2
        center_y = HEIGHT // 2 + 30
        table_radius = min(table_area_w, table_area_h) // 2 - 120
        if table_radius < 80: table_radius = 80
        phil_radius = 35 
        num_p = sim_state['num_philosophers']

        # Position Calculations
        phil_positions = []
        for i in range(num_p):
            angle = (i * (2 * math.pi / num_p)) - (math.pi / 2)
            px = int(center_x + (table_radius + 90) * math.cos(angle))
            py = int(center_y + (table_radius + 90) * math.sin(angle))
            phil_positions.append((px, py))

        # Handle manual mode clicks
        if sim_state['mode'] == 'MANUAL' and click_pos:
            for i, pos in enumerate(phil_positions):
                if math.hypot(click_pos[0] - pos[0], click_pos[1] - pos[1]) < phil_radius:
                    if sim_state['states'][i] == THINKING:
                        sim_state['manual_hungry'][i] = True

        title_text = title_font.render("Dining Philosophers", True, WHITE)
        glow_text = title_font.render("Dining Philosophers", True, (0, 150, 255))
        screen.blit(glow_text, (WIDTH//2 - title_text.get_width()//2, 22))
        screen.blit(title_text, (WIDTH//2 - title_text.get_width()//2, 20))

        # === LEFT PANEL: CONTROLS ===
        left_panel_rect = pygame.Rect(MARGIN, MARGIN + 60, LEFT_PANEL_W, HEIGHT - MARGIN*2 - 60)
        draw_panel(screen, left_panel_rect, "Control Panel")
        
        pb_rect = pygame.Rect(left_panel_rect.x + 20, left_panel_rect.y + 60, left_panel_rect.w - 40, 45)
        pb_text = "START SIMULATION" if sim_state['paused'] else "PAUSE SIMULATION"
        pb_col = (45, 180, 100) if sim_state['paused'] else (220, 70, 70)
        if ui_button(pb_text, pb_rect, pb_col, (min(pb_col[0]+30,255), min(pb_col[1]+30,255), min(pb_col[2]+30,255))):
            sim_state['paused'] = not sim_state['paused']
            log_msg(sim_state, "Paused" if sim_state['paused'] else "Resumed", HIGHLIGHT)
            
        sp_y = pb_rect.bottom + 25
        screen.blit(small_font.render(f"Simulation Speed: {sim_state['time_scale']:.2f}x", True, WHITE), (left_panel_rect.x + 20, sp_y))
        btn_w = (left_panel_rect.w - 50) // 2
        btn_s_dn = pygame.Rect(left_panel_rect.x + 20, sp_y + 25, btn_w, 35)
        
        is_paused = sim_state['paused']
        t_col = WHITE if is_paused else (120, 120, 130)
        
        dn_col = (70, 75, 90) if is_paused else (40, 42, 55)
        dn_hov = (90, 95, 110) if is_paused else (40, 42, 55)
        if ui_button("- Slower", btn_s_dn, dn_col, dn_hov, t_col) and is_paused:
            sim_state['time_scale'] = max(0.25, sim_state['time_scale'] - 0.25)
            log_msg(sim_state, f"Speed changed to {sim_state['time_scale']:.2f}x", CYAN)
            
        btn_s_up = pygame.Rect(left_panel_rect.x + 30 + btn_w, sp_y + 25, btn_w, 35)
        if ui_button("+ Faster", btn_s_up, dn_col, dn_hov, t_col) and is_paused:
            sim_state['time_scale'] = min(5.0, sim_state['time_scale'] + 0.25)
            log_msg(sim_state, f"Speed changed to {sim_state['time_scale']:.2f}x", CYAN)

        # Patience Controls
        pat_y = btn_s_dn.bottom + 15
        screen.blit(small_font.render(f"Patience Duration: {sim_state['max_patience']:.1f}s", True, WHITE), (left_panel_rect.x + 20, pat_y))
        btn_p_dn = pygame.Rect(left_panel_rect.x + 20, pat_y + 25, btn_w, 35)
        if ui_button("- Time", btn_p_dn, dn_col, dn_hov, t_col) and is_paused:
            sim_state['max_patience'] = max(1.0, sim_state['max_patience'] - 0.5)
            log_msg(sim_state, f"Patience set to {sim_state['max_patience']:.1f}s", CYAN)
        btn_p_up = pygame.Rect(left_panel_rect.x + 30 + btn_w, pat_y + 25, btn_w, 35)
        if ui_button("+ Time", btn_p_up, dn_col, dn_hov, t_col) and is_paused:
            sim_state['max_patience'] = min(20.0, sim_state['max_patience'] + 0.5)
            log_msg(sim_state, f"Patience set to {sim_state['max_patience']:.1f}s", CYAN)
            
        mode_y = btn_p_dn.bottom + 20
        screen.blit(font.render("Synchronization Algorithms", True, WHITE), (left_panel_rect.x + 20, mode_y))
        
        modes = [
            ("AVOID_DEADLOCK", "Resource Hierarchy"),
            ("WAITER", "The Waiter (Arbitrator)"),
            ("DEADLOCK", "Force Deadlock"),
            ("STARVATION", "Force Starvation (P1 Timid)"),
            ("MANUAL", "Manual (Click Philosopher)")
        ]
        
        my = mode_y + 35
        for m_key, m_name in modes:
            m_rect = pygame.Rect(left_panel_rect.x + 20, my, left_panel_rect.w - 40, 32)
            if is_paused:
                m_col = (45, 180, 100) if sim_state['mode'] == m_key else (60, 65, 80)
                m_hov = (min(m_col[0]+20,255), min(m_col[1]+20,255), min(m_col[2]+20,255))
            else:
                m_col = (45, 140, 80) if sim_state['mode'] == m_key else (40, 42, 55)
                m_hov = m_col
                
            if ui_button(m_name, m_rect, m_col, m_hov, t_col) and is_paused:
                if sim_state['mode'] != m_key:
                    sim_state['mode'] = m_key
                    sim_state['total_meals'] = 0
                    for p in sim_state['philosophers']: p.eat_count = 0
                    log_msg(sim_state, f"Algorithm: {m_name}", HIGHLIGHT)
            my += 40

        # Dynamic Philosopher Count
        count_y = my + 10
        screen.blit(font.render(f"Philosophers Count: {num_p}", True, WHITE), (left_panel_rect.x + 20, count_y))
        btn_count_dn = pygame.Rect(left_panel_rect.x + 20, count_y + 35, btn_w, 35)
        
        rm_col = (180, 80, 80) if is_paused else (80, 50, 50)
        rm_hov = (200, 100, 100) if is_paused else (80, 50, 50)
        if ui_button("- Remove", btn_count_dn, rm_col, rm_hov, t_col) and is_paused:
            if num_p > 3:
                setup_simulation(sim_state, num_p - 1)
                continue
                
        btn_count_up = pygame.Rect(left_panel_rect.x + 30 + btn_w, count_y + 35, btn_w, 35)
        ad_col = (80, 180, 80) if is_paused else (50, 80, 50)
        ad_hov = (100, 200, 100) if is_paused else (50, 80, 50)
        if ui_button("+ Add", btn_count_up, ad_col, ad_hov, t_col) and is_paused:
            if num_p < 12:
                setup_simulation(sim_state, num_p + 1)
                continue

        # === RIGHT PANEL: METRICS & LOGS ===
        right_panel_rect = pygame.Rect(WIDTH - RIGHT_PANEL_W - MARGIN, MARGIN + 60, RIGHT_PANEL_W, HEIGHT - MARGIN*2 - 60)
        draw_panel(screen, right_panel_rect, "System Metrics & Live Console")
        
        uptime = (time.time() - sim_state['start_time'])
        mins = uptime / 60.0
        tput = sim_state['total_meals'] / mins if mins > 0 else 0
        
        m_texts = [
            f"System Uptime:      {int(uptime)}s",
            f"Total Meals Eaten:  {sim_state['total_meals']}",
            f"System Throughput:  {tput:.1f} meals/min",
            f"Active Threads:     {num_p}"
        ]
        
        my_metric = right_panel_rect.y + 60
        for t in m_texts:
            surf = small_font.render(t, True, (200, 220, 255))
            screen.blit(surf, (right_panel_rect.x + 20, my_metric))
            my_metric += 32
            
        # Draw RAG Minimap inside Right Panel
        rag_rect = pygame.Rect(right_panel_rect.x + right_panel_rect.w - 180, right_panel_rect.y + 55, 160, 160)
        pygame.draw.rect(screen, (20, 20, 30), rag_rect, border_radius=10)
        pygame.draw.rect(screen, (100, 100, 120), rag_rect, 1, border_radius=10)
        rag_cx = rag_rect.x + rag_rect.w // 2
        rag_cy = rag_rect.y + rag_rect.h // 2
        rag_r = 50
        
        rag_p_pos = []
        rag_f_pos = []
        for i in range(num_p):
            a1 = (i * (2 * math.pi / num_p)) - (math.pi / 2)
            rag_p_pos.append((rag_cx + rag_r * math.cos(a1), rag_cy + rag_r * math.sin(a1)))
            a2 = ((i - 0.5) * (2 * math.pi / num_p)) - (math.pi / 2)
            rag_f_pos.append((rag_cx + rag_r * math.cos(a2), rag_cy + rag_r * math.sin(a2)))

        for i in range(num_p):
            # held edges
            for f in range(num_p):
                if sim_state['forks_held'][f] == i:
                    draw_arrow(screen, GREEN, rag_f_pos[f], rag_p_pos[i])
            # request edges
            for f_idx in sim_state['forks_requested'][i]:
                if f_idx != -1:
                    draw_arrow(screen, YELLOW, rag_p_pos[i], rag_f_pos[f_idx])

        for i in range(num_p):
            pygame.draw.circle(screen, WHITE, (int(rag_p_pos[i][0]), int(rag_p_pos[i][1])), 6)
            fx, fy = int(rag_f_pos[i][0]), int(rag_f_pos[i][1])
            pygame.draw.rect(screen, CYAN, (fx-5, fy-5, 10, 10))

        log_y = right_panel_rect.y + 230
        log_title = font.render("System Thread Logs", True, WHITE)
        screen.blit(log_title, (right_panel_rect.x + 20, log_y))
        pygame.draw.line(screen, (255, 255, 255, 50), (right_panel_rect.x + 20, log_y + 30), (right_panel_rect.x + right_panel_rect.w - 20, log_y + 30), 2)
        
        ly = log_y + 40
        for msg, color in sim_state['logs']:
            msg_surf = log_font.render(msg, True, color)
            screen.blit(msg_surf, (right_panel_rect.x + 20, ly))
            ly += 22

        # === CENTER AREA: VISUALIZATION ===
        
        # GPU / Enhanced Graphics: Ambient Glow
        if 'glow_surf' not in sim_state:
            gs = pygame.Surface((400, 400), pygame.SRCALPHA)
            for r in range(200):
                alpha = int(12 * ((200 - r) / 200) ** 2)
                pygame.draw.circle(gs, (80, 120, 220, alpha), (200, 200), r)
            sim_state['glow_surf'] = gs

        g_scaled = pygame.transform.smoothscale(sim_state['glow_surf'], (table_radius*6, table_radius*6))
        screen.blit(g_scaled, g_scaled.get_rect(center=(center_x, center_y)))

        for i in range(3):
            blend = 0.15 - i*0.04
            glow_c = (
                int(TABLE_COLOR[0]*blend + 18*(1-blend)),
                int(TABLE_COLOR[1]*blend + 18*(1-blend)),
                int(TABLE_COLOR[2]*blend + 28*(1-blend))
            )
            draw_aa_circle(screen, glow_c, center_x, center_y, table_radius + 6 + i*6)
        draw_aa_circle(screen, TABLE_COLOR, center_x, center_y, table_radius)
        draw_aa_circle(screen, (80, 45, 30), center_x, center_y, table_radius, 6)
        draw_aa_circle(screen, (120, 80, 60), center_x, center_y, table_radius - 6, 2)

        if sim_state['mode'] == 'WAITER':
            draw_aa_circle(screen, (100, 120, 150), center_x, center_y, 40)
            draw_aa_circle(screen, WHITE, center_x, center_y, 40, 2)
            w_text = small_font.render("WAITER", True, WHITE)
            screen.blit(w_text, (center_x - w_text.get_width()//2, center_y - w_text.get_height()//2 - 10))
            if sim_state['waiter_lock'].locked():
                draw_aa_circle(screen, RED, center_x, center_y + 15, 8)
            else:
                draw_aa_circle(screen, GREEN, center_x, center_y + 15, 8)

        # 2. Draw Free Forks
        for f in range(num_p):
            held_by = sim_state['forks_held'][f]
            if held_by == -1:
                p_left = (f - 1) % num_p
                p_right = f
                angle1 = (p_left * (2 * math.pi / num_p)) - (math.pi / 2)
                angle2 = (p_right * (2 * math.pi / num_p)) - (math.pi / 2)
                if p_left == num_p - 1 and p_right == 0:
                    angle2 += 2 * math.pi
                fork_angle = (angle1 + angle2) / 2
                
                fx = int(center_x + (table_radius - 50) * math.cos(fork_angle))
                fy = int(center_y + (table_radius - 50) * math.sin(fork_angle))
                dx = math.cos(fork_angle) * 25
                dy = math.sin(fork_angle) * 25
                
                f_color = CYAN
                pygame.draw.line(screen, f_color, (fx - dx, fy - dy), (fx + dx, fy + dy), 7)

        # 3. Draw Plates & Food
        for i in range(num_p):
            plate_dist = table_radius - 50
            angle = (i * (2 * math.pi / num_p)) - (math.pi / 2)
            plate_x = int(center_x + plate_dist * math.cos(angle))
            plate_y = int(center_y + plate_dist * math.sin(angle))
            draw_aa_circle(screen, (220, 220, 230), plate_x, plate_y, 35)
            draw_aa_circle(screen, (180, 180, 190), plate_x, plate_y, 35, 4)
            pygame.gfxdraw.aacircle(screen, plate_x, plate_y, 25, (200, 200, 200))
            
            if sim_state['states'][i] == EATING:
                progress = sim_state['eating_progress'][i]
                food_radius = int(22 * progress)
                if food_radius > 0:
                    draw_aa_circle(screen, (255, 140, 80), plate_x, plate_y, food_radius)
                    draw_aa_circle(screen, (255, 200, 150), plate_x - food_radius//3, plate_y - food_radius//3, food_radius//3)

        # 4. Draw Philosophers
        for i in range(num_p):
            px, py = phil_positions[i]
            state = sim_state['states'][i]
            color = state_colors[state]
            
            if sim_state['mode'] == 'STARVATION' and i == 1:
                draw_aa_circle(screen, (200, 50, 50), px, py, phil_radius + 15, 3)
                victim_text = small_font.render("Victim", True, (255, 100, 100))
                screen.blit(victim_text, (px - victim_text.get_width()//2, py - phil_radius - 35))
                
            if sim_state['mode'] == 'MANUAL' and state == THINKING:
                hover_text = small_font.render("Click!", True, (150, 255, 150))
                screen.blit(hover_text, (px - hover_text.get_width()//2, py - phil_radius - 30))

            if state == DEAD:
                draw_aa_circle(screen, (150, 40, 40), px, py, phil_radius)
                pygame.gfxdraw.aacircle(screen, px, py, phil_radius - 2, (0, 0, 0, 100))
                draw_aa_circle(screen, (255, 50, 50), px, py, phil_radius, 3)
                
                # Cross eyes for dead
                pygame.draw.line(screen, (50, 0, 0), (px - 10, py - 10), (px - 2, py - 2), 3)
                pygame.draw.line(screen, (50, 0, 0), (px - 10, py - 2), (px - 2, py - 10), 3)
                pygame.draw.line(screen, (50, 0, 0), (px + 2, py - 10), (px + 10, py - 2), 3)
                pygame.draw.line(screen, (50, 0, 0), (px + 2, py - 2), (px + 10, py - 10), 3)
                
                text_color = WHITE
                text = font.render(f"P{i}", True, text_color)
                screen.blit(text, (px - text.get_width()//2, py - text.get_height()//2 - 12))
                continue
                
            if state == EATING:
                pulse = int(math.sin(time.time() * 8) * 4)
                glow_r = phil_radius + 12 + pulse
                glow_surf = pygame.Surface((glow_r*2, glow_r*2), pygame.SRCALPHA)
                for g in range(4):
                    pygame.gfxdraw.filled_circle(glow_surf, glow_r, glow_r, glow_r - g*3, (*GREEN, 40 - g*10))
                screen.blit(glow_surf, (px - glow_r, py - glow_r))

            elif state == HUNGRY:
                pulse = int(math.sin(time.time() * 10) * 2)
                draw_aa_circle(screen, YELLOW, px, py, phil_radius + 6 + pulse, 2)
                
            # Starvation/Patience Meter
            if state == HUNGRY:
                p = sim_state['patience'][i]
                p_color = (min(255, int(255 * (1-p)*2)), min(255, int(255 * p*2)), 50)
                # draw arc
                rect = (px - phil_radius - 12, py - phil_radius - 12, (phil_radius + 12)*2, (phil_radius + 12)*2)
                end_angle = math.pi/2 + (p * 2 * math.pi)
                pygame.draw.arc(screen, p_color, rect, math.pi/2, end_angle, 4)

            draw_aa_circle(screen, color, px, py, phil_radius)
            pygame.gfxdraw.aacircle(screen, px, py, phil_radius - 2, (255, 255, 255, 100))
            draw_aa_circle(screen, WHITE, px, py, phil_radius, 3)
            
            text_color = BLACK if color in [YELLOW, GREEN] else WHITE
            
            text = font.render(f"P{i}", True, text_color)
            screen.blit(text, (px - text.get_width()//2, py - text.get_height()//2 - 12))
            
            badge_r = 12
            badge_x = px + phil_radius - badge_r
            badge_y = py + phil_radius - badge_r
            draw_aa_circle(screen, (40, 40, 50), badge_x, badge_y, badge_r)
            draw_aa_circle(screen, WHITE, badge_x, badge_y, badge_r, 1)
            eat_text = log_font.render(f"{sim_state['philosophers'][i].eat_count}", True, WHITE)
            screen.blit(eat_text, (badge_x - eat_text.get_width()//2, badge_y - eat_text.get_height()//2))

        # 5. Draw Held Forks
        for f in range(num_p):
            held_by = sim_state['forks_held'][f]
            if held_by != -1:
                p_left = (f - 1) % num_p
                phil_px, phil_py = phil_positions[held_by]
                if held_by == p_left:
                    offset_angle = math.pi/7
                else:
                    offset_angle = -math.pi/7
                
                phil_angle = (held_by * (2 * math.pi / num_p)) - (math.pi / 2)
                
                fx = int(phil_px + 50 * math.cos(phil_angle + offset_angle))
                fy = int(phil_py + 50 * math.sin(phil_angle + offset_angle))
                
                plate_dist = table_radius - 50
                plate_x = int(center_x + plate_dist * math.cos(phil_angle))
                plate_y = int(center_y + plate_dist * math.sin(phil_angle))

                dx = (plate_x - fx)
                dy = (plate_y - fy)
                length = math.hypot(dx, dy)
                if length > 0:
                    dx, dy = dx / length * 35, dy / length * 35
                else:
                    dx, dy = 0, 35

                f_color = RED
                pygame.draw.line(screen, f_color, (fx, fy), (fx + dx, fy + dy), 9)

        # Deadlock Warning Overlay
        if sim_state['mode'] == 'DEADLOCK' or sim_state['mode'] == 'MANUAL':
            is_deadlocked = all(s == HUNGRY for s in sim_state['states']) and all(f != -1 for f in sim_state['forks_held'])
            if is_deadlocked:
                deadlock_bg = pygame.Surface((400, 80), pygame.SRCALPHA)
                deadlock_bg.fill((0, 0, 0, 180))
                screen.blit(deadlock_bg, (center_x - 200, center_y + table_radius - 20))
                
                deadlock_text = title_font.render("DEADLOCK REACHED!", True, RED)
                screen.blit(deadlock_text, (center_x - deadlock_text.get_width()//2, center_y + table_radius - 5))

        pygame.display.flip()
        clock.tick(FPS)

    for p in sim_state['philosophers']:
        p.running = False
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
