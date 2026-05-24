"""
╔══════════════════════════════════════════════════════════════════════╗
║          MYSTIC REALM DEFENDER v3.0  -  ARCANE DEFENSE              ║
║   2D Survival Game  |  AI Algorithms: BFS / DFS / A*               ║
║                                                                      ║
║  SKILLS:                                                             ║
║    Q - FROST NOVA       : Freeze all nearby enemies                  ║
║    E - THUNDER STORM    : Chain lightning strikes                    ║
║    R - ARCANE SHIELD    : Magic shield absorbs damage                ║
║    F - FIRE RING        : Ring of fire damages nearby enemies        ║
║    T - TELEPORT         : Blink to cursor position                   ║
║                                                                      ║
║  NEW IN v3.0:                                                        ║
║    - 2 new skills: Fire Ring + Teleport                              ║
║    - Critical hits system (flashy golden crits)                      ║
║    - Leveling system with stat boosts                                ║
║    - Enemy projectiles (Boss & Elite fire back!)                     ║
║    - Animated tile map with day/night cycle tint                     ║
║    - NPC Merchants between waves                                     ║
║    - Persistent leaderboard (JSON save)                              ║
║    - Improved HUD with mini-map                                      ║
║    - Screen shake on damage / boss events                            ║
║    - All text in English (no font encoding issues)                   ║
╚══════════════════════════════════════════════════════════════════════╝

Install:  pip install pygame numpy
Run:      python mystic_realm_defender_v3.py

Controls:
  WASD / Arrow Keys  - Move
  Left Click / SPACE - Fire spell toward cursor
  Q                  - Frost Nova  (freeze nearby)
  E                  - Thunder Storm  (chain lightning)
  R                  - Arcane Shield  (absorb damage)
  F                  - Fire Ring  (burn nearby)
  T                  - Teleport  (blink to cursor)
  P / ESC            - Pause
  F1                 - Debug Mode (show AI paths)
  M                  - Toggle Music
"""

import pygame
import sys
import math
import random
import heapq
import json
import os
import struct
from collections import deque
from typing import List, Tuple, Optional, Dict

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# ══════════════════════════════════════════════════════════════
#  FONT HELPER
# ══════════════════════════════════════════════════════════════
_FONT_CACHE: Dict = {}

def get_font(size: int, bold: bool = False, mono: bool = False) -> pygame.font.Font:
    key = (size, bold, mono)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if mono:
        candidates = ["dejavusansmono", "couriernew", "liberationmono", "consolas", "monospace", "freemono"]
    else:
        candidates = ["dejavusans", "liberationsans", "freesans", "ubuntu", "arial", "sans"]
    font = None
    available = [f.lower() for f in pygame.font.get_fonts()]
    for name in candidates:
        if name.replace(" ", "") in available or name in available:
            try:
                font = pygame.font.SysFont(name, size, bold=bold)
                break
            except Exception:
                continue
    if font is None:
        font = pygame.font.SysFont(None, size, bold=bold)
    _FONT_CACHE[key] = font
    return font

# ══════════════════════════════════════════════════════════════
#  CONSTANTS
# ══════════════════════════════════════════════════════════════
SCREEN_W, SCREEN_H = 1280, 720
HUD_W               = 300
GAME_W              = SCREEN_W - HUD_W
FPS                 = 60
TITLE               = "MYSTIC REALM DEFENDER v3.0"

TILE     = 48
MAP_COLS = 30
MAP_ROWS = 22
MAP_PX_W = MAP_COLS * TILE
MAP_PX_H = MAP_ROWS * TILE

PLAYER_SPEED   = 225
PLAYER_MAX_HP  = 100
SPELL_COOLDOWN = 0.60
SPELL_SPEED    = 360
SPELL_RADIUS   = 9
FOG_RADIUS     = 230
COMBO_WINDOW   = 3.0
CRIT_CHANCE    = 0.15   # 15% base crit

SAVE_FILE = "mrd_save_v3.json"
SAMPLE_RATE = 22050

# Skills
SKILL_FROST_CD      = 8.0
SKILL_THUNDER_CD    = 12.0
SKILL_SHIELD_CD     = 15.0
SKILL_FIRERING_CD   = 10.0
SKILL_TELEPORT_CD   = 6.0
FROST_RADIUS        = 190
THUNDER_STRIKES     = 6
SHIELD_DURATION     = 4.0
SHIELD_ABSORB       = 60
FIRERING_RADIUS     = 140
FIRERING_DURATION   = 2.5

# Tile IDs
T_GRASS = 0
T_TREE  = 1
T_ROCK  = 2
WALKABLE = {T_GRASS}

# Colors
C_BG        = (10,  12,  28)
C_PANEL     = (16,  20,  45)
C_CARD      = (24,  30,  58)
C_BORDER    = (50,  60, 100)
C_PURPLE    = (139, 92,  246)
C_PURPLE_D  = (91,  33,  182)
C_PURPLE_L  = (196, 167, 253)
C_CYAN      = (34,  211, 238)
C_GREEN     = (52,  211, 153)
C_RED       = (239, 68,  68)
C_ORANGE    = (251, 146, 60)
C_GOLD      = (234, 179, 8)
C_WHITE     = (226, 232, 240)
C_GRAY      = (100, 116, 139)
C_GRAY_L    = (148, 163, 184)
C_HP_GREEN  = (74,  222, 128)
C_HP_RED    = (239, 68,  68)
C_WAVE_BLUE = (96,  165, 250)
C_BFS       = (139, 92,  246)
C_DFS       = (52,  211, 153)
C_ASTAR     = (251, 191, 36)
C_FROST     = (147, 210, 255)
C_THUNDER   = (255, 230, 80)
C_SHIELD    = (80,  200, 255)
C_FIRE      = (255, 100, 30)
C_FIRE_L    = (255, 200, 60)
C_CRIT      = (255, 220, 0)
C_TELE      = (180, 100, 255)
C_EXP       = (120, 255, 140)

# Enemy definitions
ENEMY_DEFS = {
    "goblin": dict(name="Goblin",       hp=60,   spd=135, dmg=8,  crystal=2,  score=10,  col=(34,197,94),  sz=22, algo="BFS",   projectile=False),
    "orc":    dict(name="Orc Warrior",  hp=160,  spd=100, dmg=20, crystal=5,  score=25,  col=(234,88,12),  sz=28, algo="DFS",   projectile=False),
    "shadow": dict(name="Shadow Beast", hp=95,   spd=165, dmg=15, crystal=4,  score=20,  col=(139,92,246), sz=24, algo="DFS",   projectile=False),
    "elite":  dict(name="Elite Hunter", hp=260,  spd=125, dmg=30, crystal=10, score=50,  col=(251,191,36), sz=30, algo="ASTAR", projectile=True),
    "boss":   dict(name="Mystic Boss",  hp=900,  spd=80,  dmg=50, crystal=40, score=250, col=(220,38,38),  sz=44, algo="ASTAR", projectile=True),
    "specter":dict(name="Specter",      hp=70,   spd=200, dmg=12, crystal=3,  score=15,  col=(100,200,255),sz=20, algo="BFS",   projectile=False),
    "golem":  dict(name="Stone Golem",  hp=400,  spd=55,  dmg=35, crystal=18, score=80,  col=(130,120,100),sz=36, algo="ASTAR", projectile=False),
}

WAVE_DATA = [
    {"enemies": [("goblin",6)],                                               "interval": 2200},
    {"enemies": [("goblin",6), ("orc",2)],                                    "interval": 2000},
    {"enemies": [("goblin",5), ("orc",3), ("shadow",3)],                      "interval": 1800},
    {"enemies": [("goblin",7), ("orc",4), ("shadow",4), ("elite",1)],         "interval": 1600},
    {"enemies": [("orc",4), ("shadow",5), ("elite",2), ("boss",1)],           "interval": 1400},
    {"enemies": [("goblin",8), ("orc",5), ("shadow",6), ("elite",3)],         "interval": 1200},
    {"enemies": [("shadow",6), ("elite",4), ("golem",2), ("boss",1)],         "interval": 1100},
    {"enemies": [("specter",8), ("elite",5), ("golem",2), ("boss",2)],        "interval": 1000},
    {"enemies": [("shadow",10), ("specter",6), ("elite",6), ("boss",2)],      "interval": 900},
    {"enemies": [("golem",4), ("elite",6), ("boss",3), ("specter",8)],        "interval": 800},
]

SHOP_BASE_SPELL = 6
SHOP_BASE_HP    = 5
SHOP_SPELL_INC  = 5
SHOP_HP_INC     = 4

# ══════════════════════════════════════════════════════════════
#  SOUND SYNTHESIS
# ══════════════════════════════════════════════════════════════
def _make_sound_numpy(samples):
    samples = np.clip(samples, -1.0, 1.0)
    pcm = (samples * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    return pygame.sndarray.make_sound(stereo)

def _make_sound_pure(data_left):
    buf = bytearray()
    for v in data_left:
        v = max(-32768, min(32767, int(v)))
        buf += struct.pack('<h', v)
        buf += struct.pack('<h', v)
    return pygame.mixer.Sound(buffer=bytes(buf))

def _synth(dur, build_fn):
    n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        return _make_sound_numpy(build_fn(t, n))
    else:
        data = []
        for i in range(n):
            t = i / SAMPLE_RATE
            data.append(int(build_fn(t, i, n) * 32767))
        return _make_sound_pure(data)

def synth_spell_fire():
    dur = 0.18; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        freq = np.linspace(900, 300, n)
        phase = np.cumsum(freq / SAMPLE_RATE * 2 * np.pi)
        return _make_sound_numpy((0.5*np.sin(phase) + 0.2*np.sin(phase*2.1)) * np.exp(-t*8))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; freq = 900-600*(i/n)
            data.append(int(math.sin(2*math.pi*freq*t)*0.5*math.exp(-t*8)*32767))
        return _make_sound_pure(data)

def synth_crit_hit():
    dur = 0.12; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        w = (np.sin(2*np.pi*1200*t)*0.4 + np.sin(2*np.pi*1800*t)*0.3 +
             np.random.uniform(-0.2,0.2,n))
        return _make_sound_numpy(w * np.exp(-t*12))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            data.append(int((math.sin(2*math.pi*1200*t)*0.4+random.uniform(-0.2,0.2))*math.exp(-t*12)*32767))
        return _make_sound_pure(data)

def synth_enemy_hit():
    dur = 0.10; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        return _make_sound_numpy((np.random.uniform(-1,1,n)*0.5 + 0.3*np.sin(2*np.pi*220*t)) * np.exp(-t*20))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            data.append(int((random.uniform(-1,1)*0.5+0.3*math.sin(2*math.pi*220*t))*math.exp(-t*20)*32767))
        return _make_sound_pure(data)

def synth_enemy_die():
    dur = 0.3; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        freq = np.linspace(180, 60, n)
        phase = np.cumsum(freq / SAMPLE_RATE * 2 * np.pi)
        return _make_sound_numpy((np.sin(phase)*0.6 + np.random.uniform(-0.3,0.3,n)) * np.exp(-t*7))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; freq = 180-120*(i/n)
            data.append(int((math.sin(2*math.pi*freq*t)*0.6+random.uniform(-0.3,0.3))*math.exp(-t*7)*32767))
        return _make_sound_pure(data)

def synth_player_hurt():
    dur = 0.25; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        freq = np.linspace(400, 200, n)
        phase = np.cumsum(freq / SAMPLE_RATE * 2 * np.pi)
        return _make_sound_numpy((0.6*np.sin(phase)+0.3*np.sin(phase*1.5)) * np.exp(-t*6))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; freq = 400-200*(i/n)
            data.append(int(0.6*math.sin(2*math.pi*freq*t)*math.exp(-t*6)*32767))
        return _make_sound_pure(data)

def synth_frost_nova():
    dur = 0.5; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        noise = np.convolve(np.random.uniform(-1,1,n), np.ones(40)/40, mode='same')
        tone = np.sin(2*np.pi*800*t)*0.3 + np.sin(2*np.pi*1200*t)*0.2
        env = np.minimum(t*15,1.0) * np.exp(-t*4)
        return _make_sound_numpy((noise*0.8+tone) * env * 0.7)
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            env = min(t*15,1.0)*math.exp(-t*4)
            data.append(int((random.uniform(-1,1)*0.5+math.sin(2*math.pi*800*t)*0.3)*env*32767))
        return _make_sound_pure(data)

def synth_thunder():
    dur = 0.4; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        crack = np.random.uniform(-1,1,n)
        crack[:int(0.02*SAMPLE_RATE)] *= 5
        freq = np.linspace(200,40,n)
        phase = np.cumsum(freq/SAMPLE_RATE*2*np.pi)
        return _make_sound_numpy(np.clip((crack*0.5+np.sin(phase)*0.4)*np.exp(-t*8),-1,1))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; env = math.exp(-t*8)
            crack = random.uniform(-1,1)*(5 if i < int(0.02*SAMPLE_RATE) else 1)
            data.append(int(max(-1,min(1,(crack*0.5+math.sin(2*math.pi*(200-160*(i/n))*t)*0.4)*env))*32767))
        return _make_sound_pure(data)

def synth_shield_up():
    dur = 0.4; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        w = np.sin(2*np.pi*880*t)*0.4 + np.sin(2*np.pi*1320*t)*0.3 + np.sin(2*np.pi*1760*t)*0.2
        return _make_sound_numpy(w * np.exp(-t*5))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            data.append(int((math.sin(2*math.pi*880*t)*0.4+math.sin(2*math.pi*1320*t)*0.3)*math.exp(-t*5)*32767))
        return _make_sound_pure(data)

def synth_fire_ring():
    dur = 0.35; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        noise = np.random.uniform(-1,1,n)
        tone = np.sin(2*np.pi*300*t)*0.5 + np.sin(2*np.pi*600*t)*0.2
        env = np.minimum(t*10,1.0)*np.exp(-t*5)
        return _make_sound_numpy((noise*0.4+tone)*env)
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; env = min(t*10,1.0)*math.exp(-t*5)
            data.append(int((random.uniform(-1,1)*0.4+math.sin(2*math.pi*300*t)*0.5)*env*32767))
        return _make_sound_pure(data)

def synth_teleport():
    dur = 0.3; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        freq = np.linspace(200,1800,n)
        phase = np.cumsum(freq/SAMPLE_RATE*2*np.pi)
        env = np.exp(-t*6)*(1-np.exp(-t*30))
        return _make_sound_numpy(np.sin(phase)*env*0.6)
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE; freq = 200+1600*(i/n)
            data.append(int(math.sin(2*math.pi*freq*t)*math.exp(-t*6)*0.6*32767))
        return _make_sound_pure(data)

def synth_crystal_pickup():
    dur = 0.25; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        w = np.sin(2*np.pi*1046*t)*0.5+np.sin(2*np.pi*1318*t)*0.3+np.sin(2*np.pi*1568*t)*0.2
        return _make_sound_numpy(w*np.exp(-t*8))
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            data.append(int(math.sin(2*math.pi*1046*t)*0.5*math.exp(-t*8)*32767))
        return _make_sound_pure(data)

def synth_wave_complete():
    dur = 0.8; n = int(SAMPLE_RATE * dur)
    notes = [523, 659, 784, 1047]
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        wave_data = np.zeros(n)
        seg = n // len(notes)
        for i, note in enumerate(notes):
            s, e = i*seg, min((i+1)*seg, n)
            tt = t[s:e]-t[s]
            wave_data[s:e] = np.sin(2*np.pi*note*tt)*np.exp(-tt*4)
        return _make_sound_numpy(wave_data*0.6)
    else:
        data = [0]*n
        seg = n//len(notes)
        for i, note in enumerate(notes):
            for j in range(seg):
                idx = i*seg+j
                if idx >= n: break
                t = j/SAMPLE_RATE
                data[idx] = int(math.sin(2*math.pi*note*t)*math.exp(-t*4)*0.6*32767)
        return _make_sound_pure(data)

def synth_level_up():
    dur = 0.6; n = int(SAMPLE_RATE * dur)
    if HAS_NUMPY:
        t = np.linspace(0, dur, n)
        w = (np.sin(2*np.pi*523*t)+np.sin(2*np.pi*784*t)+np.sin(2*np.pi*1047*t))*0.3
        env = np.minimum(t*8,1.0)*np.exp(-t*3)
        return _make_sound_numpy(w*env)
    else:
        data = []
        for i in range(n):
            t = i/SAMPLE_RATE
            data.append(int(math.sin(2*math.pi*523*t)*0.3*min(t*8,1.0)*math.exp(-t*3)*32767))
        return _make_sound_pure(data)

class MusicSynth:
    def __init__(self):
        self.volume = 0.3
        self._timer = 0
        self._idx = 0
        self._interval = 1.8
        self._segments = []
        if HAS_NUMPY:
            prog = [([220,277,330],0.9),([175,220,262],0.9),([261,330,392],0.9),([196,247,294],0.9)]
            for notes, dur in prog * 4:
                n = int(SAMPLE_RATE * dur)
                t = np.linspace(0, dur, n)
                w = sum(np.sin(2*np.pi*f*t)*0.15 + np.sin(2*np.pi*f*0.5*t)*0.08 for f in notes)
                env = np.minimum(t*8,1.0) * np.minimum((dur-t)*8,1.0)
                self._segments.append(_make_sound_numpy(w*env*self.volume))

    def update(self, dt, on):
        if not on or not self._segments: return
        self._timer -= dt
        if self._timer <= 0:
            seg = self._segments[self._idx % len(self._segments)]
            seg.set_volume(self.volume)
            seg.play()
            self._idx += 1
            self._timer = self._interval

class SoundManager:
    def __init__(self):
        self.sfx_on = True; self.music_on = True
        self.sfx_vol = 70; self.music_vol = 40
        self.sounds = {}; self.music = MusicSynth()
        self._load()

    def _load(self):
        try:
            self.sounds = {
                "spell":    synth_spell_fire(),
                "crit":     synth_crit_hit(),
                "hit":      synth_enemy_hit(),
                "die":      synth_enemy_die(),
                "hurt":     synth_player_hurt(),
                "frost":    synth_frost_nova(),
                "thunder":  synth_thunder(),
                "shield":   synth_shield_up(),
                "fire":     synth_fire_ring(),
                "teleport": synth_teleport(),
                "crystal":  synth_crystal_pickup(),
                "wave_end": synth_wave_complete(),
                "level_up": synth_level_up(),
            }
            for s in self.sounds.values():
                s.set_volume(self.sfx_vol/100)
        except Exception as e:
            print(f"[Sound] {e}")

    def play(self, name, vol=None):
        if not self.sfx_on: return
        s = self.sounds.get(name)
        if s:
            s.set_volume((vol if vol else self.sfx_vol)/100)
            s.play()

    def update(self, dt):
        self.music.set_volume = lambda v: None  # noop
        self.music.volume = self.music_vol / 100
        self.music.update(dt, self.music_on)


# ══════════════════════════════════════════════════════════════
#  UTILITIES
# ══════════════════════════════════════════════════════════════
def dist(ax, ay, bx, by): return math.hypot(bx-ax, by-ay)

def draw_rounded_rect(surf, color, rect, radius=10, border=0, border_color=None):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border and border_color:
        pygame.draw.rect(surf, border_color, rect, border, border_radius=radius)

def draw_bar(surf, x, y, w, h, value, max_val, fg, bg=(40,45,75), radius=4):
    pygame.draw.rect(surf, bg, (x, y, w, h), border_radius=radius)
    fill = int(w * max(0, min(value, max_val)) / max(1, max_val))
    if fill > 0:
        pygame.draw.rect(surf, fg, (x, y, fill, h), border_radius=radius)

def world_to_tile(px, py): return int(px // TILE), int(py // TILE)
def tile_center(c, r):     return c*TILE + TILE//2, r*TILE + TILE//2

# Screen shake
_shake_timer = 0.0
_shake_intensity = 0.0

def add_shake(intensity, duration=0.25):
    global _shake_timer, _shake_intensity
    _shake_intensity = max(_shake_intensity, intensity)
    _shake_timer = max(_shake_timer, duration)

def get_shake_offset(dt):
    global _shake_timer, _shake_intensity
    _shake_timer = max(0, _shake_timer - dt)
    if _shake_timer <= 0:
        _shake_intensity = 0
        return 0, 0
    t = _shake_timer
    mag = _shake_intensity * t
    return random.uniform(-mag, mag), random.uniform(-mag, mag)


# ══════════════════════════════════════════════════════════════
#  MAP
# ══════════════════════════════════════════════════════════════
class GameMap:
    def __init__(self, seed=42):
        self.grid = self._generate(seed)
        self.surface = self._build_surface(seed)
        self.anim_t = 0.0

    def _generate(self, seed):
        rng = random.Random(seed)
        grid = [[T_GRASS]*MAP_COLS for _ in range(MAP_ROWS)]
        for r in range(MAP_ROWS):
            for c in range(MAP_COLS):
                if r == 0 or r == MAP_ROWS-1 or c == 0 or c == MAP_COLS-1:
                    grid[r][c] = T_TREE
                elif rng.random() < 0.07:
                    grid[r][c] = T_TREE
                elif rng.random() < 0.03:
                    grid[r][c] = T_ROCK
        cr, cc = MAP_ROWS//2, MAP_COLS//2
        for dr in range(-4, 5):
            for dc in range(-4, 5):
                nr, nc = cr+dr, cc+dc
                if 0 <= nr < MAP_ROWS and 0 <= nc < MAP_COLS:
                    grid[nr][nc] = T_GRASS
        return grid

    def _build_surface(self, seed):
        surf = pygame.Surface((MAP_PX_W, MAP_PX_H))
        rng = random.Random(seed+99)
        for r in range(MAP_ROWS):
            for c in range(MAP_COLS):
                t = self.grid[r][c]
                x, y = c*TILE, r*TILE
                if t == T_GRASS:
                    sh = rng.randint(-10, 10)
                    base = (26+sh, 46+sh, 22+sh)
                    pygame.draw.rect(surf, base, (x, y, TILE, TILE))
                    if (r+c) % 2 == 0:
                        alt = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
                        alt.fill((0,8,0,18)); surf.blit(alt, (x, y))
                    for _ in range(5):
                        gx = x + rng.randint(4, TILE-4)
                        gy = y + rng.randint(4, TILE-4)
                        gc = (30+sh, 60+sh+rng.randint(-5,5), 26+sh)
                        pygame.draw.circle(surf, gc, (gx, gy), rng.randint(1,3))
                    if rng.random() < 0.10:
                        fx = x + rng.randint(6, TILE-6)
                        fy = y + rng.randint(6, TILE-6)
                        col = rng.choice([(180,220,80),(220,200,60),(255,180,60),(200,120,200)])
                        pygame.draw.circle(surf, col, (fx, fy), 2)
                elif t == T_TREE:
                    pygame.draw.rect(surf, (12,22,12), (x, y, TILE, TILE))
                    pygame.draw.rect(surf, (18,35,15), (x+4, y+TILE//2, TILE-8, TILE//2-4), border_radius=3)
                    cx2, cy2 = x+TILE//2, y+TILE//2
                    for r2, col in [(22,(14,55,14)),(21,(18,70,18)),(15,(22,88,20)),(13,(26,105,24)),(10,(34,120,30)),(6,(46,140,40))]:
                        pygame.draw.circle(surf, col, (cx2, cy2-4), r2)
                    pygame.draw.rect(surf, (80,52,22), (cx2-4, cy2+6, 9, 16), border_radius=2)
                elif t == T_ROCK:
                    pygame.draw.rect(surf, (22,26,34), (x, y, TILE, TILE))
                    pygame.draw.ellipse(surf, (18,22,28), (x+4, y+14, 38, 24))
                    pygame.draw.ellipse(surf, (68,74,88), (x+6, y+10, 36, 26))
                    pygame.draw.ellipse(surf, (86,94,110), (x+11, y+13, 24, 18))
                    pygame.draw.ellipse(surf, (104,114,130), (x+16, y+15, 14, 10))
        return surf

    def is_walkable(self, c, r):
        if c < 0 or r < 0 or c >= MAP_COLS or r >= MAP_ROWS: return False
        return self.grid[r][c] in WALKABLE

    def passable_px(self, px, py, radius=14):
        for cx, cy in [(px-radius,py-radius),(px+radius,py-radius),(px-radius,py+radius),(px+radius,py+radius)]:
            if not self.is_walkable(*world_to_tile(cx, cy)): return False
        return True

    def draw(self, surf, cam_x, cam_y):
        surf.blit(self.surface, (-cam_x, -cam_y))

    def neighbors4(self, c, r):
        for dc, dr in ((1,0),(-1,0),(0,1),(0,-1)):
            nc, nr = c+dc, r+dr
            if self.is_walkable(nc, nr): yield nc, nr

    def neighbors8(self, c, r):
        for dc in (-1,0,1):
            for dr in (-1,0,1):
                if dc == dr == 0: continue
                nc, nr = c+dc, r+dr
                if self.is_walkable(nc, nr): yield nc, nr


# ══════════════════════════════════════════════════════════════
#  PATHFINDING
# ══════════════════════════════════════════════════════════════
def bfs_path(game_map, start, goal):
    if start == goal: return []
    q = deque([start]); came = {start: None}
    while q:
        cur = q.popleft()
        if cur == goal:
            path = []
            while cur: path.append(cur); cur = came[cur]
            path.reverse(); return path[1:]
        for nb in game_map.neighbors4(*cur):
            if nb not in came:
                came[nb] = cur; q.append(nb)
    return []

def dfs_path(game_map, start, goal, max_depth=130):
    if start == goal: return []
    stack = [(start,[start])]; visited = {start}
    while stack:
        cur, path = stack.pop()
        if cur == goal: return path[1:]
        if len(path) > max_depth: continue
        nbs = list(game_map.neighbors4(*cur)); random.shuffle(nbs)
        for nb in nbs:
            if nb not in visited:
                visited.add(nb); stack.append((nb, path+[nb]))
    return []

def astar_path(game_map, start, goal):
    if start == goal: return []
    def h(a, b): return abs(a[0]-b[0]) + abs(a[1]-b[1])
    open_set = [(h(start,goal), 0, start)]; came = {start: None}; g = {start: 0}
    while open_set:
        _, cost, cur = heapq.heappop(open_set)
        if cur == goal:
            path = []
            while cur: path.append(cur); cur = came[cur]
            path.reverse(); return path[1:]
        for nb in game_map.neighbors8(*cur):
            step = 1.414 if (nb[0]-cur[0]) != 0 and (nb[1]-cur[1]) != 0 else 1
            ng = cost + step
            if ng < g.get(nb, 1e9):
                g[nb] = ng; came[nb] = cur
                heapq.heappush(open_set, (ng+h(nb,goal), ng, nb))
    return []


# ══════════════════════════════════════════════════════════════
#  PARTICLES
# ══════════════════════════════════════════════════════════════
class Particle:
    __slots__ = ['x','y','vx','vy','life','max_life','color','size','gravity']
    def __init__(self, x, y, color, speed=60, life=0.6, size=4, gravity=0):
        angle = random.uniform(0, math.tau)
        spd   = random.uniform(speed*0.5, speed)
        self.x, self.y = x, y
        self.vx = math.cos(angle)*spd; self.vy = math.sin(angle)*spd
        self.life = self.max_life = life + random.uniform(-0.1, 0.1)
        self.color = color; self.size = size; self.gravity = gravity

    def update(self, dt):
        self.x += self.vx*dt; self.y += self.vy*dt + self.gravity*dt*dt
        self.vx *= 0.88; self.vy = self.vy*0.88 + self.gravity*dt
        self.life -= dt; return self.life > 0

    def draw(self, surf, cx, cy):
        t = self.life/self.max_life
        sz = max(1, int(self.size*t))
        s = pygame.Surface((sz*2, sz*2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color[:3], int(t*220)), (sz,sz), sz)
        surf.blit(s, (self.x-cx-sz, self.y-cy-sz))

class ParticleSystem:
    def __init__(self): self.particles: List[Particle] = []
    def emit(self, x, y, color, count=8, **kw):
        for _ in range(count): self.particles.append(Particle(x,y,color,**kw))
    def update(self, dt): self.particles = [p for p in self.particles if p.update(dt)]
    def draw(self, surf, cx, cy):
        for p in self.particles: p.draw(surf, cx, cy)


# ══════════════════════════════════════════════════════════════
#  PROJECTILES (enemy bullets)
# ══════════════════════════════════════════════════════════════
class EnemyProjectile:
    def __init__(self, x, y, dx, dy, dmg, speed=200, color=C_RED):
        self.x, self.y = float(x), float(y)
        self.dx, self.dy = dx, dy
        self.dmg = dmg; self.speed = speed; self.color = color
        self.alive = True; self.anim_t = 0.0

    def update(self, dt, game_map, player):
        self.anim_t += dt
        self.x += self.dx*self.speed*dt; self.y += self.dy*self.speed*dt
        tc, tr = world_to_tile(self.x, self.y)
        if not game_map.is_walkable(tc, tr): self.alive = False; return
        if not (0 <= self.x <= MAP_PX_W and 0 <= self.y <= MAP_PX_H): self.alive = False; return
        if dist(self.x, self.y, player.x, player.y) < 20:
            player.take_damage(self.dmg); self.alive = False

    def draw(self, surf, cx, cy):
        sx, sy = int(self.x-cx), int(self.y-cy)
        r = 6 + int(2*math.sin(self.anim_t*15))
        glow = pygame.Surface((r*4,r*4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.color,60), (r*2,r*2), r*2)
        surf.blit(glow, (sx-r*2,sy-r*2))
        pygame.draw.circle(surf, self.color, (sx,sy), r)
        pygame.draw.circle(surf, C_WHITE, (sx,sy), r//2)


# ══════════════════════════════════════════════════════════════
#  SKILL EFFECTS
# ══════════════════════════════════════════════════════════════
class FrostNovaEffect:
    def __init__(self, x, y):
        self.x, self.y = x, y; self.radius = 0
        self.max_r = FROST_RADIUS; self.life = self.max_life = 0.6; self.alive = True
    def update(self, dt):
        self.life -= dt; self.radius = self.max_r*(1-self.life/self.max_life); self.alive = self.life > 0
    def draw(self, surf, cx, cy):
        if not self.alive: return
        t = 1-self.life/self.max_life; alpha = int(200*(1-t))
        r = int(self.radius)
        if r < 4: return
        s = pygame.Surface((r*2+4,r*2+4), pygame.SRCALPHA)
        pygame.draw.circle(s, (*C_FROST,alpha//3), (r+2,r+2), r)
        pygame.draw.circle(s, (*C_FROST,alpha), (r+2,r+2), r, 3)
        for i in range(8):
            angle = math.radians(i*45 + t*180)
            ex = r+2+math.cos(angle)*r*0.9; ey = r+2+math.sin(angle)*r*0.9
            pygame.draw.line(s, (*C_FROST,alpha), (r+2,r+2), (int(ex),int(ey)), 1)
        surf.blit(s, (int(self.x-cx)-r-2, int(self.y-cy)-r-2))

class ThunderEffect:
    def __init__(self, x1, y1, x2, y2):
        self.x1,self.y1 = x1,y1; self.x2,self.y2 = x2,y2
        self.life = self.max_life = 0.25; self.alive = True; self._gen()
    def _gen(self):
        pts = [(self.x1,self.y1)]
        for i in range(1, 9):
            t = i/9
            pts.append((self.x1+(self.x2-self.x1)*t+random.uniform(-20,20),
                         self.y1+(self.y2-self.y1)*t+random.uniform(-20,20)))
        pts.append((self.x2,self.y2)); self.bolts = pts
    def update(self, dt):
        self.life -= dt; self.alive = self.life > 0
        if self.alive and random.random() < 0.4: self._gen()
    def draw(self, surf, cx, cy):
        if not self.alive or len(self.bolts) < 2: return
        alpha = int(255*self.life/self.max_life)
        pts = [(int(x-cx),int(y-cy)) for x,y in self.bolts]
        s = pygame.Surface((GAME_W,SCREEN_H), pygame.SRCALPHA)
        pygame.draw.lines(s, (*C_THUNDER,alpha//3), False, pts, 6)
        pygame.draw.lines(s, (*C_THUNDER,alpha), False, pts, 2)
        surf.blit(s, (0,0))

class ArcaneShieldEffect:
    def __init__(self): self.active = False; self.timer = 0; self.absorb = 0; self.anim_t = 0
    def activate(self): self.active = True; self.timer = SHIELD_DURATION; self.absorb = SHIELD_ABSORB
    def update(self, dt):
        if self.active:
            self.timer -= dt; self.anim_t += dt
            if self.timer <= 0 or self.absorb <= 0: self.active = False
    def absorb_damage(self, dmg):
        if not self.active: return dmg
        absorbed = min(dmg, self.absorb); self.absorb -= absorbed; return dmg-absorbed
    def draw(self, surf, px, py, cx, cy):
        if not self.active: return
        sx, sy = int(px-cx), int(py-cy)
        r = 36 + int(4*math.sin(self.anim_t*6))
        alpha = int(180*min(1.0, self.timer/SHIELD_DURATION))
        s = pygame.Surface((r*2+8,r*2+8), pygame.SRCALPHA)
        pygame.draw.circle(s, (*C_SHIELD,alpha//4), (r+4,r+4), r)
        pygame.draw.circle(s, (*C_SHIELD,alpha), (r+4,r+4), r, 2)
        for i in range(6):
            angle = self.anim_t*3 + i*math.pi/3
            dx2 = int(math.cos(angle)*(r-4)); dy2 = int(math.sin(angle)*(r-4))
            pygame.draw.circle(s, (*C_SHIELD,alpha), (r+4+dx2,r+4+dy2), 3)
        surf.blit(s, (sx-r-4,sy-r-4))

class FireRingEffect:
    def __init__(self, x, y):
        self.x, self.y = x, y; self.life = self.max_life = FIRERING_DURATION
        self.alive = True; self.anim_t = 0; self.radius = FIRERING_RADIUS
        self.tick = 0.0; self.dmg_interval = 0.3
    def update(self, dt, enemies, player_dmg, particles, floats, cam_x, cam_y, sound):
        self.life -= dt; self.anim_t += dt; self.alive = self.life > 0
        self.tick -= dt
        if self.tick <= 0:
            self.tick = self.dmg_interval
            for en in enemies:
                if dist(self.x, self.y, en.x, en.y) <= self.radius:
                    dmg = int(player_dmg * 0.8)
                    en.take_damage(dmg)
                    particles.emit(en.x, en.y, C_FIRE, count=6, life=0.4, speed=60)
                    floats.append({"x": en.x-cam_x, "y": en.y-cam_y-20,
                                   "text": f"-{dmg}", "color": C_FIRE, "life": 0.8})
    def draw(self, surf, cx, cy):
        if not self.alive: return
        alpha = int(180 * self.life / self.max_life)
        sx, sy = int(self.x-cx), int(self.y-cy)
        r = int(self.radius)
        # Animated fire ring
        for i in range(18):
            angle = self.anim_t*2 + i*math.tau/18
            pulse = 1 + 0.15*math.sin(self.anim_t*8+i)
            rx = sx + int(math.cos(angle)*r*pulse)
            ry = sy + int(math.sin(angle)*r*pulse)
            fl_r = random.randint(4,9)
            fl_s = pygame.Surface((fl_r*2,fl_r*2), pygame.SRCALPHA)
            col = C_FIRE if random.random() < 0.5 else C_FIRE_L
            pygame.draw.circle(fl_s, (*col,alpha), (fl_r,fl_r), fl_r)
            surf.blit(fl_s, (rx-fl_r, ry-fl_r))

class TeleportEffect:
    def __init__(self, x, y):
        self.x, self.y = x, y; self.life = self.max_life = 0.4; self.alive = True
    def update(self, dt): self.life -= dt; self.alive = self.life > 0
    def draw(self, surf, cx, cy):
        t = self.life/self.max_life; alpha = int(255*t)
        r = int(50*(1-t))
        sx, sy = int(self.x-cx), int(self.y-cy)
        if r < 2: return
        s = pygame.Surface((r*2+4,r*2+4), pygame.SRCALPHA)
        pygame.draw.circle(s, (*C_TELE,alpha//2), (r+2,r+2), r)
        pygame.draw.circle(s, (*C_TELE,alpha), (r+2,r+2), r, 2)
        surf.blit(s, (sx-r-2,sy-r-2))


# ══════════════════════════════════════════════════════════════
#  SPELL (Projectile - player)
# ══════════════════════════════════════════════════════════════
class Spell:
    def __init__(self, x, y, dx, dy, damage, level=0, crit=False):
        self.x, self.y = x, y; self.dx, self.dy = dx, dy
        self.damage = damage; self.level = level; self.crit = crit
        self.alive = True; self.trail = []; self.anim_t = 0.0
        self.pierce = (level >= 4)
        self.hit_count = 0; self.max_hits = 3 if self.pierce else 1

    def update(self, dt, game_map):
        self.anim_t += dt
        self.trail.append((self.x, self.y))
        if len(self.trail) > 12: self.trail.pop(0)
        nx = self.x + self.dx*SPELL_SPEED*dt; ny = self.y + self.dy*SPELL_SPEED*dt
        if game_map.is_walkable(*world_to_tile(nx, ny)):
            self.x, self.y = nx, ny
        else: self.alive = False
        if not (0 <= self.x <= MAP_PX_W and 0 <= self.y <= MAP_PX_H): self.alive = False

    def draw(self, surf, cx, cy):
        for i, (tx, ty) in enumerate(self.trail):
            alpha = int(160*(i/len(self.trail)))
            r = max(2, SPELL_RADIUS-(len(self.trail)-i))
            col = C_CRIT if self.crit else (C_PURPLE_L if self.level >= 3 else C_PURPLE)
            s = pygame.Surface((r*2,r*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*col,alpha), (r,r), r)
            surf.blit(s, (tx-cx-r, ty-cy-r))
        sx, sy = int(self.x-cx), int(self.y-cy)
        pulse = 1.0+0.2*math.sin(self.anim_t*20)
        r = int(SPELL_RADIUS*pulse)
        col = C_CRIT if self.crit else (C_PURPLE_L if self.level >= 3 else C_CYAN)
        glow = pygame.Surface((r*4,r*4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*col,50), (r*2,r*2), r*2)
        surf.blit(glow, (sx-r*2,sy-r*2))
        pygame.draw.circle(surf, col, (sx,sy), r)
        pygame.draw.circle(surf, C_WHITE, (sx,sy), r//2)


# ══════════════════════════════════════════════════════════════
#  PLAYER
# ══════════════════════════════════════════════════════════════
SPELL_BASE_DAMAGE = 25

# XP needed per level
XP_TABLE = [0, 20, 50, 100, 180, 300, 500, 800, 1200, 2000]

class Player:
    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)
        self.max_hp = PLAYER_MAX_HP; self.hp = float(self.max_hp)
        self.spell_cooldown = 0.0; self.invincible = 0.0
        self.facing = (1, 0); self.anim_t = 0.0; self.walk_bob = 0.0
        self.crystals = 0; self.score = 0; self.combo = 0
        self.combo_timer = 0.0; self.kills = 0
        self.spell_upgrade_level = 0; self.hp_upgrade_level = 0
        # Leveling
        self.xp = 0; self.level = 1; self.level_bonus_dmg = 0
        # Skills
        self.frost_cd = 0.0; self.thunder_cd = 0.0; self.shield_cd = 0.0
        self.firering_cd = 0.0; self.teleport_cd = 0.0
        self.shield = ArcaneShieldEffect()
        self.casting_anim = 0.0
        self.crit_chance = CRIT_CHANCE

    @property
    def spell_dmg(self): return SPELL_BASE_DAMAGE + self.spell_upgrade_level*12 + self.level_bonus_dmg

    def gain_xp(self, amount):
        self.xp += amount
        lvl_idx = min(self.level, len(XP_TABLE)-1)
        if self.level < len(XP_TABLE) and self.xp >= XP_TABLE[lvl_idx]:
            self.level += 1; self.level_bonus_dmg += 5
            self.max_hp += 10; self.hp = min(self.hp+10, self.max_hp)
            self.crit_chance = min(0.4, CRIT_CHANCE + (self.level-1)*0.02)
            return True
        return False

    @property
    def xp_next(self):
        lvl_idx = min(self.level, len(XP_TABLE)-1)
        return XP_TABLE[lvl_idx]

    def update(self, dt, keys, game_map):
        self.anim_t += dt; self.invincible = max(0, self.invincible-dt)
        self.spell_cooldown = max(0, self.spell_cooldown-dt)
        self.frost_cd = max(0, self.frost_cd-dt); self.thunder_cd = max(0, self.thunder_cd-dt)
        self.shield_cd = max(0, self.shield_cd-dt); self.firering_cd = max(0, self.firering_cd-dt)
        self.teleport_cd = max(0, self.teleport_cd-dt)
        self.shield.update(dt); self.casting_anim = max(0, self.casting_anim-dt)
        if self.combo_timer > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0: self.combo = 0
        vx, vy = 0.0, 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:  vx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]: vx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:    vy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:  vy += 1
        if vx or vy:
            length = math.hypot(vx,vy); vx /= length; vy /= length
            nx = self.x + vx*PLAYER_SPEED*dt; ny = self.y + vy*PLAYER_SPEED*dt
            if game_map.passable_px(nx, self.y): self.x = nx
            if game_map.passable_px(self.x, ny): self.y = ny
            self.walk_bob += dt*8
        else: self.walk_bob = 0

    def take_damage(self, dmg):
        if self.invincible > 0: return False
        dmg = self.shield.absorb_damage(dmg)
        self.hp -= dmg; self.invincible = 0.4; return True

    def kill_enemy(self, crystals, score_pts, xp=0):
        self.crystals += crystals
        self.combo += 1; self.combo_timer = COMBO_WINDOW
        bonus = min(self.combo, 5)
        self.score += score_pts * bonus; self.kills += 1
        return self.gain_xp(xp or score_pts//5 + 2)

    def try_shoot(self, twx, twy):
        if self.spell_cooldown > 0: return None
        dx = twx-self.x; dy = twy-self.y
        length = math.hypot(dx, dy)
        if length < 1: return None
        dx /= length; dy /= length
        self.spell_cooldown = max(0.22, SPELL_COOLDOWN - self.spell_upgrade_level*0.05)
        self.casting_anim = 0.15
        crit = random.random() < self.crit_chance
        dmg = int(self.spell_dmg * (2.2 if crit else 1))
        return Spell(self.x, self.y, dx, dy, dmg, self.spell_upgrade_level, crit)

    def try_frost(self):
        if self.frost_cd > 0: return False
        self.frost_cd = SKILL_FROST_CD; return True
    def try_thunder(self):
        if self.thunder_cd > 0: return False
        self.thunder_cd = SKILL_THUNDER_CD; return True
    def try_shield(self):
        if self.shield_cd > 0: return False
        self.shield_cd = SKILL_SHIELD_CD; self.shield.activate(); return True
    def try_firering(self):
        if self.firering_cd > 0: return False
        self.firering_cd = SKILL_FIRERING_CD; return True
    def try_teleport(self):
        if self.teleport_cd > 0: return False
        self.teleport_cd = SKILL_TELEPORT_CD; return True

    def draw(self, surf, cx, cy):
        sx, sy = int(self.x-cx), int(self.y-cy)
        bob = int(math.sin(self.walk_bob)*3)
        self.shield.draw(surf, self.x, self.y, cx, cy)
        # Shadow
        shad = pygame.Surface((48,18), pygame.SRCALPHA)
        pygame.draw.ellipse(shad, (0,0,0,100), (0,0,48,18))
        surf.blit(shad, (sx-24,sy+18))
        if self.invincible > 0 and int(self.anim_t*12)%2==0: return
        # Cast glow
        if self.casting_anim > 0:
            gr = 32; alpha = int(180*self.casting_anim/0.15)
            gs = pygame.Surface((gr*2,gr*2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (*C_CYAN,alpha), (gr,gr), gr)
            surf.blit(gs, (sx-gr,sy-gr+bob))
        # Robe
        pygame.draw.ellipse(surf, C_PURPLE_D, (sx-15,sy-2+bob,30,36))
        pygame.draw.ellipse(surf, C_PURPLE,   (sx-12,sy-5+bob,24,32))
        hl = pygame.Surface((8,14),pygame.SRCALPHA)
        pygame.draw.ellipse(hl, (*C_PURPLE_L,80), (0,0,8,14))
        surf.blit(hl, (sx-9,sy-3+bob))
        pygame.draw.line(surf, C_PURPLE_D, (sx,sy-4+bob),(sx,sy+24+bob),1)
        pygame.draw.rect(surf, C_GOLD, (sx-12,sy+6+bob,24,4), border_radius=2)
        # Head
        pygame.draw.circle(surf, (185,155,118),(sx+1,sy-14+bob),13)
        pygame.draw.circle(surf, (220,190,150),(sx,sy-16+bob),13)
        pygame.draw.circle(surf, (235,210,170),(sx-3,sy-19+bob),5)
        # Eyes
        edx = int(self.facing[0]*4); edy = int(self.facing[1]*3)
        for eoff in [-3,3]:
            ep = (sx+edx+eoff, sy-16+bob+edy)
            eg = pygame.Surface((10,10),pygame.SRCALPHA)
            pygame.draw.circle(eg, (*C_CYAN,80),(5,5),5); surf.blit(eg,(ep[0]-5,ep[1]-5))
            pygame.draw.circle(surf, C_CYAN, ep, 3)
            pygame.draw.circle(surf, C_WHITE, (ep[0],ep[1]-1), 1)
        # Hat
        hp2 = [(sx-12,sy-26+bob),(sx+12,sy-26+bob),(sx+4,sy-44+bob),(sx-4,sy-44+bob)]
        pygame.draw.polygon(surf, C_PURPLE_D, hp2)
        pygame.draw.rect(surf, C_PURPLE, (sx-14,sy-29+bob,28,5), border_radius=2)
        pygame.draw.rect(surf, C_GOLD, (sx-12,sy-31+bob,24,2))
        # Animated star
        sp = 1+0.4*math.sin(self.anim_t*5); sr = int(4*sp)
        sglow = pygame.Surface((sr*4,sr*4),pygame.SRCALPHA)
        pygame.draw.circle(sglow, (*C_GOLD,100),(sr*2,sr*2),sr*2)
        surf.blit(sglow,(sx-sr*2,sy-44+bob-sr*2))
        pygame.draw.circle(surf, C_GOLD, (sx,sy-44+bob),sr)
        pygame.draw.circle(surf, C_WHITE, (sx,sy-44+bob),max(1,sr-2))
        # Level badge
        lv_font = get_font(10, bold=True)
        lv_s = lv_font.render(f"Lv{self.level}", True, C_GOLD)
        pygame.draw.rect(surf, (20,20,40), (sx-10,sy-60+bob,20,12), border_radius=3)
        surf.blit(lv_s, (sx-lv_s.get_width()//2, sy-60+bob))
        # Staff
        stx = sx + int(self.facing[0]*22); sty = sy + int(self.facing[1]*14)+bob
        pygame.draw.line(surf,(100,70,30),(sx+int(self.facing[0]*6),sy+bob),(stx,sty),4)
        pygame.draw.line(surf,(160,120,60),(sx+int(self.facing[0]*6)-1,sy+bob),(stx-1,sty),1)
        op = 1+0.35*math.sin(self.anim_t*7); orb_r = int(7*op)
        ocol = C_CRIT if random.random() < 0.01 else (C_PURPLE_L if self.spell_upgrade_level >= 3 else C_CYAN)
        og = pygame.Surface((orb_r*4,orb_r*4),pygame.SRCALPHA)
        pygame.draw.circle(og, (*ocol,90),(orb_r*2,orb_r*2),orb_r*2)
        surf.blit(og,(stx-orb_r*2,sty-orb_r*2))
        pygame.draw.circle(surf, ocol,(stx,sty),orb_r)
        pygame.draw.circle(surf, C_WHITE,(stx-1,sty-1),max(1,orb_r//3))


# ══════════════════════════════════════════════════════════════
#  ENEMY
# ══════════════════════════════════════════════════════════════
class Enemy:
    _id_counter = 0
    def __init__(self, x, y, etype):
        Enemy._id_counter += 1
        self.id = Enemy._id_counter
        self.x, self.y = float(x), float(y)
        d = ENEMY_DEFS[etype]
        self.etype = etype; self.name = d["name"]
        self.max_hp = d["hp"]; self.hp = float(self.max_hp)
        self.speed = d["spd"]; self.dmg = d["dmg"]
        self.crystal = d["crystal"]; self.score = d["score"]
        self.color = d["col"]; self.size = d["sz"]
        self.algo = d["algo"]; self.can_shoot = d["projectile"]
        self.alive = True
        self.path: List = []; self.path_timer = random.uniform(0,0.5)
        self.path_interval = 1.0 if self.algo != "ASTAR" else 0.7
        self.path_idx = 0; self.debug_path: List = []
        self.attack_cd = 0.0; self.attack_rate = 1.2
        self.shoot_cd = 0.0; self.shoot_rate = 2.5
        self.hit_flash = 0.0; self.frozen = 0.0
        self.anim_t = random.uniform(0, math.tau)

    def recalc_path(self, game_map, player_tile):
        my_tile = world_to_tile(self.x, self.y)
        if self.algo == "BFS": self.path = bfs_path(game_map, my_tile, player_tile)
        elif self.algo == "DFS": self.path = dfs_path(game_map, my_tile, player_tile)
        else: self.path = astar_path(game_map, my_tile, player_tile)
        self.debug_path = list(self.path); self.path_idx = 0

    def update(self, dt, game_map, player):
        if not self.alive: return
        self.anim_t += dt; self.hit_flash = max(0, self.hit_flash-dt)
        self.attack_cd = max(0, self.attack_cd-dt); self.shoot_cd = max(0, self.shoot_cd-dt)
        if self.frozen > 0: self.frozen -= dt; return
        self.path_timer -= dt
        if self.path_timer <= 0:
            self.recalc_path(game_map, world_to_tile(player.x, player.y))
            self.path_timer = self.path_interval + random.uniform(-0.1, 0.2)
        if self.path and self.path_idx < len(self.path):
            tc, tr = self.path[self.path_idx]; tx, ty = tile_center(tc, tr)
            ddx = tx-self.x; ddy = ty-self.y; d = math.hypot(ddx,ddy)
            if d < 6: self.path_idx += 1
            else: self.x += (ddx/d)*self.speed*dt; self.y += (ddy/d)*self.speed*dt
        pd = dist(self.x, self.y, player.x, player.y)
        if pd < 36 and self.attack_cd <= 0:
            player.take_damage(self.dmg); self.attack_cd = self.attack_rate

    def try_shoot(self, player):
        if not self.can_shoot or self.shoot_cd > 0: return None
        if dist(self.x, self.y, player.x, player.y) > 350: return None
        self.shoot_cd = self.shoot_rate
        dx = player.x-self.x; dy = player.y-self.y
        length = math.hypot(dx, dy)
        if length < 1: return None
        dx /= length; dy /= length
        col = C_RED if self.etype == "boss" else C_ORANGE
        speed = 180 if self.etype == "boss" else 220
        return EnemyProjectile(self.x, self.y, dx, dy, self.dmg//2, speed, col)

    def take_damage(self, dmg):
        self.hp -= dmg; self.hit_flash = 0.15
        if self.hp <= 0: self.alive = False

    def freeze(self, dur=2.5): self.frozen = max(self.frozen, dur)

    def draw(self, surf, cx, cy):
        sx, sy = int(self.x-cx), int(self.y-cy)
        sz = self.size
        col = C_WHITE if self.hit_flash > 0 else (C_FROST if self.frozen > 0 else self.color)
        shad = pygame.Surface((sz*2,sz//2+4),pygame.SRCALPHA)
        pygame.draw.ellipse(shad,(0,0,0,70),(0,0,sz*2,sz//2+4))
        surf.blit(shad,(sx-sz,sy+sz-4))
        if self.frozen > 0:
            ice = pygame.Surface((sz*2+8,sz*2+8),pygame.SRCALPHA)
            pygame.draw.circle(ice,(*C_FROST,80),(sz+4,sz+4),sz+2)
            surf.blit(ice,(sx-sz-4,sy-sz-4))
        if self.etype == "boss": self._draw_boss(surf,sx,sy,col)
        elif self.etype == "elite": self._draw_elite(surf,sx,sy,col)
        elif self.etype == "golem": self._draw_golem(surf,sx,sy,col,sz)
        elif self.etype == "orc": self._draw_orc(surf,sx,sy,col,sz)
        elif self.etype == "shadow": self._draw_shadow(surf,sx,sy,col,sz)
        elif self.etype == "specter": self._draw_specter(surf,sx,sy,col,sz)
        else: self._draw_goblin(surf,sx,sy,col,sz)
        bw = max(sz*2,44)
        hpcol = C_HP_GREEN if self.hp > self.max_hp*0.5 else (C_ORANGE if self.hp > self.max_hp*0.25 else C_HP_RED)
        draw_bar(surf,sx-bw//2,sy-sz-14,bw,5,self.hp,self.max_hp,hpcol)

    def _draw_goblin(self,surf,sx,sy,col,sz):
        bob = int(math.sin(self.anim_t*8)*2)
        pygame.draw.circle(surf,col,(sx,sy+bob),sz)
        pygame.draw.circle(surf,tuple(min(255,c+40) for c in col),(sx,sy+bob),sz-4)
        pygame.draw.ellipse(surf,col,(sx-sz-5,sy-6+bob,10,14))
        pygame.draw.ellipse(surf,col,(sx+sz-5,sy-6+bob,10,14))
        pygame.draw.circle(surf,(255,80,80),(sx-5,sy-4+bob),4)
        pygame.draw.circle(surf,(255,80,80),(sx+5,sy-4+bob),4)
        pygame.draw.circle(surf,(20,20,20),(sx-5,sy-4+bob),2)
        pygame.draw.circle(surf,(20,20,20),(sx+5,sy-4+bob),2)

    def _draw_orc(self,surf,sx,sy,col,sz):
        bob = int(math.sin(self.anim_t*6)*1)
        pygame.draw.rect(surf,col,(sx-sz+4,sy-sz//2+bob,(sz-4)*2,sz+4),border_radius=6)
        pygame.draw.circle(surf,col,(sx,sy-sz+4+bob),sz-4)
        pygame.draw.circle(surf,tuple(min(255,c+30) for c in col),(sx,sy-sz+2+bob),sz-8)
        pygame.draw.polygon(surf,C_WHITE,[(sx-8,sy-sz+8+bob),(sx-12,sy-sz+16+bob),(sx-4,sy-sz+12+bob)])
        pygame.draw.polygon(surf,C_WHITE,[(sx+8,sy-sz+8+bob),(sx+12,sy-sz+16+bob),(sx+4,sy-sz+12+bob)])
        pygame.draw.circle(surf,(255,60,0),(sx-6,sy-sz+bob),4)
        pygame.draw.circle(surf,(255,60,0),(sx+6,sy-sz+bob),4)

    def _draw_shadow(self,surf,sx,sy,col,sz):
        for i in range(3):
            off = int(math.sin(self.anim_t*4+i*1.2)*3); alpha = 120-i*30
            s = pygame.Surface((sz*2,sz*2),pygame.SRCALPHA)
            pygame.draw.circle(s,(*col,alpha),(sz,sz+off),sz-i*3)
            surf.blit(s,(sx-sz,sy-sz))
        pygame.draw.circle(surf,C_PURPLE_L,(sx-5,sy-4),4)
        pygame.draw.circle(surf,C_PURPLE_L,(sx+5,sy-4),4)

    def _draw_elite(self,surf,sx,sy,col):
        sz = self.size; bob = int(math.sin(self.anim_t*5)*2)
        pts = [(sx+math.cos(math.radians(i*60-30))*sz,sy+math.sin(math.radians(i*60-30))*sz+bob) for i in range(6)]
        pygame.draw.polygon(surf,col,pts)
        inner = [(sx+math.cos(math.radians(i*60-30))*(sz-7),sy+math.sin(math.radians(i*60-30))*(sz-7)+bob) for i in range(6)]
        pygame.draw.polygon(surf,tuple(min(255,c+50) for c in col),inner)
        pygame.draw.circle(surf,C_GOLD,(sx,sy+bob),9)
        for i in range(3):
            angle = math.radians(i*120-90)
            ex = sx+math.cos(angle)*(sz+10); ey = sy+math.sin(angle)*(sz+10)+bob
            pygame.draw.line(surf,C_GOLD,(sx,sy+bob),(int(ex),int(ey)),2)
            pygame.draw.circle(surf,C_GOLD,(int(ex),int(ey)),4)
        aura = pygame.Surface((sz*4,sz*4),pygame.SRCALPHA)
        aura_a = int(40+20*math.sin(self.anim_t*3))
        pygame.draw.circle(aura,(*col,aura_a),(sz*2,sz*2),sz*2)
        surf.blit(aura,(sx-sz*2,sy-sz*2+bob))

    def _draw_boss(self,surf,sx,sy,col):
        sz = self.size; bob = int(math.sin(self.anim_t*3)*3)
        for r_off,alpha in [(sz*2,30),(sz+8,50)]:
            aura = pygame.Surface((r_off*2,r_off*2),pygame.SRCALPHA)
            pygame.draw.circle(aura,(*col,alpha),(r_off,r_off),r_off)
            surf.blit(aura,(sx-r_off,sy-r_off+bob))
        pygame.draw.circle(surf,col,(sx,sy+bob),sz)
        pygame.draw.circle(surf,tuple(min(255,c+30) for c in col),(sx,sy+bob),sz-8)
        pygame.draw.polygon(surf,C_GOLD,[(sx-12,sy-sz+bob),(sx-22,sy-sz-22+bob),(sx-3,sy-sz-4+bob)])
        pygame.draw.polygon(surf,C_GOLD,[(sx+12,sy-sz+bob),(sx+22,sy-sz-22+bob),(sx+3,sy-sz-4+bob)])
        ep = 1+0.3*math.sin(self.anim_t*5)
        for eo in [-11,11]:
            epos = (sx+eo,sy-7+bob); er = int(7*ep)
            glow = pygame.Surface((er*4,er*4),pygame.SRCALPHA)
            pygame.draw.circle(glow,(*C_GOLD,80),(er*2,er*2),er*2)
            surf.blit(glow,(epos[0]-er*2,epos[1]-er*2))
            pygame.draw.circle(surf,C_GOLD,epos,er)
            pygame.draw.circle(surf,C_WHITE,epos,3)
        font_sm = get_font(11,bold=True,mono=True)
        lbl = font_sm.render("BOSS",True,C_GOLD)
        surf.blit(lbl,(sx-lbl.get_width()//2,sy-sz-26+bob))

    def _draw_golem(self,surf,sx,sy,col,sz):
        bob = int(math.sin(self.anim_t*4)*1)
        pygame.draw.rect(surf,col,(sx-sz+4,sy-sz+bob,(sz-4)*2,sz*2-8),border_radius=4)
        pygame.draw.circle(surf,tuple(min(255,c+20) for c in col),(sx,sy-sz//2+bob),sz-4)
        for i in range(2):
            rx = sx-sz+2+i*(sz*2-6); ry = sy+bob
            pygame.draw.rect(surf,tuple(min(255,c+10) for c in col),(rx,ry,6,sz-4),border_radius=2)
        pygame.draw.circle(surf,(220,50,50),(sx-8,sy-sz//2+bob),6)
        pygame.draw.circle(surf,(220,50,50),(sx+8,sy-sz//2+bob),6)
        pygame.draw.circle(surf,(255,100,100),(sx-8,sy-sz//2+bob),3)
        pygame.draw.circle(surf,(255,100,100),(sx+8,sy-sz//2+bob),3)
        font_g = get_font(10,bold=True)
        lbl = font_g.render("GOLEM",True,C_WHITE)
        surf.blit(lbl,(sx-lbl.get_width()//2,sy-sz-20+bob))

    def _draw_specter(self,surf,sx,sy,col,sz):
        bob = int(math.sin(self.anim_t*6)*4)
        for i in range(4):
            off = int(math.sin(self.anim_t*5+i*0.8)*4); a = 160-i*35
            s = pygame.Surface((sz*2,sz*2),pygame.SRCALPHA)
            pygame.draw.ellipse(s,(*col,a),(0,off,sz*2,sz*2-abs(off))); surf.blit(s,(sx-sz,sy-sz+bob))
        pygame.draw.circle(surf,C_WHITE,(sx-5,sy-6+bob),3)
        pygame.draw.circle(surf,C_WHITE,(sx+5,sy-6+bob),3)


# ══════════════════════════════════════════════════════════════
#  WAVE MANAGER
# ══════════════════════════════════════════════════════════════
class WaveManager:
    BETWEEN_DELAY = 4.5

    def __init__(self, game_map):
        self.game_map = game_map; self.wave_num = 0
        self.enemies: List[Enemy] = []; self.spawn_queue: List[str] = []
        self.spawn_timer = 0.0; self.spawn_interval = 2.0
        self.wave_active = False; self.between_waves = True; self.wave_end_timer = 0.0
        self.projectiles: List[EnemyProjectile] = []

    def start_wave(self):
        self.wave_num += 1; idx = min(self.wave_num-1, len(WAVE_DATA)-1)
        cfg = WAVE_DATA[idx]
        self.spawn_queue = []
        for etype, count in cfg["enemies"]:
            self.spawn_queue.extend([etype]*count)
        random.shuffle(self.spawn_queue)
        self.spawn_interval = cfg["interval"]/1000.0
        self.spawn_timer = 0.0; self.wave_active = True; self.between_waves = False

    def _spawn_pos(self, px, py):
        for _ in range(50):
            edge = random.randint(0,3)
            if edge==0: c,r = random.randint(1,MAP_COLS-2), 1
            elif edge==1: c,r = random.randint(1,MAP_COLS-2), MAP_ROWS-2
            elif edge==2: c,r = 1, random.randint(1,MAP_ROWS-2)
            else: c,r = MAP_COLS-2, random.randint(1,MAP_ROWS-2)
            if not self.game_map.is_walkable(c,r): continue
            ex, ey = tile_center(c,r)
            if dist(ex,ey,px,py) > 320: return ex, ey
        return tile_center(2,2)

    def update(self, dt, player):
        self.enemies = [e for e in self.enemies if e.alive]
        self.projectiles = [p for p in self.projectiles if p.alive]
        if self.between_waves: return
        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                etype = self.spawn_queue.pop(0)
                ex, ey = self._spawn_pos(player.x, player.y)
                self.enemies.append(Enemy(ex, ey, etype))
                self.spawn_timer = self.spawn_interval
        if not self.spawn_queue and not self.enemies:
            self.wave_active = False; self.between_waves = True
            self.wave_end_timer = self.BETWEEN_DELAY
        for e in self.enemies:
            e.update(dt, self.game_map, player)
            proj = e.try_shoot(player)
            if proj: self.projectiles.append(proj)
        for p in self.projectiles:
            p.update(dt, self.game_map, player)

    def tick_between(self, dt):
        if self.between_waves: self.wave_end_timer -= dt

    @property
    def ready_for_next(self): return self.between_waves and self.wave_end_timer <= 0

    def draw_debug(self, surf, cx, cy):
        for e in self.enemies:
            if not e.debug_path: continue
            col = C_BFS if e.algo=="BFS" else (C_DFS if e.algo=="DFS" else C_ASTAR)
            pts = [(tile_center(tc,tr)[0]-cx, tile_center(tc,tr)[1]-cy) for tc,tr in e.debug_path]
            if len(pts) >= 2:
                s = pygame.Surface((GAME_W,SCREEN_H),pygame.SRCALPHA)
                pygame.draw.lines(s,(*col,150),False,pts,2)
                surf.blit(s,(0,0))


# ══════════════════════════════════════════════════════════════
#  FOG OF WAR
# ══════════════════════════════════════════════════════════════
class FogOfWar:
    def __init__(self): self._fog = pygame.Surface((MAP_PX_W,MAP_PX_H),pygame.SRCALPHA)
    def draw(self, surf, cx, cy, px, py):
        self._fog.fill((0,0,15,210))
        for r in range(FOG_RADIUS, 0, -6):
            alpha = int(210*(r/FOG_RADIUS)**1.4)
            pygame.draw.circle(self._fog,(0,0,15,alpha),(int(px),int(py)),r)
        surf.blit(self._fog,(-cx,-cy))


# ══════════════════════════════════════════════════════════════
#  MINI-MAP
# ══════════════════════════════════════════════════════════════
class MiniMap:
    MM_W, MM_H = 280, 80

    def draw(self, surf, player, wave_mgr, cam_x, cam_y, x0, y0):
        bg = pygame.Surface((self.MM_W, self.MM_H), pygame.SRCALPHA)
        bg.fill((8,10,22,200)); surf.blit(bg, (x0, y0))
        pygame.draw.rect(surf, C_BORDER, (x0,y0,self.MM_W,self.MM_H), 1, border_radius=4)
        sx = self.MM_W / MAP_PX_W; sy = self.MM_H / MAP_PX_H
        # Enemies
        for en in wave_mgr.enemies:
            ex = int(en.x*sx); ey = int(en.y*sy)
            col = C_RED if en.etype == "boss" else (C_ORANGE if en.etype == "elite" else C_GREEN)
            pygame.draw.rect(surf, col, (x0+ex-1,y0+ey-1,3,3))
        # Player
        px = int(player.x*sx); py = int(player.y*sy)
        pygame.draw.circle(surf, C_CYAN, (x0+px, y0+py), 3)
        # Viewport rect
        vx = int(cam_x*sx); vy = int(cam_y*sy)
        vw = int(GAME_W*sx); vh = int(SCREEN_H*sy)
        pygame.draw.rect(surf, C_WHITE, (x0+vx,y0+vy,vw,vh), 1)
        font = get_font(9, mono=True)
        lbl = font.render("MINI-MAP", True, C_GRAY)
        surf.blit(lbl, (x0+2, y0+2))


# ══════════════════════════════════════════════════════════════
#  HUD
# ══════════════════════════════════════════════════════════════
class HUD:
    def __init__(self):
        self.font_title = get_font(18, bold=True, mono=True)
        self.font_sub   = get_font(13, bold=True, mono=True)
        self.font_val   = get_font(22, bold=True, mono=True)
        self.font_small = get_font(11)
        self.font_label = get_font(11, mono=True)
        self.font_combo = get_font(34, bold=True, mono=True)
        self.font_skill = get_font(12, bold=True, mono=True)
        self.minimap    = MiniMap()

    def draw(self, surf, player, wave_mgr, debug_mode, cam_x, cam_y):
        x0 = GAME_W
        pygame.draw.rect(surf, C_PANEL, (x0,0,HUD_W,SCREEN_H))
        hd = pygame.Surface((HUD_W,SCREEN_H),pygame.SRCALPHA)
        for i in range(HUD_W):
            pygame.draw.line(hd,(255,255,255,int(8*(1-i/HUD_W))),(i,0),(i,SCREEN_H))
        surf.blit(hd,(x0,0))
        pygame.draw.line(surf,C_PURPLE,(x0,0),(x0,SCREEN_H),2)
        # Header
        pygame.draw.rect(surf,C_CARD,(x0,0,HUD_W,52))
        pygame.draw.line(surf,C_BORDER,(x0,52),(x0+HUD_W,52),1)
        y = 6
        for txt, col in [("MYSTIC REALM",C_PURPLE),("DEFENDER  v3.0",C_PURPLE_L)]:
            t = self.font_title.render(txt, True, col)
            surf.blit(t,(x0+HUD_W//2-t.get_width()//2,y)); y+=20
        t = self.font_label.render("BFS | DFS | A*  Arcane Defense",True,C_GRAY)
        surf.blit(t,(x0+HUD_W//2-t.get_width()//2,y)); y+=14
        pygame.draw.line(surf,C_BORDER,(x0+8,y),(x0+HUD_W-8,y)); y+=6
        y = self._card(surf,x0,y,"SCORE",f"{player.score:,}",C_GOLD)
        y = self._two_row(surf,x0,y,"WAVE",str(wave_mgr.wave_num),C_WAVE_BLUE,"KILLS",str(player.kills),C_GREEN)
        y = self._hp_card(surf,x0,y,player)
        y = self._xp_card(surf,x0,y,player)
        y = self._inv_card(surf,x0,y,player)
        y = self._skills_card(surf,x0,y,player)
        # Status
        y += 3
        if wave_mgr.between_waves:
            status = "READY" if wave_mgr.wave_num==0 else f"REST ({max(0,wave_mgr.wave_end_timer):.1f}s)"
            sc = C_GREEN if wave_mgr.wave_num==0 else C_CYAN
        else:
            status = "DEFENDING"; sc = C_ORANGE
        draw_rounded_rect(surf,C_CARD,(x0+8,y,HUD_W-16,26),6,1,C_BORDER)
        sl = self.font_label.render("STATUS",True,C_GRAY); surf.blit(sl,(x0+14,y+4))
        sv = self.font_sub.render(status,True,sc); surf.blit(sv,(x0+HUD_W-sv.get_width()-14,y+6))
        y += 32
        el = self.font_label.render(f"Enemies: {len(wave_mgr.enemies)}",True,C_GRAY_L)
        surf.blit(el,(x0+12,y)); y += 16
        # MiniMap
        y += 2
        self.minimap.draw(surf,player,wave_mgr,cam_x,cam_y,x0+8,y); y += 86
        # Debug info
        if debug_mode:
            y += 2
            draw_rounded_rect(surf,(30,18,18),(x0+8,y,HUD_W-16,54),6,1,C_RED)
            surf.blit(self.font_label.render("DEBUG  [F1]",True,C_RED),(x0+12,y+4)); y+=16
            for algo,lbl,c in [("BFS","Surrounding",C_BFS),("DFS","Patrol",C_DFS),("A*","Elite/Boss",C_ASTAR)]:
                surf.blit(self.font_label.render(f"  {algo}: {lbl}",True,c),(x0+12,y)); y+=12
        # Controls
        y = SCREEN_H - 118
        pygame.draw.line(surf,C_BORDER,(x0+8,y),(x0+HUD_W-8,y)); y+=5
        for line in ["WASD - Move","Click/SPACE - Fire spell","Q - Frost Nova  E - Thunder",
                     "R - Shield     F - Fire Ring","T - Teleport   P - Pause","F1 - Debug  M - Music"]:
            cl = self.font_label.render(line,True,C_GRAY)
            surf.blit(cl,(x0+10,y)); y+=13

    def _card(self,surf,x0,y,label,value,col):
        draw_rounded_rect(surf,C_CARD,(x0+6,y,HUD_W-12,44),8,1,C_BORDER)
        surf.blit(self.font_label.render(label,True,C_GRAY),(x0+14,y+4))
        vl = self.font_val.render(value,True,col)
        surf.blit(vl,(x0+HUD_W-vl.get_width()-14,y+10)); return y+50

    def _two_row(self,surf,x0,y,l1,v1,c1,l2,v2,c2):
        w2 = (HUD_W-20)//2
        for i,(l,v,c) in enumerate([(l1,v1,c1),(l2,v2,c2)]):
            bx = x0+6 + i*(w2+8)
            draw_rounded_rect(surf,C_CARD,(bx,y,w2,42),8,1,C_BORDER)
            surf.blit(self.font_label.render(l,True,C_GRAY),(bx+8,y+4))
            vl = self.font_sub.render(v,True,c)
            surf.blit(vl,(bx+8,y+18))
        return y+48

    def _hp_card(self,surf,x0,y,player):
        draw_rounded_rect(surf,C_CARD,(x0+6,y,HUD_W-12,54),8,1,C_BORDER)
        hpcol = C_HP_GREEN if player.hp>player.max_hp*0.5 else (C_ORANGE if player.hp>player.max_hp*0.25 else C_HP_RED)
        surf.blit(self.font_label.render("HEALTH",True,C_GRAY),(x0+14,y+4))
        hv = self.font_sub.render(f"{max(0,int(player.hp))}/{player.max_hp}",True,hpcol)
        surf.blit(hv,(x0+HUD_W-hv.get_width()-14,y+4))
        draw_bar(surf,x0+12,y+24,HUD_W-32,10,max(0,player.hp),player.max_hp,hpcol)
        if player.shield.active:
            draw_bar(surf,x0+12,y+38,HUD_W-32,5,player.shield.absorb,SHIELD_ABSORB,C_SHIELD)
            surf.blit(self.font_small.render("SHIELD",True,C_SHIELD),(x0+14,y+39))
        return y+60

    def _xp_card(self,surf,x0,y,player):
        draw_rounded_rect(surf,C_CARD,(x0+6,y,HUD_W-12,34),8,1,C_BORDER)
        surf.blit(self.font_label.render(f"Lv {player.level}  XP: {player.xp}/{player.xp_next}",True,C_GRAY),(x0+14,y+4))
        draw_bar(surf,x0+12,y+18,HUD_W-32,8,player.xp,player.xp_next,C_EXP)
        return y+40

    def _inv_card(self,surf,x0,y,player):
        w2 = (HUD_W-20)//2
        draw_rounded_rect(surf,C_CARD,(x0+6,y,w2,44),8,1,C_BORDER)
        surf.blit(self.font_label.render("CRYSTALS",True,C_GRAY),(x0+12,y+4))
        surf.blit(self.font_val.render(str(player.crystals),True,C_GOLD),(x0+12,y+18))
        draw_rounded_rect(surf,C_CARD,(x0+10+w2,y,w2,44),8,1,C_BORDER)
        surf.blit(self.font_label.render("SPELL LV",True,C_GRAY),(x0+14+w2,y+4))
        surf.blit(self.font_sub.render(f"Lv {player.spell_upgrade_level}",True,C_PURPLE),(x0+14+w2,y+18))
        surf.blit(self.font_small.render(f"Dmg:{player.spell_dmg} Crit:{int(player.crit_chance*100)}%",True,C_GRAY_L),(x0+14+w2,y+32))
        return y+50

    def _skills_card(self,surf,x0,y,player):
        h = 96; draw_rounded_rect(surf,C_CARD,(x0+6,y,HUD_W-12,h),8,1,C_BORDER)
        surf.blit(self.font_label.render("SKILLS",True,C_CYAN),(x0+14,y+4))
        skills = [
            ("Q","Frost",player.frost_cd,SKILL_FROST_CD,C_FROST),
            ("E","Thunder",player.thunder_cd,SKILL_THUNDER_CD,C_THUNDER),
            ("R","Shield",player.shield_cd,SKILL_SHIELD_CD,C_SHIELD),
            ("F","FireRing",player.firering_cd,SKILL_FIRERING_CD,C_FIRE),
            ("T","Teleport",player.teleport_cd,SKILL_TELEPORT_CD,C_TELE),
        ]
        sw = (HUD_W-20)//5
        for i,(key,name,cd,max_cd,col) in enumerate(skills):
            sx2 = x0+8+i*(sw+1); sy2 = y+18; skw = sw-1
            ready = cd <= 0
            draw_rounded_rect(surf,(20,40,30) if ready else (40,20,20),(sx2,sy2,skw,72),5,1,col if ready else C_GRAY)
            kl = self.font_skill.render(key,True,col if ready else C_GRAY)
            surf.blit(kl,(sx2+skw//2-kl.get_width()//2,sy2+3))
            nl = self.font_small.render(name,True,col if ready else C_GRAY)
            surf.blit(nl,(sx2+skw//2-nl.get_width()//2,sy2+18))
            frac = 1.0 if ready else 1.0-cd/max_cd
            draw_bar(surf,sx2+2,sy2+32,skw-4,4,frac,1.0,col if ready else C_GRAY)
            if not ready:
                cdl = self.font_small.render(f"{cd:.0f}s",True,C_GRAY)
                surf.blit(cdl,(sx2+skw//2-cdl.get_width()//2,sy2+38))
        return y+h+4

    def draw_combo_popup(self,surf,player):
        if player.combo < 3: return
        t = player.combo_timer/COMBO_WINDOW
        alpha = int(min(1.0,t*3)*200); scale = 1+(1-t)*0.3
        txt = self.font_combo.render(f"{player.combo}x COMBO!",True,C_GOLD)
        s2 = pygame.transform.scale(txt,(int(txt.get_width()*scale),int(txt.get_height()*scale)))
        s2.set_alpha(alpha)
        surf.blit(s2,(GAME_W//2-s2.get_width()//2,SCREEN_H//2-130))


# ══════════════════════════════════════════════════════════════
#  SHOP
# ══════════════════════════════════════════════════════════════
class ShopScreen:
    def __init__(self):
        self.font_title = get_font(22,bold=True,mono=True)
        self.font_sub   = get_font(14,bold=True,mono=True)
        self.font_body  = get_font(13)
        self.font_btn   = get_font(14,bold=True,mono=True)

    def spell_cost(self,lv): return SHOP_BASE_SPELL+lv*SHOP_SPELL_INC
    def hp_cost(self,lv):    return SHOP_BASE_HP+lv*SHOP_HP_INC
    def crit_cost(self,player): return 12 + player.level*2

    def draw(self,surf,player):
        overlay = pygame.Surface((SCREEN_W,SCREEN_H),pygame.SRCALPHA)
        overlay.fill((0,0,20,180)); surf.blit(overlay,(0,0))
        pw,ph = 520,590; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        draw_rounded_rect(surf,C_PANEL,(px,py,pw,ph),14,2,C_PURPLE)
        t = self.font_title.render("*** ARCANE SHOP ***",True,C_PURPLE_L)
        surf.blit(t,(px+pw//2-t.get_width()//2,py+14))
        cs = self.font_sub.render(f"Crystals: {player.crystals}",True,C_GOLD)
        surf.blit(cs,(px+pw//2-cs.get_width()//2,py+44))
        y = py+72
        sl = player.spell_upgrade_level; sc = self.spell_cost(sl); can_s = player.crystals>=sc and sl<5
        self._draw_card(surf,px+14,y,pw-28,130,C_PURPLE,"Upgrade Spell",
            [f"Damage: {player.spell_dmg}  Level: {sl}/5","+12 dmg, faster cooldown","Lv4: Pierce  Lv5: Max Power"],
            "UPGRADE",C_PURPLE,sc,can_s); y+=138
        hl = player.hp_upgrade_level; hc = self.hp_cost(hl); can_h = player.crystals>=hc and hl<5
        self._draw_card(surf,px+14,y,pw-28,110,C_HP_RED,"Upgrade Health",
            [f"Max HP: {player.max_hp}  Level: {hl}/5","+20 HP, heal 20"],
            "UPGRADE",C_HP_RED,hc,can_h); y+=118
        cc = self.crit_cost(player); can_c = player.crystals>=cc and player.crit_chance<0.4
        self._draw_card(surf,px+14,y,pw-28,110,C_CRIT,"Boost Crit Chance",
            [f"Current: {int(player.crit_chance*100)}%  (max 40%)","+5% crit chance, +10% crit multiplier"],
            "UPGRADE",C_CRIT,cc,can_c); y+=118
        cont_r = pygame.Rect(px+14,y,pw-28,44)
        pygame.draw.rect(surf,C_PURPLE,cont_r,border_radius=8)
        pygame.draw.rect(surf,C_PURPLE_L,cont_r,2,border_radius=8)
        ct = self.font_btn.render("Continue to next wave",True,C_WHITE)
        surf.blit(ct,(cont_r.centerx-ct.get_width()//2,cont_r.centery-ct.get_height()//2))
        return cont_r

    def _draw_card(self,surf,x,y,w,h,ic,title,lines,btn_lbl,btn_col,cost,can):
        draw_rounded_rect(surf,C_CARD,(x,y,w,h),10,1,C_BORDER)
        pygame.draw.rect(surf,ic,(x+10,y+10,14,14),border_radius=3)
        surf.blit(self.font_sub.render(title,True,ic),(x+30,y+10))
        cost_s = self.font_sub.render(f"Cost: {cost} crystals",True,C_GOLD)
        surf.blit(cost_s,(x+w-cost_s.get_width()-12,y+8))
        ly = y+32
        for ln in lines:
            surf.blit(self.font_body.render(ln,True,C_GRAY_L),(x+12,ly)); ly+=17
        bh=28; bx=x+12; by=y+h-bh-8; bc=btn_col if can else C_GRAY
        pygame.draw.rect(surf,bc,(bx,by,w-24,bh),border_radius=6)
        lbl = btn_lbl if can else "Not enough crystals"
        bl = self.font_btn.render(lbl,True,C_WHITE)
        surf.blit(bl,(bx+(w-24)//2-bl.get_width()//2,by+bh//2-bl.get_height()//2))

    def get_btn_rects(self,player):
        pw,ph=520,590; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        y = py+72
        sl=player.spell_upgrade_level; sc=self.spell_cost(sl); can_s=player.crystals>=sc and sl<5
        spell_btn = pygame.Rect(px+26,y+130-36,pw-52,28); y+=138
        hl=player.hp_upgrade_level; hc=self.hp_cost(hl); can_h=player.crystals>=hc and hl<5
        hp_btn = pygame.Rect(px+26,y+110-36,pw-52,28); y+=118
        cc=self.crit_cost(player); can_c=player.crystals>=cc and player.crit_chance<0.4
        crit_btn = pygame.Rect(px+26,y+110-36,pw-52,28); y+=118
        cont_btn = pygame.Rect(px+14,y,pw-28,44)
        return spell_btn,can_s,hp_btn,can_h,crit_btn,can_c,cont_btn,sc,hc,cc


# ══════════════════════════════════════════════════════════════
#  PAUSE / GAME OVER / MAIN MENU / SETTINGS / NAME INPUT
# ══════════════════════════════════════════════════════════════
class PauseScreen:
    def __init__(self):
        self.font_big = get_font(40,bold=True,mono=True)
        self.font_med = get_font(18,bold=True,mono=True)
        self.font_body= get_font(13)
    def draw(self,surf):
        overlay=pygame.Surface((SCREEN_W,SCREEN_H),pygame.SRCALPHA)
        overlay.fill((0,0,20,160)); surf.blit(overlay,(0,0))
        pw,ph=440,310; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        draw_rounded_rect(surf,C_PANEL,(px,py,pw,ph),14,2,C_PURPLE)
        t=self.font_big.render("PAUSED",True,C_PURPLE_L)
        surf.blit(t,(px+pw//2-t.get_width()//2,py+20))
        y=py+90
        for ln in ["WASD / Arrows : Move","Click / SPACE : Fire spell","Q / E / R / F / T : Skills","P / ESC : Toggle pause","F1 : Debug paths  M : Music"]:
            lt=self.font_body.render(ln,True,C_GRAY_L)
            surf.blit(lt,(px+pw//2-lt.get_width()//2,y)); y+=22
        btn=pygame.Rect(px+80,py+ph-55,pw-160,40)
        pygame.draw.rect(surf,C_PURPLE,btn,border_radius=8)
        rt=self.font_med.render("RESUME",True,C_WHITE)
        surf.blit(rt,(btn.centerx-rt.get_width()//2,btn.centery-rt.get_height()//2))
        return btn

class GameOverScreen:
    def __init__(self):
        self.font_big=get_font(52,bold=True,mono=True)
        self.font_med=get_font(22,bold=True,mono=True)
        self.font_body=get_font(15)
        self.font_btn=get_font(16,bold=True,mono=True)
        self.anim_t=0.0
    def draw(self,surf,player,wave_num,dt):
        self.anim_t+=dt
        overlay=pygame.Surface((SCREEN_W,SCREEN_H),pygame.SRCALPHA)
        overlay.fill((0,0,10,200)); surf.blit(overlay,(0,0))
        pw,ph=560,480; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        draw_rounded_rect(surf,C_PANEL,(px,py,pw,ph),16,2,C_RED)
        t=self.font_big.render("GAME OVER",True,C_RED)
        surf.blit(t,(px+pw//2-t.get_width()//2,py+18))
        y=py+90
        for label,val,col in [("Score",f"{player.score:,}",C_GOLD),("Wave",str(wave_num),C_WAVE_BLUE),
                                ("Level",str(player.level),C_EXP),("Kills",str(player.kills),C_GREEN),
                                ("Top Combo",str(player.combo),C_PURPLE)]:
            draw_rounded_rect(surf,C_CARD,(px+20,y,pw-40,42),8,1,C_BORDER)
            surf.blit(self.font_body.render(label,True,C_GRAY_L),(px+34,y+12))
            vl=self.font_med.render(val,True,col)
            surf.blit(vl,(px+pw-vl.get_width()-34,y+8)); y+=50
        y+=8
        btns_cfg=[("RETRY",C_PURPLE,"retry"),("SAVE",C_GREEN,"save"),("MENU",C_CARD,"menu")]
        bw=(pw-60)//3; bx=px+20; rects={}
        for label,col,key in btns_cfg:
            r=pygame.Rect(bx,y,bw,44)
            pygame.draw.rect(surf,col,r,border_radius=8)
            pygame.draw.rect(surf,C_BORDER,r,1,border_radius=8)
            bl=self.font_btn.render(label,True,C_WHITE)
            surf.blit(bl,(r.centerx-bl.get_width()//2,r.centery-bl.get_height()//2))
            rects[key]=r; bx+=bw+10
        return rects

class MainMenu:
    def __init__(self):
        self.font_big  = get_font(50,bold=True,mono=True)
        self.font_sub  = get_font(18,bold=True,mono=True)
        self.font_body = get_font(13)
        self.font_btn  = get_font(18,bold=True,mono=True)
        self.font_small= get_font(11)
        self.anim_t    = 0.0
        self.scores    = self._load()

    def _load(self):
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE) as f: return json.load(f).get("scores",[])
            except: pass
        return []

    def save_score(self,name,score,wave,level):
        data = {}
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE) as f: data=json.load(f)
            except: pass
        data.setdefault("scores",[]).append({"name":name,"score":score,"wave":wave,"level":level})
        data["scores"].sort(key=lambda x:x["score"],reverse=True)
        data["scores"]=data["scores"][:10]; self.scores=data["scores"]
        with open(SAVE_FILE,"w") as f: json.dump(data,f)

    def draw(self,surf,dt):
        self.anim_t+=dt; surf.fill(C_BG)
        for i in range(0,SCREEN_W,60):
            a=16+int(8*math.sin(self.anim_t+i*0.05))
            s=pygame.Surface((1,SCREEN_H),pygame.SRCALPHA)
            s.fill((*C_BORDER,a)); surf.blit(s,(i,0))
        for j in range(0,SCREEN_H,60):
            a=16+int(8*math.sin(self.anim_t*0.7+j*0.05))
            s=pygame.Surface((SCREEN_W,1),pygame.SRCALPHA)
            s.fill((*C_BORDER,a)); surf.blit(s,(0,j))
        for i in range(5):
            ox=200+int(math.cos(self.anim_t*0.4+i*1.3)*80)
            oy=200+int(math.sin(self.anim_t*0.3+i*0.8)*60)
            orb=pygame.Surface((80,80),pygame.SRCALPHA)
            pygame.draw.circle(orb,(*C_PURPLE,25),(40,40),40)
            surf.blit(orb,(ox-40+i*180,oy-40+i*30))
        lx,ly=80,100
        surf.blit(self.font_big.render("MYSTIC",True,C_WHITE),(lx,ly)); ly+=56
        surf.blit(self.font_big.render("REALM DEFENDER",True,C_PURPLE),(lx,ly)); ly+=56
        surf.blit(self.font_body.render("v3.0  |  BFS * DFS * A*  |  5 Skills  |  Level System",True,C_GRAY_L),(lx,ly)); ly+=40
        rects={}
        for label,key,c in [("START GAME","start",C_PURPLE),("SETTINGS","settings",C_CARD)]:
            r=pygame.Rect(lx,ly,320,52)
            pygame.draw.rect(surf,c,r,border_radius=10)
            if key=="start": pygame.draw.rect(surf,C_PURPLE_L,r,2,border_radius=10)
            bt=self.font_btn.render(label,True,C_WHITE)
            surf.blit(bt,(r.x+18,r.centery-bt.get_height()//2))
            rects[key]=r; ly+=62
        ly+=8
        htplay=pygame.Rect(lx,ly,320,95); draw_rounded_rect(surf,C_CARD,htplay,8,1,C_BORDER)
        surf.blit(self.font_small.render("CONTROLS",True,C_PURPLE_L),(lx+12,ly+7))
        for i,ln in enumerate(["WASD - Move      Click - Fire spell","Q/E/R/F/T - Skills   P - Pause","F1 - Debug AI paths   M - Music"]):
            surf.blit(self.font_small.render(ln,True,C_GRAY),(lx+12,ly+24+i*20))
        rx,ry=820,100; lbw,lbh=360,440
        draw_rounded_rect(surf,C_CARD,(rx,ry,lbw,lbh),12,1,C_BORDER)
        lb_title=self.font_sub.render("LEADERBOARD",True,C_GOLD)
        surf.blit(lb_title,(rx+lbw//2-lb_title.get_width()//2,ry+14))
        pygame.draw.line(surf,C_BORDER,(rx+16,ry+44),(rx+lbw-16,ry+44))
        if not self.scores:
            ns=self.font_body.render("No scores yet!",True,C_GRAY)
            surf.blit(ns,(rx+lbw//2-ns.get_width()//2,ry+200))
        else:
            for i,entry in enumerate(self.scores[:9]):
                ey=ry+60+i*40
                row_col=C_CARD if i%2==0 else (26,34,62)
                pygame.draw.rect(surf,row_col,(rx+10,ey-4,lbw-20,34),border_radius=4)
                medals=["1st","2nd","3rd"]
                ml=self.font_body.render(medals[i] if i<3 else f"{i+1}.",True,C_GOLD)
                surf.blit(ml,(rx+16,ey+6))
                nl=self.font_body.render(entry.get("name","???")[:12],True,C_WHITE)
                surf.blit(nl,(rx+56,ey+6))
                sl_=self.font_body.render(f"{entry['score']:,}",True,C_GOLD)
                surf.blit(sl_,(rx+lbw-sl_.get_width()-80,ey+6))
                wl=self.font_small.render(f"W{entry['wave']} Lv{entry.get('level',1)}",True,C_GRAY)
                surf.blit(wl,(rx+lbw-wl.get_width()-14,ey+12))
        return rects

class SettingsScreen:
    def __init__(self):
        self.font_title=get_font(28,bold=True,mono=True)
        self.font_body=get_font(15); self.font_btn=get_font(16,bold=True,mono=True)
        self.sfx_on=True; self.music_on=True; self.sfx_vol=70; self.music_vol=40
    def draw(self,surf):
        surf.fill(C_BG)
        pw,ph=520,360; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        draw_rounded_rect(surf,C_PANEL,(px,py,pw,ph),14,2,C_PURPLE)
        t=self.font_title.render("SETTINGS",True,C_PURPLE_L)
        surf.blit(t,(px+pw//2-t.get_width()//2,py+18))
        rects={}; y=py+70
        for label,ton,tvol,on_v,vol_v in [("Background Music","mus_toggle","mus_slider",self.music_on,self.music_vol),
                                            ("Sound Effects","sfx_toggle","sfx_slider",self.sfx_on,self.sfx_vol)]:
            surf.blit(self.font_body.render(label,True,C_GRAY_L),(px+24,y+8))
            tog=pygame.Rect(px+240,y,80,36)
            pygame.draw.rect(surf,C_GREEN if on_v else C_GRAY,tog,border_radius=8)
            tl=self.font_btn.render("ON" if on_v else "OFF",True,C_WHITE)
            surf.blit(tl,(tog.centerx-tl.get_width()//2,tog.centery-tl.get_height()//2))
            rects[ton]=tog
            sl_r=pygame.Rect(px+334,y+8,150,20)
            pygame.draw.rect(surf,C_CARD,sl_r,border_radius=6)
            pygame.draw.rect(surf,C_PURPLE,(sl_r.x,sl_r.y,int(sl_r.width*vol_v/100),sl_r.height),border_radius=6)
            pygame.draw.rect(surf,C_BORDER,sl_r,1,border_radius=6)
            surf.blit(self.font_body.render(f"{vol_v}%",True,C_WHITE),(sl_r.right+6,sl_r.y))
            rects[tvol]=sl_r; y+=66
        back_r=pygame.Rect(px+20,py+ph-58,pw-40,42)
        pygame.draw.rect(surf,C_PURPLE,back_r,border_radius=8)
        bl=self.font_btn.render("Back",True,C_WHITE)
        surf.blit(bl,(back_r.centerx-bl.get_width()//2,back_r.centery-bl.get_height()//2))
        rects["back"]=back_r; return rects

class NameInputScreen:
    def __init__(self):
        self.font_big=get_font(32,bold=True,mono=True)
        self.font_body=get_font(16); self.font_btn=get_font(18,bold=True,mono=True)
        self.text=""; self.cursor_t=0.0
    def handle_key(self,event):
        if event.key==pygame.K_RETURN: return "confirm"
        elif event.key==pygame.K_BACKSPACE: self.text=self.text[:-1]
        elif len(self.text)<14 and event.unicode.isprintable(): self.text+=event.unicode
        return None
    def draw(self,surf,dt):
        self.cursor_t+=dt
        overlay=pygame.Surface((SCREEN_W,SCREEN_H),pygame.SRCALPHA)
        overlay.fill((0,0,20,200)); surf.blit(overlay,(0,0))
        pw,ph=460,230; px=SCREEN_W//2-pw//2; py=SCREEN_H//2-ph//2
        draw_rounded_rect(surf,C_PANEL,(px,py,pw,ph),14,2,C_PURPLE)
        t=self.font_big.render("Enter your name",True,C_PURPLE_L)
        surf.blit(t,(px+pw//2-t.get_width()//2,py+18))
        cursor="|" if int(self.cursor_t*2)%2==0 else " "
        inp=pygame.Rect(px+30,py+80,pw-60,48)
        pygame.draw.rect(surf,C_CARD,inp,border_radius=8)
        pygame.draw.rect(surf,C_PURPLE,inp,2,border_radius=8)
        name_txt=self.font_big.render(self.text+cursor,True,C_WHITE)
        surf.blit(name_txt,(inp.centerx-name_txt.get_width()//2,inp.centery-name_txt.get_height()//2))
        ok_r=pygame.Rect(px+40,py+ph-56,pw-80,38)
        pygame.draw.rect(surf,C_PURPLE,ok_r,border_radius=8)
        ok_l=self.font_btn.render("SAVE SCORE",True,C_WHITE)
        surf.blit(ok_l,(ok_r.centerx-ok_l.get_width()//2,ok_r.centery-ok_l.get_height()//2))
        return ok_r


# ══════════════════════════════════════════════════════════════
#  CAMERA
# ══════════════════════════════════════════════════════════════
class Camera:
    def __init__(self): self.x=self.y=0.0
    def update(self,px,py):
        tx=px-GAME_W//2; ty=py-SCREEN_H//2
        self.x+=(tx-self.x)*0.1; self.y+=(ty-self.y)*0.1
        self.x=max(0,min(MAP_PX_W-GAME_W,self.x))
        self.y=max(0,min(MAP_PX_H-SCREEN_H,self.y))


# ══════════════════════════════════════════════════════════════
#  MAIN GAME
# ══════════════════════════════════════════════════════════════
class Game:
    STATE_MENU      = "menu"
    STATE_PLAYING   = "playing"
    STATE_SHOP      = "shop"
    STATE_PAUSED    = "paused"
    STATE_GAMEOVER  = "gameover"
    STATE_SETTINGS  = "settings"
    STATE_NAMEINPUT = "nameinput"

    def __init__(self,screen,clock):
        self.screen=screen; self.clock=clock; self.state=self.STATE_MENU
        self.main_menu=MainMenu(); self.shop_screen=ShopScreen()
        self.pause_screen=PauseScreen(); self.go_screen=GameOverScreen()
        self.settings_screen=SettingsScreen(); self.name_input=NameInputScreen()
        self.sound=SoundManager()
        self.game_surf=pygame.Surface((GAME_W,SCREEN_H))
        self.debug_mode=False; self.shooting=False
        self._init_game()

    def _init_game(self):
        self.game_map=GameMap(seed=random.randint(10,999))
        cx=(MAP_COLS//2)*TILE+TILE//2; cy=(MAP_ROWS//2)*TILE+TILE//2
        self.player=Player(cx,cy); self.camera=Camera()
        self.wave_mgr=WaveManager(self.game_map)
        self.spells: List[Spell]=[]; self.particles=ParticleSystem()
        self.fog=FogOfWar(); self.hud=HUD()
        self.floats: List[dict]=[]
        self.frost_effects: List[FrostNovaEffect]=[]
        self.thunder_effects: List[ThunderEffect]=[]
        self.firering_effects: List[FireRingEffect]=[]
        self.tele_effects: List[TeleportEffect]=[]
        self.level_up_timer=0.0
        self.shooting=False

    def run(self):
        while True:
            dt=self.clock.tick(FPS)/1000.0; dt=min(dt,0.05)
            self._handle_events(dt); self._update(dt); self._draw(dt)
            pygame.display.flip()

    def _handle_events(self,dt):
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN: self._handle_key(event)
            if event.type==pygame.MOUSEBUTTONDOWN: self._handle_click(event)
            if event.type==pygame.MOUSEBUTTONUP:
                if event.button==1: self.shooting=False

    def _handle_key(self,event):
        if event.key==pygame.K_F1: self.debug_mode=not self.debug_mode
        if event.key==pygame.K_m:
            self.sound.music_on=not self.sound.music_on

        if self.state==self.STATE_NAMEINPUT:
            result=self.name_input.handle_key(event)
            if result=="confirm":
                name=self.name_input.text.strip() or "Wizard"
                self.main_menu.save_score(name,self.player.score,self.wave_mgr.wave_num,self.player.level)
                self.state=self.STATE_MENU

        elif self.state==self.STATE_PLAYING:
            if event.key in (pygame.K_p,pygame.K_ESCAPE): self.state=self.STATE_PAUSED
            if event.key==pygame.K_SPACE: self.shooting=True
            if event.key==pygame.K_q: self._use_frost()
            if event.key==pygame.K_e: self._use_thunder()
            if event.key==pygame.K_r: self._use_shield()
            if event.key==pygame.K_f: self._use_firering()
            if event.key==pygame.K_t: self._use_teleport()

        elif self.state==self.STATE_PAUSED:
            if event.key in (pygame.K_p,pygame.K_ESCAPE): self.state=self.STATE_PLAYING

    def _handle_click(self,event):
        if event.button!=1: return
        mpos=pygame.mouse.get_pos()
        if self.state==self.STATE_MENU:
            rects=self.main_menu.draw(self.screen,0)
            if rects.get("start") and rects["start"].collidepoint(mpos):
                self._init_game(); self.wave_mgr.start_wave(); self.state=self.STATE_PLAYING
            elif rects.get("settings") and rects["settings"].collidepoint(mpos):
                self.state=self.STATE_SETTINGS
        elif self.state==self.STATE_PLAYING: self.shooting=True
        elif self.state==self.STATE_PAUSED:
            btn=self.pause_screen.draw(self.screen)
            if btn.collidepoint(mpos): self.state=self.STATE_PLAYING
        elif self.state==self.STATE_SHOP:
            sb,cs,hb,ch,cb,cc,cont,sc,hc,crc=self.shop_screen.get_btn_rects(self.player)
            if sb.collidepoint(mpos) and cs:
                self.player.crystals-=sc; self.player.spell_upgrade_level+=1
                self._add_float_screen("+12 Spell Damage!",C_PURPLE)
            elif hb.collidepoint(mpos) and ch:
                self.player.crystals-=hc; self.player.hp_upgrade_level+=1
                self.player.max_hp+=20; self.player.hp=min(self.player.hp+20,self.player.max_hp)
                self._add_float_screen("+20 HP!",C_HP_GREEN)
            elif cb.collidepoint(mpos) and cc:
                self.player.crystals-=crc
                self.player.crit_chance=min(0.4,self.player.crit_chance+0.05)
                self._add_float_screen(f"+5% Crit! ({int(self.player.crit_chance*100)}%)",C_CRIT)
            elif cont.collidepoint(mpos):
                self.wave_mgr.start_wave(); self.state=self.STATE_PLAYING
        elif self.state==self.STATE_GAMEOVER:
            btns=self.go_screen.draw(self.screen,self.player,self.wave_mgr.wave_num,0)
            if btns.get("menu") and btns["menu"].collidepoint(mpos): self._init_game(); self.state=self.STATE_MENU
            elif btns.get("save") and btns["save"].collidepoint(mpos): self.name_input.text=""; self.state=self.STATE_NAMEINPUT
            elif btns.get("retry") and btns["retry"].collidepoint(mpos):
                self._init_game(); self.wave_mgr.start_wave(); self.state=self.STATE_PLAYING
        elif self.state==self.STATE_SETTINGS:
            btns=self.settings_screen.draw(self.screen); ss=self.settings_screen
            if btns.get("sfx_toggle") and btns["sfx_toggle"].collidepoint(mpos):
                ss.sfx_on=not ss.sfx_on; self.sound.sfx_on=ss.sfx_on
            elif btns.get("mus_toggle") and btns["mus_toggle"].collidepoint(mpos):
                ss.music_on=not ss.music_on; self.sound.music_on=ss.music_on
            elif btns.get("back") and btns["back"].collidepoint(mpos): self.state=self.STATE_MENU
            elif btns.get("sfx_slider") and btns["sfx_slider"].collidepoint(mpos):
                rel=mpos[0]-btns["sfx_slider"].x
                ss.sfx_vol=max(0,min(100,int(100*rel/btns["sfx_slider"].width)))
                self.sound.sfx_vol=ss.sfx_vol
            elif btns.get("mus_slider") and btns["mus_slider"].collidepoint(mpos):
                rel=mpos[0]-btns["mus_slider"].x
                ss.music_vol=max(0,min(100,int(100*rel/btns["mus_slider"].width)))
                self.sound.music_vol=ss.music_vol
        elif self.state==self.STATE_NAMEINPUT:
            ok=self.name_input.draw(self.screen,0)
            if ok.collidepoint(mpos):
                name=self.name_input.text.strip() or "Wizard"
                self.main_menu.save_score(name,self.player.score,self.wave_mgr.wave_num,self.player.level)
                self.state=self.STATE_MENU

    # ── SKILLS ───────────────────────────────────────────────
    def _use_frost(self):
        if not self.player.try_frost(): return
        self.sound.play("frost")
        self.frost_effects.append(FrostNovaEffect(self.player.x,self.player.y))
        cnt=0
        for en in self.wave_mgr.enemies:
            if dist(self.player.x,self.player.y,en.x,en.y)<=FROST_RADIUS:
                en.freeze(2.5); cnt+=1
                self.particles.emit(en.x,en.y,C_FROST,count=10,life=0.6,speed=50)
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        self._add_float(self.player.x-cam_x,self.player.y-cam_y-55,f"FROST NOVA! ({cnt} frozen)",C_FROST)
        self.particles.emit(self.player.x,self.player.y,C_FROST,count=30,life=0.8,speed=120)

    def _use_thunder(self):
        if not self.player.try_thunder(): return
        self.sound.play("thunder")
        alive_enemies=[e for e in self.wave_mgr.enemies if e.alive]
        targets=random.sample(alive_enemies,min(THUNDER_STRIKES,len(alive_enemies)))
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        prev_x,prev_y=self.player.x,self.player.y
        for en in targets:
            dmg=int(self.player.spell_dmg*1.9)
            en.take_damage(dmg)
            self.thunder_effects.append(ThunderEffect(prev_x,prev_y,en.x,en.y))
            self.particles.emit(en.x,en.y,C_THUNDER,count=12,life=0.4,speed=80)
            self._add_float(en.x-cam_x,en.y-cam_y-20,f"THUNDER -{dmg}",C_THUNDER)
            if not en.alive:
                leveled=self.player.kill_enemy(en.crystal,en.score)
                self.particles.emit(en.x,en.y,C_GOLD,count=20,life=0.8,size=5)
                if leveled: self._on_level_up()
            prev_x,prev_y=en.x,en.y
        self._add_float(self.player.x-cam_x,self.player.y-cam_y-55,f"THUNDER STORM ({len(targets)} targets)!",C_THUNDER)
        add_shake(6)

    def _use_shield(self):
        if not self.player.try_shield(): return
        self.sound.play("shield")
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        self._add_float(self.player.x-cam_x,self.player.y-cam_y-55,f"ARCANE SHIELD! ({SHIELD_ABSORB} absorb)",C_SHIELD)
        self.particles.emit(self.player.x,self.player.y,C_SHIELD,count=25,life=0.8,speed=100)

    def _use_firering(self):
        if not self.player.try_firering(): return
        self.sound.play("fire")
        effect=FireRingEffect(self.player.x,self.player.y)
        self.firering_effects.append(effect)
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        self._add_float(self.player.x-cam_x,self.player.y-cam_y-55,"FIRE RING!",C_FIRE)
        self.particles.emit(self.player.x,self.player.y,C_FIRE,count=20,life=0.6,speed=90)

    def _use_teleport(self):
        if not self.player.try_teleport(): return
        mx,my=pygame.mouse.get_pos()
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        wx,wy=mx+cam_x,my+cam_y
        tc,tr=world_to_tile(wx,wy)
        if self.game_map.is_walkable(tc,tr):
            self.tele_effects.append(TeleportEffect(self.player.x,self.player.y))
            self.player.x,self.player.y=float(wx),float(wy)
            self.tele_effects.append(TeleportEffect(self.player.x,self.player.y))
            self.sound.play("teleport")
            self.particles.emit(self.player.x,self.player.y,C_TELE,count=20,life=0.5,speed=100)
            self._add_float(self.player.x-cam_x,self.player.y-cam_y-55,"TELEPORT!",C_TELE)
        else:
            self.player.teleport_cd=0  # refund if invalid target

    def _on_level_up(self):
        self.sound.play("level_up")
        self.level_up_timer=2.5
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        self._add_float(self.player.x-cam_x,self.player.y-cam_y-80,f"LEVEL UP! Lv {self.player.level}!",C_EXP)
        self.particles.emit(self.player.x,self.player.y,C_EXP,count=30,life=1.0,speed=100)

    # ── UPDATE ───────────────────────────────────────────────
    def _update(self,dt):
        self.sound.update(dt)
        if self.state!=self.STATE_PLAYING: return
        keys=pygame.key.get_pressed()
        self.player.update(dt,keys,self.game_map)
        self.camera.update(self.player.x,self.player.y)
        cam_x,cam_y=int(self.camera.x),int(self.camera.y)
        self.level_up_timer=max(0,self.level_up_timer-dt)

        # Shoot
        if self.shooting or keys[pygame.K_SPACE]:
            mx,my=pygame.mouse.get_pos()
            spell=self.player.try_shoot(mx+cam_x,my+cam_y)
            if spell:
                self.spells.append(spell)
                self.particles.emit(self.player.x,self.player.y,C_PURPLE,5,life=0.3)
                self.sound.play("spell",50)
                if spell.crit: self.sound.play("crit",70)

        # Update spells
        for sp in self.spells: sp.update(dt,self.game_map)
        self.spells=[sp for sp in self.spells if sp.alive]

        # Spell-enemy collision
        for sp in self.spells:
            for en in self.wave_mgr.enemies:
                if not en.alive: continue
                if dist(sp.x,sp.y,en.x,en.y)<en.size+SPELL_RADIUS:
                    en.take_damage(sp.damage); sp.hit_count+=1
                    if sp.hit_count>=sp.max_hits: sp.alive=False
                    self.particles.emit(en.x,en.y,en.color,count=8,life=0.45)
                    color=C_CRIT if sp.crit else C_ORANGE
                    label=f"CRIT -{sp.damage}!" if sp.crit else f"-{sp.damage}"
                    self._add_float(en.x-cam_x,en.y-cam_y-20,label,color)
                    self.sound.play("hit",35)
                    if sp.crit: self.particles.emit(en.x,en.y,C_CRIT,count=15,life=0.4,size=5)
                    if not en.alive:
                        leveled=self.player.kill_enemy(en.crystal,en.score)
                        self.particles.emit(en.x,en.y,C_GOLD,count=22,life=0.8,size=6)
                        self._add_float(en.x-cam_x,en.y-cam_y-44,f"+{en.crystal}C +{en.score}pts",C_GOLD)
                        self.sound.play("die",45); self.sound.play("crystal",60)
                        if leveled: self._on_level_up()

        # Wave update
        prev_hp=self.player.hp
        self.wave_mgr.update(dt,self.player)
        self.wave_mgr.tick_between(dt)
        if self.player.hp<prev_hp:
            self.sound.play("hurt",70); add_shake(8,0.2)

        # Fire ring effects
        for e in self.firering_effects:
            e.update(dt,self.wave_mgr.enemies,self.player.spell_dmg,self.particles,self.floats,cam_x,cam_y,self.sound)
        self.firering_effects=[e for e in self.firering_effects if e.alive]

        # Other effects
        for e in self.frost_effects: e.update(dt)
        self.frost_effects=[e for e in self.frost_effects if e.alive]
        for e in self.thunder_effects: e.update(dt)
        self.thunder_effects=[e for e in self.thunder_effects if e.alive]
        for e in self.tele_effects: e.update(dt)
        self.tele_effects=[e for e in self.tele_effects if e.alive]

        # Check killed enemies inside firering
        for en in self.wave_mgr.enemies:
            if not en.alive:
                leveled=self.player.kill_enemy(en.crystal,en.score)
                if leveled: self._on_level_up()

        self.particles.update(dt)
        self.floats=[f for f in self.floats if f["life"]>0]
        for f in self.floats: f["y"]-=55*dt; f["life"]-=dt

        if self.player.hp<=0:
            self.state=self.STATE_GAMEOVER
            add_shake(20,0.6)
            return
        if self.wave_mgr.ready_for_next:
            self.wave_mgr.between_waves=False
            self.sound.play("wave_end")
            self.state=self.STATE_SHOP

    # ── DRAW ─────────────────────────────────────────────────
    def _draw(self,dt):
        self.screen.fill(C_BG)
        if self.state==self.STATE_MENU: self.main_menu.draw(self.screen,dt)
        elif self.state==self.STATE_SETTINGS: self.settings_screen.draw(self.screen)
        elif self.state in (self.STATE_PLAYING,self.STATE_PAUSED,self.STATE_SHOP):
            self._draw_game(dt)
            if self.state==self.STATE_PAUSED: self.pause_screen.draw(self.screen)
            elif self.state==self.STATE_SHOP: self.shop_screen.draw(self.screen,self.player)
        elif self.state==self.STATE_GAMEOVER:
            self._draw_game(dt); self.go_screen.draw(self.screen,self.player,self.wave_mgr.wave_num,dt)
        elif self.state==self.STATE_NAMEINPUT:
            self._draw_game(dt); self.name_input.draw(self.screen,dt)

    def _draw_game(self,dt):
        cam_x=int(self.camera.x); cam_y=int(self.camera.y)
        sx, sy = get_shake_offset(dt)
        cam_x+=int(sx); cam_y+=int(sy)
        self.game_surf.fill(C_BG)
        self.game_map.draw(self.game_surf,cam_x,cam_y)
        if self.debug_mode: self.wave_mgr.draw_debug(self.game_surf,cam_x,cam_y)
        # Effects behind enemies
        for e in self.frost_effects: e.draw(self.game_surf,cam_x,cam_y)
        for e in self.firering_effects: e.draw(self.game_surf,cam_x,cam_y)
        for e in self.tele_effects: e.draw(self.game_surf,cam_x,cam_y)
        # Enemies and projectiles
        for en in self.wave_mgr.enemies:
            if -80<en.x-cam_x<GAME_W+80 and -80<en.y-cam_y<SCREEN_H+80:
                en.draw(self.game_surf,cam_x,cam_y)
        for p in self.wave_mgr.projectiles:
            p.draw(self.game_surf,cam_x,cam_y)
        # Player
        self.player.draw(self.game_surf,cam_x,cam_y)
        # Thunder
        for e in self.thunder_effects: e.draw(self.game_surf,cam_x,cam_y)
        # Spells
        for sp in self.spells: sp.draw(self.game_surf,cam_x,cam_y)
        # Particles
        self.particles.draw(self.game_surf,cam_x,cam_y)
        # Fog
        self.fog.draw(self.game_surf,cam_x,cam_y,self.player.x,self.player.y)
        # Floating texts
        font_ft=get_font(13,bold=True)
        for f in self.floats:
            alpha=min(255,int(f["life"]*280))
            ft=font_ft.render(f["text"],True,f["color"]); ft.set_alpha(alpha)
            self.game_surf.blit(ft,(int(f["x"])-ft.get_width()//2,int(f["y"])))
        self.screen.blit(self.game_surf,(0,0))
        cam_x_real=int(self.camera.x); cam_y_real=int(self.camera.y)
        self.hud.draw(self.screen,self.player,self.wave_mgr,self.debug_mode,cam_x_real,cam_y_real)
        self.hud.draw_combo_popup(self.screen,self.player)
        self._draw_wave_banner()
        if self.level_up_timer>0: self._draw_level_up_banner()
        if self.debug_mode: self._draw_debug_overlay()

    def _draw_wave_banner(self):
        if self.wave_mgr.between_waves and self.wave_mgr.wave_num>0:
            t_left=self.wave_mgr.wave_end_timer; total=self.wave_mgr.BETWEEN_DELAY
            if t_left>total-2.0:
                alpha=int(255*min(1.0,(t_left-(total-2.0))*2))
                font=get_font(36,bold=True,mono=True)
                msg=f"WAVE {self.wave_mgr.wave_num} COMPLETE!"
                mt=font.render(msg,True,C_GOLD); mt.set_alpha(alpha)
                self.screen.blit(mt,(GAME_W//2-mt.get_width()//2,SCREEN_H//2-50))
                sf=get_font(17)
                st=sf.render("Visit shop to upgrade...",True,C_GRAY_L); st.set_alpha(alpha)
                self.screen.blit(st,(GAME_W//2-st.get_width()//2,SCREEN_H//2+16))

    def _draw_level_up_banner(self):
        t=self.level_up_timer/2.5; alpha=int(t*255)
        font=get_font(30,bold=True,mono=True)
        txt=font.render(f"LEVEL UP!  Lv {self.player.level}",True,C_EXP)
        txt.set_alpha(alpha)
        y=SCREEN_H//2-90+int((1-t)*20)
        self.screen.blit(txt,(GAME_W//2-txt.get_width()//2,y))

    def _draw_debug_overlay(self):
        panel=pygame.Surface((270,64),pygame.SRCALPHA)
        panel.fill((20,10,10,200)); self.screen.blit(panel,(8,8))
        pygame.draw.rect(self.screen,C_RED,(8,8,270,64),1,border_radius=6)
        fd=get_font(11,bold=True,mono=True)
        for i,(txt,col) in enumerate([("DEBUG MODE",C_RED),("BFS: Surrounding goblin/orc",C_BFS),
                                        ("DFS: Patrol shadow",C_DFS),("A*: Elite/Boss/Golem",C_ASTAR)]):
            self.screen.blit(fd.render(txt,True,col),(12,12+i*12))

    def _add_float(self,x,y,text,color):
        self.floats.append({"x":x,"y":y,"text":text,"color":color,"life":1.4})

    def _add_float_screen(self,text,color):
        self.floats.append({"x":GAME_W//2,"y":SCREEN_H//2,"text":text,"color":color,"life":1.6})


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════
def main():
    pygame.init()
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
    screen=pygame.display.set_mode((SCREEN_W,SCREEN_H))
    pygame.display.set_caption(TITLE)
    icon=pygame.Surface((32,32),pygame.SRCALPHA)
    pygame.draw.circle(icon,C_PURPLE,(16,16),14)
    pygame.draw.circle(icon,C_CYAN,(16,16),8)
    pygame.draw.circle(icon,C_WHITE,(16,16),4)
    pygame.display.set_icon(icon)

    print("="*60)
    print("  MYSTIC REALM DEFENDER v3.0")
    print("  Initializing sounds...")
    print(f"  NumPy: {'Available (HD audio)' if HAS_NUMPY else 'Not found (basic audio)'}")
    print("="*60)
    print("  Controls:")
    print("  WASD / Arrows  - Move")
    print("  Click / SPACE  - Fire spell")
    print("  Q - Frost Nova    E - Thunder Storm")
    print("  R - Arcane Shield F - Fire Ring")
    print("  T - Teleport      P/ESC - Pause")
    print("  F1 - Debug paths  M - Toggle music")
    print("="*60)

    # Optional external music
    music_path=os.path.join("sound","nam.mp3")
    if os.path.exists(music_path):
        try:
            pygame.mixer.music.load(music_path)
            pygame.mixer.music.set_volume(0.4)
            pygame.mixer.music.play(-1)
            print(f"  Music: {music_path} loaded.")
        except Exception as e:
            print(f"  Music load failed: {e}")
    else:
        print("  No external music file - using synthesized ambient music.")

    clock=pygame.time.Clock()
    game=Game(screen,clock)
    game.run()

if __name__=="__main__":
    main()