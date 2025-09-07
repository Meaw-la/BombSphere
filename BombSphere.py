import math
import random
import time
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import numpy as np

ARENA_RADIUS = 35.0
GRID_SIZE = 70
CELL_SIZE = (2 * ARENA_RADIUS) / GRID_SIZE
OBSTACLE_DENSITY = 0.15
MAX_BOMBS = 2
BOMB_TIMER = 3.0
PLAYER_SPEED = 0.2
POWERUP_CHANCE = 0.4
GAME_TIME_LIMIT = 30.0  

# game as global variable
game = None

class GameState:
    def __init__(self):
        self.camera_pos = [0.0, 18.0, 24.0]
        self.invincible = False
        self.player_pos = [0.0, 0.0, 0.0]
        self.player_bombs = 1
        self.player_range = 2
        self.player_speed = PLAYER_SPEED
        self.player_visible = True
        self.active_bombs = []
        self.boss_bombs = []  
        self.obstacles = []
        self.powerups = []
        self.enemies = []
        self.enemy_speed = PLAYER_SPEED * 0.07
        self.boss_speed = PLAYER_SPEED * 0.2
        self.last_update = time.time()
        self.keys_pressed = set()
        self.game_running = True
        self.game_over_time = None
        self.camera_look_at = [0.0, 0.0, 0.0]
        self.score = 0
        self.player_facing = 0.0
        self.boss_defeated_time = None
        self.boss_defeats = 0  
        self.boss_active = False
        self.boss = None
        self.snow_particles = []
        self.boss_snow_intensity = 0.0
        self.grid = {}
        self.game_timer = GAME_TIME_LIMIT
        self.start_time = None
        self.timer_started = False
        self.player_rebirths = 0  
        self.boss_spawned = False
        self.initialize_arena()

    def initialize_arena(self):
        obstacle_size = 0.8
        obstacle_radius = obstacle_size / 2
        enemy_radius = 0.30

        available_cells = []
        for i in range(-GRID_SIZE // 2, GRID_SIZE // 2 + 1):
            for j in range(-GRID_SIZE // 2, GRID_SIZE // 2 + 1):
                x = i * CELL_SIZE
                z = j * CELL_SIZE
                distance = math.hypot(x, z)
                if distance + obstacle_radius <= ARENA_RADIUS:
                    self.grid[(i, j)] = [x, 0.0, z]
                    if (i, j) != (0, 0):
                        available_cells.append((i, j))
        # Placing obstacles
        obstacle_count = int(len(available_cells) * OBSTACLE_DENSITY) # based on density.
        obstacle_cells = random.sample(available_cells, obstacle_count)
        for (i, j) in obstacle_cells:
            x, y, z = self.grid[(i, j)]
            self.obstacles.append([x, 0.0, z]) # obstacle position

        obstacle_positions = set(obstacle_cells)
        forbidden_cells = obstacle_positions | {(0, 0)}
        enemy_cells_candidates = [cell for cell in available_cells if cell not in forbidden_cells]
    
        self.enemies = []
        max_enemies = 4
        max_attempts = 100

        # enemies don’t overlap
        for _ in range(max_enemies):
            for attempt in range(max_attempts):
                cell = random.choice(enemy_cells_candidates) #enemy cell
                x, y, z = self.grid[cell]
                too_close = False
                for other in self.enemies:
                    ex, _, ez, _ = other
                    if math.hypot(ex - x, ez - z) < 2 * enemy_radius:
                        too_close = True
                        break
                if not too_close:
                    direction = random.uniform(0, 2 * math.pi)
                    self.enemies.append([x, 0.0, z, direction])
                    enemy_cells_candidates.remove(cell)
                    break

#snow
def init_snow_particles():
    global game
    game.snow_particles = []
    for _ in range(200):
        game.snow_particles.append([
            random.uniform(-ARENA_RADIUS, ARENA_RADIUS),
            random.uniform(15, 25),
            random.uniform(-ARENA_RADIUS, ARENA_RADIUS),
            random.uniform(0.5, 1.5)
        ])

def update_snow_particles():
    global game
    if game.boss_active and game.boss_snow_intensity < 1.0:
        game.boss_snow_intensity = min(1.0, game.boss_snow_intensity + 0.02)
    elif not game.boss_active and game.boss_snow_intensity > 0.0:
        game.boss_snow_intensity = max(0.0, game.boss_snow_intensity - 0.02)

    for p in game.snow_particles:       # snow only when boss active
        if game.boss_snow_intensity > 0.0:  
            p[1] -= p[3] * game.boss_snow_intensity 
            if p[1] < -1:
                p[1] = random.uniform(15, 25)
                p[0] = random.uniform(-ARENA_RADIUS, ARENA_RADIUS)
                p[2] = random.uniform(-ARENA_RADIUS, ARENA_RADIUS)

def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18, color=(50, 0, 0)):
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 800, 0, 600)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glColor3f(*color)
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def game_over(reason):      #Game over
    global game
    print(f"{reason}")
    if game.game_timer > 0 and game.player_rebirths < 5: # 5 rebirth
        game.player_rebirths += 1
        game.boss_defeats += 1  # Decrease lives on rebirth
        game.player_pos = [0.0, 0.0, 0.0]
        game.player_visible = True
        game.player_facing = 0.0
        game.active_bombs = []
        game.boss_bombs = []
        print(f"Player reborn! Rebirths: {game.player_rebirths}/5, Boss Lives Left: {max(1, 5 - game.boss_defeats)}")
    else:
        game.game_running = False
        game.game_over_time = time.time()
        print("Game over: max rebirths reached or time expired")

def draw_cube(x, y, z, size, color):  
    half_size = size / 2.0
    glPushMatrix()
    glTranslatef(x, y, z)
    glColor3f(*color)
    glutSolidCube(size)
    glPopMatrix()

def draw_sphere(x, y, z, radius, color):
    glPushMatrix()
    glTranslatef(x, y, z)
    if len(color) == 4:
        glColor4f(*color)
    else:
        glColor3f(*color)
    quadric = gluNewQuadric()
    gluSphere(quadric, radius, 16, 16)
    gluDeleteQuadric(quadric)
    glPopMatrix()

def draw_cylinder(x, y, z, radius, height, color):
    glPushMatrix()
    glTranslatef(x, y, z)
    glColor3f(*color)
    quadric = gluNewQuadric()
    gluCylinder(quadric, radius, radius, height, 16, 4)
    gluDeleteQuadric(quadric)
    glPopMatrix()

def draw_arena():
    global game
    base_color = np.array([0.3, 0.1, 0.5]) * (1 - game.boss_snow_intensity) + \
                 np.array([0.8, 0.9, 1.0]) * game.boss_snow_intensity
    glColor3f(*base_color)
    glBegin(GL_TRIANGLE_FAN)
    glNormal3f(0.0, 1.0, 0.0)
    glVertex3f(0.0, -0.1, 0.0)
    segments = 256
    for i in range(segments + 1):
        angle = 2.0 * math.pi * i / segments
        x = ARENA_RADIUS * math.cos(angle)
        z = ARENA_RADIUS * math.sin(angle)
        glVertex3f(x, -0.1, z)
    glEnd()

def draw_player():
    global game
    
    scale = 1.15
    x, y, z = game.player_pos
    facing = game.player_facing
    body_color = (1.0, 0.84, 0.0) if game.invincible else (0.25, 0.45, 1.0)
    head_color = (1.0, 0.9, 0.5) if game.invincible else (1.0, 0.95, 0.75)
    detail_color = (0.98, 0.45, 0.8) if not game.invincible else (0.9, 0.3, 0.3)

    glPushMatrix()
    glTranslatef(x, y, z)
    glScalef(scale, scale, scale)
    glRotatef(-math.degrees(facing), 0, 1, 0)
    quadric = gluNewQuadric()
    
    # head
    glPushMatrix()
    glTranslatef(0, 1.07, 0)
    glColor3f(*head_color)
    glScalef(1.0, 1.2, 1.0)
    gluSphere(quadric, 0.37, 21, 15)
    glPopMatrix()
   
    # body
    glPushMatrix()
    glColor3f(*body_color)
    glTranslatef(0, 0.67, 0)
    glScalef(1.0, 1.15, 1.0)
    gluSphere(quadric, 0.29, 20, 14)
    glPopMatrix()
    
    #eyes
    for ex in [-0.11, 0.11]:
        glPushMatrix()
        glTranslatef(ex, 1.14, 0.35)
        glScalef(0.10, 0.15, 0.10)
        glColor3f(0.14, 0.14, 0.17)
        gluSphere(quadric, 1.0, 9, 7)
        glPopMatrix()

    # arms
    for armdir, armx in [(1, 0.24), (-1, -0.24)]:
        glPushMatrix()
        glColor3f(*body_color)
        glTranslatef(armx, 0.93, 0.0)
        glRotatef(90, 0, 0, 1)
        gluCylinder(quadric, 0.07, 0.05, 0.22, 11, 1)
        glColor3f(*detail_color)
        glTranslatef(0, 0, 0.22)
        gluSphere(quadric, 0.09, 8, 7)
        glPopMatrix()

    #legs
    for legx in [-0.08, 0.08]:
        glPushMatrix()
        glColor3f(*body_color)
        glTranslatef(legx, 0.22, 0.0)
        glRotatef(-90, 1, 0, 0)
        gluCylinder(quadric, 0.085, 0.07, 0.11, 9, 1)
        glTranslatef(0, 0, 0.11)
        glRotatef(18, 1, 0, 0)
        gluCylinder(quadric, 0.07, 0.06, 0.11, 9, 1)
        glTranslatef(0, 0, 0.11)
        glColor3f(*detail_color)
        gluSphere(quadric, 0.11, 8, 7)
        glPopMatrix()

    gluDeleteQuadric(quadric)
    glPopMatrix()

def draw_boss():
    global game
    if not game.boss_active or game.boss is None:
        print(f"Boss not rendered: boss_active={game.boss_active}, boss={game.boss}")
        return
    x, y, z, direction, health = game.boss
    print(f"Drawing boss at ({x:.2f}, {z:.2f}), health={health}, active={game.boss_active}, defeats={game.boss_defeats}")
    boss_scale = 2.5
    glPushMatrix()
    glTranslatef(x, y + 0.9 * boss_scale, z)
    glScalef(boss_scale, boss_scale, boss_scale)
    quadric = gluNewQuadric()
    glColor3f(1.0, 0.15, 0.15)
    gluSphere(quadric, 0.25, 24, 18)
    for eye_x in [-0.1, 0.1]:
        glPushMatrix()
        glTranslatef(eye_x, 0.1, 0.22)
        glScalef(1, 1.3, 1)
        glColor3f(0.0, 0.0, 0.0)
        gluSphere(quadric, 0.06, 9, 8)
        glPopMatrix()
    gluDeleteQuadric(quadric)
    glPopMatrix()

def draw_bombs():  #bomb
    global game
    for bomb in game.active_bombs + game.boss_bombs:
        x, y, z, timer, _ = bomb
        pulse = (math.sin(timer * 10) + 1) * 0.25 + 0.5
        draw_sphere(x, y + 0.3, z, 0.3, (0.8, 0.1 + pulse, 0.1)) #bomb sphere

def draw_obstacles(): #obstacle
    global game
    for obstacle in game.obstacles:
        x, y, z = obstacle
        base_color = np.array([0.6, 0.4, 0.2]) * (1 - game.boss_snow_intensity) + \
                     np.array([0.5, 0.7, 1.0]) * game.boss_snow_intensity
        draw_cube(x, y + 0.5, z, 0.8, base_color) # obstacle cube

def draw_snow_particles():  #draw_snow_particles
    global game
    if game.boss_snow_intensity <= 0.0:
        return
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    for p in game.snow_particles:
        alpha = min(1.0, p[1] / 15.0) * game.boss_snow_intensity
        draw_sphere(p[0], p[1], p[2], 0.1, (1.0, 1.0, 1.0, alpha))
    glDisable(GL_BLEND)

def draw_enemies():     #draw_enemies
    global game
    alien_scale = 1.45
    for enemy in game.enemies:
        x, y, z, _ = enemy
        quadric = gluNewQuadric()

        #upper body
        glPushMatrix()
        glTranslatef(x, y + 0.73 * alien_scale, z)
        glColor3f(0.3, 1.0, 0.3)
        gluSphere(quadric, 0.23 * alien_scale, 14, 14)
        glPopMatrix()

        #lower body
        glPushMatrix()
        glTranslatef(x, y + 0.5 * alien_scale, z)
        gluSphere(quadric, 0.16 * alien_scale, 12, 10)
        glPopMatrix()

        # arm
        for i in [-1, 1]:
            glPushMatrix()
            glColor3f(0.28, 0.93, 0.2)
            glTranslatef(x + i * 0.19 * alien_scale, y + 0.585 * alien_scale, z)
            glRotatef(30 * i, 0, 0, 1)
            gluCylinder(quadric, 0.04 * alien_scale, 0.038 * alien_scale, 0.14 * alien_scale, 8, 2)
            glPopMatrix()

            #leg
            glPushMatrix()
            glColor3f(0.21, 0.7, 0.13)
            glTranslatef(x + i * 0.07 * alien_scale, y + 0.44 * alien_scale, z)
            glRotatef(-90, 1, 0, 0)
            gluCylinder(quadric, 0.037 * alien_scale, 0.03 * alien_scale, 0.13 * alien_scale, 8, 2)
            glPopMatrix()

        #eyes
        for eye_x in [-0.09 * alien_scale, 0.09 * alien_scale]:
            glPushMatrix()
            glTranslatef(x + eye_x, y + 0.78 * alien_scale, z + 0.15 * alien_scale)
            glScalef(1, 1.3, 1)
            glColor3f(0.0, 0.0, 0.0)
            gluSphere(quadric, 0.045 * alien_scale, 8, 8)
            glPopMatrix()

        #antennae
        for ant_x in [-0.08 * alien_scale, 0.08 * alien_scale]:
            glPushMatrix()
            glTranslatef(x + ant_x, y + 0.93 * alien_scale, z)
            glColor3f(0.6, 1.0, 0.3)
            glRotatef(-60 if ant_x < 0 else 60, 0, 0, 1)
            gluCylinder(quadric, 0.02 * alien_scale, 0.01 * alien_scale, 0.15 * alien_scale, 6, 2)
            glTranslatef(0, 0, 0.15 * alien_scale)
            glColor3f(1.0, 1.0, 0.2)
            gluSphere(quadric, 0.03 * alien_scale, 7, 7)
            glPopMatrix()

        gluDeleteQuadric(quadric)

def draw_powerups():
    global game
    for powerup in game.powerups:
        x, y, z, type_id = powerup
        glPushMatrix()
        glTranslatef(x, y + 0.2, z)
        rot_angle = math.degrees(math.atan2(game.player_pos[2] - z, game.player_pos[0] - x))
        glRotatef(rot_angle, 0, 1, 0)
        glColor3f(0.9, 0.9, 0.9)
        glutSolidCube(0.5)
        quadric = gluNewQuadric()
        if type_id == 0: ## Bomb powerup  Orange
            glColor3f(1.0, 0.5, 0.0)
            glTranslatef(0, 0.1, 0)
            gluSphere(quadric, 0.2, 8, 8)
            glColor3f(0.8, 0.8, 0.2)
            glTranslatef(0, 0.2, 0)
            gluCylinder(quadric, 0.05, 0.02, 0.15, 8, 2)
        elif type_id == 1: ## Range of powerup Red
            glColor3f(1.0, 0.0, 0.0)
            glBegin(GL_TRIANGLE_FAN)
            num_points = 8
            inner_radius = 0.1
            outer_radius = 0.25
            glVertex3f(0, 0.1, 0)
            for i in range(num_points + 1):
                angle = 2 * math.pi * i / num_points
                radius = outer_radius if i % 2 == 0 else inner_radius
                x = radius * math.cos(angle)
                z = radius * math.sin(angle)
                glVertex3f(x, 0.1, z)
            glEnd()
        elif type_id == 2: ## Speed Boost power-up Cyan
            glColor3f(0.0, 0.8, 1.0)
            glBegin(GL_TRIANGLES)
            glVertex3f(0, 0.1, 0.2)
            glVertex3f(-0.15, 0.1, 0.1)
            glVertex3f(-0.05, 0.1, 0.05)
            glVertex3f(-0.05, 0.1, 0.05)
            glVertex3f(0.05, 0.1, -0.05)
            glVertex3f(-0.15, 0.1, 0.1)
            glVertex3f(0.05, 0.1, -0.05)
            glVertex3f(-0.05, 0.1, -0.15)
            glVertex3f(0.15, 0.1, -0.2)
            glVertex3f(0.05, 0.1, -0.05)
            glVertex3f(0.15, 0.1, -0.2)
            glVertex3f(0.05, 0.1, -0.15)
            glEnd()
        gluDeleteQuadric(quadric)
        glPopMatrix()
        game.powerups[game.powerups.index(powerup)][1] = y + 0.03 * math.sin(time.time() * 2.0)

def draw_explosions():
    global game
    for bomb in game.active_bombs + game.boss_bombs:
        if bomb[3] <= 0:
            x, y, z, _, explosion_range = bomb
            explosion_radius = explosion_range * CELL_SIZE

            #explosion circle
            glPushMatrix()
            glTranslatef(x, y + 0.01, z)
            glColor3f(1, 1, 0)
            quadric = gluNewQuadric()
            glRotatef(90, 1, 0, 0)
            gluDisk(quadric, 0, explosion_radius, 64, 1)
            glPopMatrix()

            #explosion sphere
            glPushMatrix()
            glTranslatef(x, y + 0.01, z)
            glColor3f(1, 0.5, 0)
            gluSphere(quadric, explosion_radius * 0.3, 16, 16)
            glPopMatrix()
            gluDeleteQuadric(quadric)

def init_opengl():  #rendering opengl
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glLightfv(GL_LIGHT0, GL_POSITION, [0.0, 10.0, 0.0, 1.0])
    glLightfv(GL_LIGHT0, GL_AMBIENT, [0.2, 0.2, 0.2, 1.0])
    glLightfv(GL_LIGHT0, GL_DIFFUSE, [0.8, 0.8, 0.8, 1.0])
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT, GL_AMBIENT_AND_DIFFUSE)
    glClearColor(0.5, 0.8, 1.0, 1.0)

def display():
    global game
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    x, y, z = game.player_pos

    # Set camera to follow boss
    gluLookAt(
        x + game.camera_pos[0], y + game.camera_pos[1], z + game.camera_pos[2],
        x, y + 1.0, z,
        0.0, 1.0, 0.0
    )
    draw_arena()
    draw_obstacles()
    draw_snow_particles()
    draw_powerups()
    draw_bombs()
    draw_explosions()
    draw_player()
    draw_enemies()
    draw_boss()
    if game.invincible and game.game_running:
        draw_text(15, 500, "CHEATS ENABLED", GLUT_BITMAP_TIMES_ROMAN_24, (1.0, 0.84, 0.0))
    if not game.game_running and game.game_over_time:
        draw_text(300, 300, "Game Over", GLUT_BITMAP_HELVETICA_18, (1.0, 0.0, 0.0))
        draw_text(300, 280, "Press 'R' to Play Again", GLUT_BITMAP_HELVETICA_18, (1.0, 0.0, 0.0))
        draw_text(300, 260, f"Final Score: {game.score}", GLUT_BITMAP_HELVETICA_18, (1.0, 1.0, 1.0))
    else:
        draw_text(15, 560, f"Score: {game.score}", GLUT_BITMAP_HELVETICA_18, (1.0, 0, 0))
        draw_text(15, 540, f"Time: {max(0, game.game_timer):.1f}s", GLUT_BITMAP_HELVETICA_18, (1.0, 0, 0))
        draw_text(15, 520, "2 bombs max", GLUT_BITMAP_HELVETICA_18,(1.0, 0, 0))
        draw_text(15, 500, f"Boss Lives Left: {max(1, 5 - game.boss_defeats)}", GLUT_BITMAP_HELVETICA_18, (1.0, 0, 0))
    glutSwapBuffers()

def reshape(width, height):
    if height == 0:
        height = 1
    glViewport(0, 0, width, height)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45.0, width / height, 0.1, 300.0)
    glMatrixMode(GL_MODELVIEW)

def keyboard(key, x, y):
    global game
    if key == b'\x1b': # Escape key
        game.game_running = False
        glutLeaveMainLoop()  # Exit game
    elif key == b' ' and game.game_running:  # Space key to place bomb
        place_bomb()
    elif key == b'r' and not game.game_running:
        reset_game()
    elif key == b'i':   # I key to toggle invincibility
        game.invincible = not game.invincible
        print(f"Invincibility {'ENABLED' if game.invincible else 'DISABLED'}")
    if game.game_running:   # Movement keys
        if key in (b'w', b's', b'a', b'd'):
            if not game.timer_started:
                game.start_time = time.time()
                game.timer_started = True
            game.keys_pressed.add({b'w': 'up', b's': 'down', b'a': 'left', b'd': 'right'}[key])
    glutPostRedisplay()

def keyboard_up(key, x, y):
    global game
    if key in (b'w', b's', b'a', b'd'):
        game.keys_pressed.discard({b'w': 'up', b's': 'down', b'a': 'left', b'd': 'right'}[key])
    glutPostRedisplay()

def special(key, x, y):
    global game
    if game.game_running:
        move_speed = 1.0 # Camera movement speed
        max_offset = 60.0
        min_y_offset = 10.0
        max_y_offset = 25.0
        default_pos = [0.0, 18.0, 24.0]

        #camera up/down/left/right
        if key == GLUT_KEY_UP:
            game.camera_pos[1] = min(default_pos[1] + max_y_offset, game.camera_pos[1] + move_speed)
        elif key == GLUT_KEY_DOWN:
            game.camera_pos[1] = max(default_pos[1] - min_y_offset, game.camera_pos[1] - move_speed)
        elif key == GLUT_KEY_LEFT:
            game.camera_pos[0] = max(default_pos[0] - max_offset, game.camera_pos[0] - move_speed)
        elif key == GLUT_KEY_RIGHT:
            game.camera_pos[0] = min(default_pos[0] + max_offset, game.camera_pos[0] + move_speed)
        glutPostRedisplay()

def can_move_to(x, z):
    global game
    if math.hypot(x, z) > ARENA_RADIUS - 0.4:   # Check if outside arena boundary
        return False
    for obstacle in game.obstacles: #Validates player movement to avoid obstacles.
        ox, _, oz = obstacle
        dist = math.hypot(x - ox, z - oz)
        if dist < CELL_SIZE * 0.8: # Check for obstacle collision
            return False
    return True

def place_bomb():
    global game
    if len(game.active_bombs) >= 2:  # Limit to 2 bombs
        return
    x, y, z = game.player_pos
    grid_x = round(x / CELL_SIZE) * CELL_SIZE
    grid_z = round(z / CELL_SIZE) * CELL_SIZE
    for bomb in game.active_bombs + game.boss_bombs:
        bx, _, bz, _, _ = bomb
        if math.hypot(bx - grid_x, bz - grid_z) < 0.1:
            return
    game.active_bombs.append([grid_x, y, grid_z, BOMB_TIMER, game.player_range])
    print(f"Player bomb placed at ({grid_x:.2f}, {grid_z:.2f})")
    if game.boss_active and game.boss is not None:
        bx, _, bz, _, bhp = game.boss
        print(f"Boss status after player bomb placement: pos=({bx:.2f}, {bz:.2f}), health={bhp}, active={game.boss_active}, defeats={game.boss_defeats}")

def place_boss_bomb():
    global game
    if not game.boss_active or game.boss is None or len(game.boss_bombs) >= 2:
        return
    x, y, z, _, _ = game.boss
    grid_x = round(x / CELL_SIZE) * CELL_SIZE
    grid_z = round(z / CELL_SIZE) * CELL_SIZE
    for bomb in game.active_bombs + game.boss_bombs:
        bx, _, bz, _, _ = bomb
        if math.hypot(bx - grid_x, bz - grid_z) < 0.1:
            return
    game.boss_bombs.append([grid_x, y, grid_z, BOMB_TIMER, game.player_range])
    print(f"Boss bomb placed at ({grid_x:.2f}, {grid_z:.2f}), total boss bombs={len(game.boss_bombs)}")

def handle_powerup_collision():
    global game
    x, y, z = game.player_pos
    for i in range(len(game.powerups) - 1, -1, -1):
        px, py, pz, ptype = game.powerups[i]
        dist = math.hypot(x - px, z - pz)
        if dist < 0.8:  # Check for collision
            if ptype == 0:
                game.player_bombs = min(game.player_bombs + 1, MAX_BOMBS)
                print("Powerup collected: Extra Bomb")
            elif ptype == 1:
                game.player_range += 1 # Increase range
                print("Powerup collected: Extra Range")
            elif ptype == 2:
                game.player_speed *= 1.2 # Increase speed
                print("Powerup collected: Speed Boost")
            game.powerups.pop(i)  # Remove power-up
            game.score += 100

def spawn_boss():
    global game
    max_attempts = 100
    boss_spawned = False
    player_x, _, player_z = game.player_pos
    for _ in range(max_attempts):
        angle = random.uniform(0, 2 * math.pi)
        radius = random.uniform(ARENA_RADIUS * 0.3, ARENA_RADIUS * 0.8)
        spawn_x = radius * math.cos(angle)
        spawn_z = radius * math.sin(angle)
        if math.hypot(spawn_x, spawn_z) + 1.0 > ARENA_RADIUS or \
           math.hypot(spawn_x - player_x, spawn_z - player_z) < 5.0:
            continue
        obstacle_collision = False
        for ox, _, oz in game.obstacles:
            if math.hypot(ox - spawn_x, oz - spawn_z) < 1.5:
                obstacle_collision = True
                break
        if not obstacle_collision:
            game.boss = [spawn_x, 0.0, spawn_z, random.uniform(0, 2 * math.pi), 2]
            game.boss_active = True
            boss_spawned = True
            init_snow_particles()
            game.boss_spawned = True
            print(f"Boss spawned at ({spawn_x:.2f}, {spawn_z:.2f}), health=2, active={game.boss_active}, defeats={game.boss_defeats}")
            break
    if not boss_spawned:
        game.boss = [0.0, 0.0, 0.0, random.uniform(0, 2 * math.pi), 2]
        game.boss_active = True
        game.boss_spawned = True
        init_snow_particles()
        print(f"Boss spawned at default (0.0, 0.0), health=2, active={game.boss_active}, defeats={game.boss_defeats}")

def process_explosions():
    global game
    player_dead = False
    # Check regular enemies near bomb to explosion
    for bomb in game.active_bombs + game.boss_bombs:
        if bomb[3] > 0:  # Only check bombs haven't exploded yet
            bx, _, bz, _, _ = bomb
            for enemy in game.enemies:
                ex, _, ez, _ = enemy
                dist = math.hypot(ex - bx, ez - bz)
                if dist < 2 * CELL_SIZE:  # Enemy within 2 grid indexes
                    bomb[3] = 0  # Trigger explosion
                    print(f"Enemy triggered bomb explosion at ({bx:.2f}, {bz:.2f})")
                    break
    # Process explosions
    for bomb_list in [game.active_bombs, game.boss_bombs]:
        for bomb_idx in range(len(bomb_list) - 1, -1, -1):
            bomb = bomb_list[bomb_idx]
            bomb[3] -= game.elapsed_time
            x, y, z, _, explosion_range = bomb
            explosion_radius = explosion_range * CELL_SIZE
            if bomb[3] <= 0 and bomb[3] > -0.5:  # Explosion active
                print(f"Explosion at ({x:.2f}, {z:.2f}), range={explosion_range}")
                for obs_idx in range(len(game.obstacles) - 1, -1, -1):  # Destroy obstacles
                    ox, oy, oz = game.obstacles[obs_idx]
                    dist = math.hypot(ox - x, oz - z)
                    if dist <= explosion_radius + CELL_SIZE * 0.4:
                        game.obstacles.pop(obs_idx)
                        game.score += 50
                        if random.random() < POWERUP_CHANCE:
                            game.powerups.append([ox, 0.0, oz, random.randint(0, 2)])
                
                # Check player collision
                px, py, pz = game.player_pos
                player_dist = math.hypot(px - x, pz - z)
                if player_dist < explosion_radius + 0.4 and not player_dead and not game.invincible:
                    player_dead = True
                    bomb[3] = -0.1
                    game_over("Player hit by explosion!")
                    game.player_visible = False
                
                # Destroy enemies
                for enemy_idx in range(len(game.enemies) - 1, -1, -1):
                    ex, ey, ez, _ = game.enemies[enemy_idx]
                    enemy_dist = math.hypot(ex - x, ez - z)
                    if enemy_dist < explosion_radius + 0.4:
                        game.enemies.pop(enemy_idx)
                        game.score += 200
                
                # Damage boss
                if game.boss_active and game.boss is not None:
                    bx, by, bz, bdir, bhp = game.boss
                    boss_dist = math.hypot(bx - x, bz - z)
                    boss_radius = 0.7 * 2.5
                    if boss_dist < explosion_radius + boss_radius:
                        game.boss[4] -= 1
                        print(f"Boss hit at ({bx:.2f}, {bz:.2f})! Health reduced to {game.boss[4]}, defeats={game.boss_defeats}")
                        game.score += 500
                        if game.boss[4] <= 0: # Reduce boss health
                            print(f"Boss defeated! Defeats: {game.boss_defeats}, timer={game.game_timer:.1f}s")
                            if game.game_timer > 0: # Respawn boss
                                max_attempts = 100
                                boss_spawned = False
                                player_x, _, player_z = game.player_pos
                                for _ in range(max_attempts):
                                    angle = random.uniform(0, 2 * math.pi)
                                    radius = random.uniform(ARENA_RADIUS * 0.3, ARENA_RADIUS * 0.8)
                                    spawn_x = radius * math.cos(angle)
                                    spawn_z = radius * math.sin(angle)
                                    if math.hypot(spawn_x, spawn_z) + 1.0 > ARENA_RADIUS:
                                        continue
                                    obstacle_collision = False
                                    for ox, _, oz in game.obstacles:
                                        if math.hypot(ox - spawn_x, oz - spawn_z) < 1.5:
                                            obstacle_collision = True
                                            break
                                    if obstacle_collision or math.hypot(spawn_x - player_x, spawn_z - player_z) < 5.0:
                                        continue
                                    game.boss = [spawn_x, 0.0, spawn_z, random.uniform(0, 2 * math.pi), 3]
                                    game.boss_active = True
                                    boss_spawned = True
                                    print(f"Boss respawned at ({spawn_x:.2f}, {spawn_z:.2f}), health=3, active={game.boss_active}, defeats={game.boss_defeats}")
                                    init_snow_particles()
                                    break
                                if not boss_spawned:
                                    game.boss = [0.0, 0.0, 0.0, random.uniform(0, 2 * math.pi), 3]
                                    game.boss_active = True
                                    print(f"Boss respawned at default (0.0, 0.0), health=3, active={game.boss_active}, defeats={game.boss_defeats}")
                                    init_snow_particles()
                            else:
                                game.score += 1000
                                game.boss = None
                                game.boss_active = False
                                game.boss_defeated_time = time.time()
                                print("Boss defeated, timer expired")
            if bomb[3] < -0.5: # Remove bomb
                bomb_list.pop(bomb_idx)
                print(f"Bomb removed at ({x:.2f}, {z:.2f}), boss bombs={len(game.boss_bombs)}, player bombs={len(game.active_bombs)}")

def move_enemies():
    global game
    for enemy in game.enemies:
        x, y, z, direction = enemy
        px, _, pz = game.player_pos
        dx = px - x
        dz = pz - z
        desired_dir = math.atan2(dz, dx)  # Direction toward player
        max_turn = 0.2
        angle_diff = (desired_dir - direction) % (2 * math.pi)

        # Adjust direction smoothly
        if angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        direction += max(0, min(max_turn, angle_diff)) if angle_diff > 0 else min(0, max(-max_turn, angle_diff))
        direction %= 2 * math.pi
        speed = game.enemy_speed
        new_x = x + math.cos(direction) * speed
        new_z = z + math.sin(direction) * speed

        # Check if new position is outside arena
        if math.hypot(new_x, new_z) > ARENA_RADIUS - 0.4:
            direction = math.atan2(-z, -x) + random.uniform(-0.5, 0.5)
            direction %= 2 * math.pi
            enemy[3] = direction
            continue
        collision = False
        for obstacle in game.obstacles:
            ox, _, oz = obstacle
            if math.hypot(new_x - ox, new_z - oz) < CELL_SIZE * 0.8:
                collision = True
                break
        if collision:
            direction += random.uniform(0.5, 1.0)  # Randomly adjust direction
            direction %= 2 * math.pi
        else:
            enemy[0] = new_x
            enemy[2] = new_z
        enemy[3] = direction

        # Check for player collision
        player_dist = math.hypot(x - px, z - pz)
        if player_dist < 0.8 and not game.invincible:
            game_over("Enemy caught you!")
            return

def move_boss():
    global game
    if not game.boss_active or game.boss is None:
        return
    x, y, z, direction, health = game.boss
    px, _, pz = game.player_pos
    dx = px - x
    dz = pz - z
    dist = math.hypot(dx, dz)
    if dist > 0.01:
        dir_to_player = math.atan2(dz, dx)
        speed = game.boss_speed
        x += math.cos(dir_to_player) * speed
        z += math.sin(dir_to_player) * speed
        game.boss[0] = x
        game.boss[2] = z
        game.boss[3] = dir_to_player
    
    # player collision
    if math.hypot(x - px, z - pz) < 1.1 and not game.invincible:
        game_over("The boss crushed you!")
    # Randomly place a boss bomb
    if random.random() < 0.01 and game.game_running:  # 1% chance per frame
        place_boss_bomb()

def reset_game():
    global game
    game = GameState()
    game.player_visible = True
    game.boss_defeats = 0
    game.player_rebirths = 0
    game.boss_spawned = False
    init_snow_particles()

def update():
    global game
    current_time = time.time()  #Time
    game.elapsed_time = current_time - game.last_update
    game.last_update = current_time
    update_snow_particles()
    process_explosions()
    if game.timer_started and game.game_running:
        game.game_timer = max(0, GAME_TIME_LIMIT - (current_time - game.start_time))
        if game.game_timer <= 0:
            game_over("Time's up! Game over!")
        elif not game.boss_spawned and (GAME_TIME_LIMIT - game.game_timer) >= 10.0 and not game.boss_active and game.boss is None:
            spawn_boss()
    if not game.game_running:
        glutPostRedisplay()
        return
    move_dist = game.player_speed * game.elapsed_time * 60
    x, y, z = game.player_pos
    new_x, new_z = x, z
    dx, dz = 0, 0
    if 'up' in game.keys_pressed:  #Player Movement
        dz -= 1
    if 'down' in game.keys_pressed:
        dz += 1
    if 'left' in game.keys_pressed:
        dx -= 1
    if 'right' in game.keys_pressed:
        dx += 1
    if dx != 0 or dz != 0:
        length = math.hypot(dx, dz)
        norm_dx = dx / length
        norm_dz = dz / length
        cand_x = x + norm_dx * move_dist
        cand_z = z + norm_dz * move_dist
        if can_move_to(cand_x, z):
            new_x = cand_x
        if can_move_to(x, cand_z):
            new_z = cand_z
        game.player_facing = math.atan2(-norm_dx, norm_dz)
    game.player_pos[0] = new_x
    game.player_pos[2] = new_z
    handle_powerup_collision()
    move_enemies()
    if game.boss_active and game.boss is not None:
        move_boss()
        bx, _, bz, _, bhp = game.boss
        print(f"Boss update: pos=({bx:.2f}, {bz:.2f}), health={bhp}, active={game.boss_active}, defeats={game.boss_defeats}")
    glutPostRedisplay()

def main():
    global game
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(800, 600)
    glutInitWindowPosition(100, 100)
    glutCreateWindow(b"BombSphere")
    game = GameState()
    init_opengl()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutKeyboardUpFunc(keyboard_up)
    glutSpecialFunc(special)
    glutIdleFunc(update)
    glutMainLoop()

if __name__ == "__main__":
    main()