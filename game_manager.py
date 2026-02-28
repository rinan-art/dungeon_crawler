"""
game_manager.py — Central orchestrator for the Dungeon Crawler.

Owns the hero, enemy list, dungeon, and HUD.  Handles the spawn timer,
attack input, attack-vs-enemy collision, enemy–hero damage, kill-based
score tracking, game-over state, and restart.
"""

import random

import pygame

from settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    HERO_SIZE, ENEMY_SIZE, ENEMY_DAMAGE,
    SPAWN_INTERVAL_MIN, SPAWN_INTERVAL_MAX,
    SPAWN_PER_WAVE_MIN, SPAWN_PER_WAVE_MAX,
    MAX_ENEMIES, FPS, SCORE_PER_KILL,
    ORB_DROP_CHANCE, ORB_HEAL_AMOUNT,
)
from sprites import create_hero_sprites, create_enemy_sprites
from hero import Hero
from enemy import Enemy
from dungeon import Dungeon
from hud import HUD
from health_orb import HealthOrb, OrbCollectVFX


class GameManager:
    """Top-level game-state manager.

    Call :meth:`handle_event`, :meth:`update`, and :meth:`draw` once per
    frame from the main loop.
    """

    def __init__(self) -> None:
        # Shared sprite sheets (generated once, reused by all instances)
        self._hero_sprites = create_hero_sprites()
        self._enemy_sprites = create_enemy_sprites()

        # Sub-systems
        self.dungeon = Dungeon()
        self.hud = HUD()

        # Spawn-point pool (floor tiles near the map edges)
        self._spawn_points = self.dungeon.get_edge_floor_tiles()

        # Mutable game state — initialised via reset()
        self.hero: Hero = None  # type: ignore[assignment]
        self.enemies: list[Enemy] = []
        self.health_orbs: list[HealthOrb] = []
        self.collect_vfx: list[OrbCollectVFX] = []
        self.score: int = 0
        self._spawn_timer: float = 0.0
        self._next_spawn: float = 0.0
        # Track which enemies have already been hit by the *current* swing
        # so a single swing can't score the same enemy twice.
        self._attack_hit_ids: set[int] = set()
        self.running: bool = True

        self.reset()

    # ── reset / restart ──────────────────────────────────────────────────

    def reset(self) -> None:
        """(Re)initialise all mutable game state."""
        self.hero = Hero(
            SCREEN_WIDTH / 2 - HERO_SIZE / 2,
            SCREEN_HEIGHT / 2 - HERO_SIZE / 2,
            self._hero_sprites,
        )
        self.enemies.clear()
        self.health_orbs.clear()
        self.collect_vfx.clear()
        self.score = 0
        self._spawn_timer = 0.0
        self._next_spawn = self._random_spawn_interval()
        self._attack_hit_ids.clear()

    # ── event handling ───────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process a single pygame event.

        Returns ``False`` when the game should quit.
        """
        if event.type == pygame.QUIT:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            # Restart when dead
            if event.key == pygame.K_r and not self.hero.alive:
                self.reset()
            # Attack — spacebar
            if event.key == pygame.K_SPACE:
                self._try_attack()

        # Attack — left mouse button
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._try_attack()

        return True

    # ── per-frame update ─────────────────────────────────────────────────

    def update(self, keys: pygame.key.ScancodeWrapper) -> None:
        # Dungeon ambient (torches)
        self.dungeon.update()

        if not self.hero.alive:
            return

        # Hero movement
        self.hero.update(keys, self.dungeon.wall_rects)

        # Enemy spawning
        self._spawn_timer += 1.0 / FPS
        if self._spawn_timer >= self._next_spawn:
            self._spawn_wave()
            self._spawn_timer = 0.0
            self._next_spawn = self._random_spawn_interval()

        # Enemy updates (track hero)
        hero_cx = self.hero.center_x
        hero_cy = self.hero.center_y
        for enemy in self.enemies:
            enemy.update(hero_cx, hero_cy, self.dungeon.wall_rects)

        # Attack-vs-enemy collision (while swing is active)
        if self.hero.attacking:
            self._check_attack_vs_enemies()
        else:
            # Swing ended — clear the per-swing hit set
            self._attack_hit_ids.clear()

        # Collision: enemy → hero (damage)
        self._check_enemy_hero_collisions()

        # Prune dead enemies — spawn health orbs from freshly killed ones
        for enemy in self.enemies:
            if not enemy.alive:
                self._maybe_spawn_orb(enemy.center_x, enemy.center_y)
        self.enemies = [e for e in self.enemies if e.alive]

        # Health-orb updates + hero pickup
        hero_cx = self.hero.center_x
        hero_cy = self.hero.center_y
        for orb in self.health_orbs:
            orb.update()
            if orb.alive and orb.hero_can_collect(hero_cx, hero_cy):
                healed = self.hero.heal(orb.heal_amount)
                self.collect_vfx.append(
                    OrbCollectVFX(orb.x, orb.y,
                                  orb.heal_amount if healed > 0 else 0))
                orb.alive = False
        self.health_orbs = [o for o in self.health_orbs if o.alive]

        # Collection VFX updates
        for vfx in self.collect_vfx:
            vfx.update()
        self.collect_vfx = [v for v in self.collect_vfx if v.alive]

    # ── drawing ──────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        # 1. Static dungeon background
        self.dungeon.draw_background(surface)

        # 2. Torch glow
        self.dungeon.draw_torches(surface)

        # 3. Health orbs (on the floor, beneath characters)
        for orb in self.health_orbs:
            orb.draw(surface)

        # 4. Enemies (drawn before hero so hero appears on top)
        for enemy in self.enemies:
            enemy.draw(surface)

        # 5. Hero (includes attack swing visual)
        self.hero.draw(surface)

        # 6. Collection VFX (above characters)
        for vfx in self.collect_vfx:
            vfx.draw(surface)

        # 7. Atmospheric vignette
        self.dungeon.draw_vignette(surface)

        # 8. HUD (always on top)
        self.hud.draw(surface, self.hero.hp, self.score,
                      len(self.enemies), self.hero.alive)

    # ── private helpers ──────────────────────────────────────────────────

    def _try_attack(self) -> None:
        """Initiate an attack if the hero is alive and not on cooldown."""
        if self.hero.alive and not self.hero.attacking:
            self.hero.start_attack()
            self._attack_hit_ids.clear()

    @staticmethod
    def _random_spawn_interval() -> float:
        return random.uniform(SPAWN_INTERVAL_MIN, SPAWN_INTERVAL_MAX)

    def _spawn_wave(self) -> None:
        """Spawn a small wave of enemies from random edge floor tiles."""
        if not self._spawn_points:
            return

        count = random.randint(SPAWN_PER_WAVE_MIN, SPAWN_PER_WAVE_MAX)
        for _ in range(count):
            if len(self.enemies) >= MAX_ENEMIES:
                break
            px, py = random.choice(self._spawn_points)
            ex = px - ENEMY_SIZE / 2
            ey = py - ENEMY_SIZE / 2
            self.enemies.append(Enemy(ex, ey, self._enemy_sprites))

    def _maybe_spawn_orb(self, x: float, y: float) -> None:
        """Roll the dice and maybe drop a health orb at (*x*, *y*)."""
        if random.random() < ORB_DROP_CHANCE:
            self.health_orbs.append(HealthOrb(x, y))

    def _check_attack_vs_enemies(self) -> None:
        """Kill enemies whose centre falls inside the hero's sword arc."""
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            eid = id(enemy)
            if eid in self._attack_hit_ids:
                continue  # already hit by this swing
            if self.hero.is_point_in_attack(enemy.center_x, enemy.center_y):
                enemy.alive = False
                self._attack_hit_ids.add(eid)
                self.score += SCORE_PER_KILL

    def _check_enemy_hero_collisions(self) -> None:
        """Damage the hero when an enemy overlaps its hitbox."""
        hero_hb = self.hero.get_hitbox()
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if hero_hb.colliderect(enemy.get_hitbox()):
                self.hero.take_damage(ENEMY_DAMAGE)
                if self.hero.is_invincible:
                    break
