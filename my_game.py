
# file: my_game.py
# Gem Knight - catch the falling gems with your shield!
# Run with:  pgzrun my_game.py

import math
import os
import random
import sys

import pgzrun
import pygame
import pgzero.game

TITLE = "Gem Knight"

# Set the screen dimensions.
WIDTH = 500
HEIGHT = 300

# Keep a fixed game canvas and scale it to fit the window.
pgzero.game.DISPLAY_FLAGS = pygame.RESIZABLE
canvas = pygame.Surface((WIDTH, HEIGHT))
fullscreen = False
windowed_size = (WIDTH, HEIGHT)

# ----------------------------------------------------------------- constants
FLOOR_Y = 274                 # top of the cave floor in bg.png
MAX_LIVES = 5
MUSIC_VOLUME = 0.45
TORCHES = [(75, 126), (425, 126)]
GEM_TYPES = [
    # image, points, extra speed, spawn weight, sound, sparkle colour
    ("gem_blue", 1, 0.0, 60, "collect1", (130, 196, 255)),
    ("gem_green", 2, 0.5, 30, "collect2", (150, 255, 178)),
    ("gem_red", 5, 1.4, 10, "collect3", (255, 160, 160)),
]
GOLD = (255, 214, 90)

# ---------------------------------------------------------------- game state
state = "menu"                # menu / playing / paused / gameover
menu_sel = 0
tick = 0
score = 0
lives = MAX_LIVES
level = 1
spawn_timer = 0
gameover_timer = 0
new_best = False
muted = False
flash = 0                     # red flash when a gem is missed
shake = 0                     # screen shake frames
banner = 0                    # "LEVEL UP" banner frames
gems = []
particles = []                # [x, y, vx, vy, life, colour, size]
popups = []                   # [x, y, text, life, colour]
ambient = []                  # floating dust motes [x, y, speed, phase]

MENU_ITEMS = ["START GAME", "QUIT"]
PAUSE_ITEMS = ["RESUME", "MAIN MENU"]

# The player.
player = Actor("knight", (WIDTH // 2, HEIGHT - 50))

# --------------------------------------------------------------- high score
try:
    _base = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _base = os.getcwd()
SCORE_FILE = os.path.join(_base, "highscore.txt")


def load_best():
    try:
        with open(SCORE_FILE) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def save_best(value):
    try:
        with open(SCORE_FILE, "w") as f:
            f.write(str(value))
    except OSError:
        pass


best = load_best()


# ------------------------------------------------------------- glow sprites
def make_glow(radius, colour):
    surf = pygame.Surface((radius * 2, radius * 2))
    surf.fill((0, 0, 0))
    steps = 48
    for i in range(steps, 0, -1):
        k = (1 - i / steps) ** 2
        c = tuple(int(v * k * 0.55) for v in colour)
        pygame.draw.circle(surf, c, (radius, radius), int(radius * i / steps))
    return surf


GLOW_TORCH = make_glow(90, (255, 150, 50))
GLOW_GEMS = {g[0]: make_glow(26, g[5]) for g in GEM_TYPES}
OVERLAY = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

for _ in range(26):
    ambient.append([random.uniform(0, WIDTH), random.uniform(0, HEIGHT),
                    random.uniform(0.1, 0.35), random.uniform(0, 6.28)])


# ----------------------------------------------------------------- helpers
def play_sound(name):
    try:
        getattr(sounds, name).play()
    except Exception:
        pass


def play_music(name):
    try:
        music.play(name)
        music.set_volume(0 if muted else MUSIC_VOLUME)
    except Exception:
        pass


def draw_text(msg, pos, size=20, colour="white", **kw):
    kw.setdefault("owidth", 1)
    kw.setdefault("ocolor", (10, 6, 20))
    screen.draw.text(msg, center=pos, fontsize=size, color=colour, **kw)


def tint(alpha, colour=(0, 0, 0)):
    OVERLAY.fill(colour + (alpha,))
    canvas.blit(OVERLAY, (0, 0))


def menu_rects(count, top):
    return [pygame.Rect(WIDTH // 2 - 100, top + i * 46, 200, 36) for i in range(count)]


def draw_buttons(items, top):
    for i, (label, rect) in enumerate(zip(items, menu_rects(len(items), top))):
        selected = i == menu_sel
        fill = (70, 48, 120) if selected else (30, 22, 52)
        edge = GOLD if selected else (110, 96, 150)
        pygame.draw.rect(canvas, fill, rect, border_radius=8)
        pygame.draw.rect(canvas, edge, rect, 2, border_radius=8)
        draw_text(label, rect.center, 22, GOLD if selected else (220, 214, 236))
        if selected:
            bob = int(math.sin(tick * 0.2) * 3)
            draw_text(">", (rect.left - 14 + bob, rect.centery), 22, GOLD)


def view_transform():
    window = pygame.display.get_surface()
    scale = min(window.get_width() / WIDTH, window.get_height() / HEIGHT)
    size = (round(WIDTH * scale), round(HEIGHT * scale))
    ox = (window.get_width() - size[0]) // 2
    oy = (window.get_height() - size[1]) // 2
    return scale, size, ox, oy


def to_canvas(pos):
    scale, _, ox, oy = view_transform()
    return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)


def hovered_item(pos):
    items = MENU_ITEMS if state == "menu" else PAUSE_ITEMS
    top = 140 if state == "menu" else 120
    cx, cy = to_canvas(pos)
    for i, rect in enumerate(menu_rects(len(items), top)):
        if rect.collidepoint(cx, cy):
            return i
    return None


# -------------------------------------------------------------- game flow
def spawn_gem(x=None, y=-20):
    kind = random.choices(GEM_TYPES, weights=[g[3] for g in GEM_TYPES])[0]
    gem = Actor(kind[0], (x if x is not None else random.randint(30, WIDTH - 30), y))
    gem.points = kind[1]
    gem.sound = kind[4]
    gem.sparkle = kind[5]
    gem.speed = min(2.0 + (level - 1) * 0.3 + kind[2], 7.5)
    gem.fy = float(y)                                  # float position (Actor may round)
    gem.wobble = random.uniform(0, 6.28)
    return gem


def reset_game():
    global score, lives, level, spawn_timer, flash, shake, banner, gems, particles, popups
    score, lives, level = 0, MAX_LIVES, 1
    spawn_timer = 40
    flash = shake = banner = 0
    gems, particles, popups = [], [], []
    player.pos = (WIDTH // 2, HEIGHT - 50)
    player.image = "knight"


def start_game():
    global state
    reset_game()
    state = "playing"
    play_music("dungeon_theme")


def go_menu():
    global state, menu_sel, gems
    state = "menu"
    menu_sel = 0
    gems = []
    play_music("menu_theme")


def pause_game():
    global state, menu_sel
    state = "paused"
    menu_sel = 0
    music.pause()
    play_sound("click")


def resume_game():
    global state
    state = "playing"
    music.unpause()
    play_sound("click")


def end_game():
    global state, gameover_timer, new_best, best
    state = "gameover"
    gameover_timer = 25
    new_best = score > best
    if new_best:
        best = score
        save_best(best)
    music.stop()
    play_sound("gameover")


def quit_game():
    pygame.quit()
    sys.exit()


def activate(index):
    if state == "menu":
        play_sound("start" if index == 0 else "click")
        if index == 0:
            start_game()
        else:
            quit_game()
    elif state == "paused":
        if index == 0:
            resume_game()
        else:
            play_sound("click")
            go_menu()


def burst(x, y, colour, count=14, speed=3.0):
    for _ in range(count):
        a = random.uniform(0, 6.28)
        v = random.uniform(0.6, speed)
        particles.append([x, y, math.cos(a) * v, math.sin(a) * v - 1.0,
                          random.randint(18, 34), colour, random.choice((2, 3, 3, 4))])


# ------------------------------------------------------------------- draw
def draw_background():
    canvas.blit(images.bg, (0, 0))
    for tx, ty in TORCHES:
        flick = 0.85 + 0.15 * math.sin(tick * 0.31 + tx) + random.uniform(-0.04, 0.04)
        canvas.blit(GLOW_TORCH, (tx - 90, ty - 90 + 6), special_flags=pygame.BLEND_RGB_ADD)
        h = int(14 * flick)
        pygame.draw.polygon(canvas, (255, 120, 30),
                            [(tx - 5, ty + 8), (tx, ty + 8 - h - 4), (tx + 5, ty + 8)])
        pygame.draw.polygon(canvas, (255, 200, 70),
                            [(tx - 3, ty + 8), (tx, ty + 8 - h), (tx + 3, ty + 8)])
        pygame.draw.polygon(canvas, (255, 250, 200),
                            [(tx - 1, ty + 8), (tx, ty + 8 - h // 2), (tx + 1, ty + 8)])
    for m in ambient:
        x = (m[0] + math.sin(tick * 0.02 + m[3]) * 12) % WIDTH
        y = (m[1] - tick * m[2]) % HEIGHT
        c = 70 + int(40 * math.sin(tick * 0.05 + m[3]))
        pygame.draw.rect(canvas, (c, c - 10, c + 40), (int(x), int(y), 2, 2))


def draw_gem(gem):
    glow = GLOW_GEMS[gem.image]
    canvas.blit(glow, (gem.x - 26, gem.y - 26), special_flags=pygame.BLEND_RGB_ADD)
    gem.draw()
    if (tick + int(gem.wobble * 10)) % 50 < 6:        # little twinkle
        x, y = gem.x - 6, gem.y - 7
        pygame.draw.line(canvas, (255, 255, 255), (x - 3, y), (x + 3, y))
        pygame.draw.line(canvas, (255, 255, 255), (x, y - 3), (x, y + 3))


def draw_hud():
    draw_text(f"SCORE {score}", (62, 16), 22, GOLD, ocolor=(10, 6, 20))
    draw_text(f"BEST {best}", (62, 36), 14, (190, 180, 220))
    draw_text(f"LEVEL {level}", (WIDTH // 2, 16), 18, (200, 230, 255))
    for i in range(MAX_LIVES):
        img = images.heart if i < lives else images.heart_empty
        canvas.blit(img, (WIDTH - 10 - (MAX_LIVES - i) * 27, 6))


def draw():
    if screen.surface is not canvas:
        screen.surface = canvas

    pgzero.game.screen = canvas
    screen.clear()
    draw_background()

    # decorative / real gems
    for gem in gems:
        draw_gem(gem)

    if state in ("playing", "paused", "gameover"):
        player.draw()

    for p in particles:
        pygame.draw.rect(canvas, p[5], (int(p[0]), int(p[1]), p[6], p[6]))

    for pop in popups:
        draw_text(pop[2], (pop[0], pop[1]), 20, pop[4])

    if state in ("playing", "paused", "gameover"):
        draw_hud()

    if flash > 0:
        tint(min(110, flash * 9), (200, 20, 40))

    if banner > 0 and state == "playing":
        a = min(1.0, banner / 20)
        draw_text(f"LEVEL {level}!", (WIDTH // 2, 90 - (1 - a) * 12), 40, (200, 230, 255),
                  gcolor=(120, 170, 255), owidth=2)

    if state == "menu":
        tint(70)
        bob = math.sin(tick * 0.05) * 4
        draw_text("GEM KNIGHT", (WIDTH // 2, 58 + bob), 62, GOLD, gcolor=(255, 140, 40), owidth=2,
                  ocolor=(40, 14, 60))
        draw_text("catch the falling gems with your shield!", (WIDTH // 2, 100), 15, (200, 190, 230))
        draw_buttons(MENU_ITEMS, 140)
        player.draw()
        draw_text("ARROWS / A D: move     P / ESC: pause     M: music     F11: fullscreen",
                  (WIDTH // 2, 290), 11, (210, 200, 235))

    elif state == "paused":
        tint(150)
        draw_text("PAUSED", (WIDTH // 2, 70), 52, GOLD, gcolor=(255, 150, 50), owidth=3,
                  ocolor=(40, 14, 60))
        draw_buttons(PAUSE_ITEMS, 120)
        draw_text("press P or ESC to resume", (WIDTH // 2, 232), 13, (200, 190, 230))

    elif state == "gameover":
        tint(165, (20, 0, 10))
        draw_text("GAME OVER", (WIDTH // 2, 78), 70, (255, 80, 90), gcolor=(190, 30, 60),
                  owidth=3, ocolor=(30, 4, 20))
        draw_text(f"SCORE  {score}", (WIDTH // 2, 138), 30, GOLD)
        if new_best:
            c = (255, 255, 120) if (tick // 12) % 2 else (255, 190, 60)
            draw_text("NEW BEST!", (WIDTH // 2, 170), 24, c)
        else:
            draw_text(f"BEST  {best}", (WIDTH // 2, 170), 20, (200, 190, 230))
        if (tick // 25) % 2 == 0:
            draw_text("PRESS SPACE TO CONTINUE", (WIDTH // 2, 225), 20, (255, 255, 255))

    # Scale the canvas into the (resizable) window.
    window = pygame.display.get_surface()
    window.fill((0, 0, 0))
    scale, size, ox, oy = view_transform()
    sx = sy = 0
    if shake > 0:
        sx = random.randint(-4, 4)
        sy = random.randint(-3, 3)
    scaled_canvas = pygame.transform.smoothscale(canvas, size)
    window.blit(scaled_canvas, (ox + round(sx * scale), oy + round(sy * scale)))


# ------------------------------------------------------------------ input
def on_key_down(key):
    global fullscreen, windowed_size, muted, menu_sel

    if key == keys.F11:
        if fullscreen:
            pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
        else:
            window = pygame.display.get_surface()
            windowed_size = window.get_size()
            display = pygame.display.Info()
            pygame.display.set_mode(
                (display.current_w, display.current_h),
                pygame.FULLSCREEN
            )
        fullscreen = not fullscreen
        return

    if key == keys.M:
        muted = not muted
        music.set_volume(0 if muted else MUSIC_VOLUME)
        return

    if state in ("menu", "paused"):
        count = len(MENU_ITEMS if state == "menu" else PAUSE_ITEMS)
        if key in (keys.UP, keys.W):
            menu_sel = (menu_sel - 1) % count
            play_sound("click")
        elif key in (keys.DOWN, keys.S):
            menu_sel = (menu_sel + 1) % count
            play_sound("click")
        elif key in (keys.RETURN, keys.SPACE):
            activate(menu_sel)
        elif state == "paused" and key in (keys.ESCAPE, keys.P):
            resume_game()

    elif state == "playing":
        if key in (keys.ESCAPE, keys.P):
            pause_game()

    elif state == "gameover":
        if key == keys.SPACE and gameover_timer <= 0:
            play_sound("click")
            go_menu()


def on_mouse_move(pos):
    global menu_sel
    if state in ("menu", "paused"):
        i = hovered_item(pos)
        if i is not None and i != menu_sel:
            menu_sel = i
            play_sound("click")


def on_mouse_down(pos, button):
    if state in ("menu", "paused") and button == mouse.LEFT:
        i = hovered_item(pos)
        if i is not None:
            activate(i)


# ----------------------------------------------------------------- update
def update_effects():
    global flash, shake, banner
    for p in particles:
        p[0] += p[2]
        p[1] += p[3]
        p[3] += 0.12
        p[4] -= 1
    particles[:] = [p for p in particles if p[4] > 0]
    for pop in popups:
        pop[1] -= 0.7
        pop[3] -= 1
    popups[:] = [p for p in popups if p[3] > 0]
    flash = max(0, flash - 1)
    shake = max(0, shake - 1)
    banner = max(0, banner - 1)


def update():
    global tick, score, lives, level, spawn_timer, flash, shake, banner, gameover_timer, gems

    tick += 1
    if tick == 1:
        play_music("menu_theme")          # start the title music once the game is running

    if state == "paused":
        return

    update_effects()

    if state == "menu":
        # a few harmless gems drift down behind the title
        if tick % 70 == 0:
            gems.append(spawn_gem())
        for gem in gems:
            gem.fy += 1.2
            gem.y = gem.fy
        gems = [g for g in gems if g.y < FLOOR_Y]
        player.pos = (WIDTH // 2, HEIGHT - 50 + math.sin(tick * 0.08) * 2)
        return

    if state == "gameover":
        gameover_timer = max(0, gameover_timer - 1)
        return

    # ---- playing ----
    # Move the player with the arrow keys (or A / D).
    if keyboard.left or keyboard.a:
        player.x -= 6
        player.image = "knight_left"

    if keyboard.right or keyboard.d:
        player.x += 6
        player.image = "knight"

    # Keep the player within the screen.
    if player.x < 24:
        player.x = 24

    if player.x > WIDTH - 24:
        player.x = WIDTH - 24

    # Spawn new gems; they come faster as the level rises.
    spawn_timer -= 1
    if spawn_timer <= 0:
        gems.append(spawn_gem())
        spawn_timer = max(34, 88 - level * 6) + random.randint(0, 20)

    for gem in list(gems):
        gem.fy += gem.speed
        gem.y = gem.fy

        # Check for a collision between the player and the gem.
        if player.colliderect(gem):
            score += gem.points
            play_sound(gem.sound)
            burst(gem.x, gem.y, gem.sparkle)
            popups.append([gem.x, gem.y - 14, f"+{gem.points}", 36, gem.sparkle])
            gems.remove(gem)

            new_level = min(10, score // 10 + 1)
            if new_level > level:
                level = new_level
                banner = 70
                play_sound("start")

        # The gem hit the floor: it shatters and we lose a life.
        elif gem.y + 15 >= FLOOR_Y:
            lives -= 1
            flash, shake = 12, 10
            play_sound("miss")
            burst(gem.x, FLOOR_Y - 4, gem.sparkle, 8, 2.0)
            gems.remove(gem)

    if lives <= 0:
        end_game()


# Start the game (the title screen is shown first).
pgzrun.go()
