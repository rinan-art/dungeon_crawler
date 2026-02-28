"""
hud.py — Heads-Up Display: health bar, score, enemy count, and
game-over / controls overlay.
"""

import pygame

from settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT, HERO_MAX_HP,
    COLOR_BLACK, COLOR_WHITE,
    COLOR_HUD_HP_BG, COLOR_HUD_HP_FILL, COLOR_HUD_HP_FILL_LOW,
    COLOR_HUD_HP_BORDER, COLOR_HUD_TEXT, COLOR_HUD_TEXT_DIM,
)


class HUD:
    """Draws all on-screen UI elements."""

    # Health bar geometry
    HP_BAR_X = 16
    HP_BAR_Y = 16
    HP_BAR_W = 200
    HP_BAR_H = 18

    def __init__(self) -> None:
        self._font = pygame.font.SysFont('monospace', 14, bold=True)
        self._font_big = pygame.font.SysFont('monospace', 40, bold=True)
        self._font_med = pygame.font.SysFont('monospace', 18, bold=True)

    # ── drawing ──────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, hp: int, score: int,
             enemy_count: int, alive: bool) -> None:
        """Draw the full HUD layer."""
        self._draw_health_bar(surface, hp)
        self._draw_stats(surface, score, enemy_count)
        self._draw_controls(surface)

        if not alive:
            self._draw_game_over(surface, score)

    # ── health bar ───────────────────────────────────────────────────────

    def _draw_health_bar(self, surface: pygame.Surface, hp: int) -> None:
        x, y = self.HP_BAR_X, self.HP_BAR_Y
        w, h = self.HP_BAR_W, self.HP_BAR_H

        # Background
        pygame.draw.rect(surface, COLOR_HUD_HP_BG, (x, y, w, h))

        # Fill (colour shifts when low)
        ratio = max(0, hp / HERO_MAX_HP)
        fill_w = int(w * ratio)
        fill_colour = COLOR_HUD_HP_FILL if ratio > 0.3 else COLOR_HUD_HP_FILL_LOW
        if fill_w > 0:
            pygame.draw.rect(surface, fill_colour, (x, y, fill_w, h))

        # Border
        pygame.draw.rect(surface, COLOR_HUD_HP_BORDER, (x, y, w, h), 2)

        # Label
        label = self._font.render(f"HP  {hp}/{HERO_MAX_HP}", True, COLOR_HUD_TEXT)
        surface.blit(label, (x + w + 10, y + 1))

    # ── stats (score + enemies) ──────────────────────────────────────────

    def _draw_stats(self, surface: pygame.Surface, score: int,
                    enemy_count: int) -> None:
        score_txt = self._font.render(f"Score: {score}", True, COLOR_HUD_TEXT)
        enemy_txt = self._font.render(f"Enemies: {enemy_count}", True,
                                      COLOR_HUD_TEXT)
        surface.blit(score_txt, (SCREEN_WIDTH - 170, 16))
        surface.blit(enemy_txt, (SCREEN_WIDTH - 170, 34))

    # ── controls hint ────────────────────────────────────────────────────

    def _draw_controls(self, surface: pygame.Surface) -> None:
        hint = self._font.render(
            "WASD / Arrows: move  |  Space / LClick: attack  |  ESC: quit",
            True, COLOR_HUD_TEXT_DIM)
        surface.blit(hint, (10, SCREEN_HEIGHT - 22))

    # ── game-over overlay ────────────────────────────────────────────────

    def _draw_game_over(self, surface: pygame.Surface, score: int) -> None:
        # Dim the screen
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surface.blit(overlay, (0, 0))

        # Title
        title = self._font_big.render("GAME  OVER", True, (200, 40, 40))
        tw = title.get_width()
        surface.blit(title, ((SCREEN_WIDTH - tw) // 2, SCREEN_HEIGHT // 2 - 50))

        # Final score
        sc = self._font_med.render(f"Final Score: {score}", True, COLOR_HUD_TEXT)
        sw = sc.get_width()
        surface.blit(sc, ((SCREEN_WIDTH - sw) // 2, SCREEN_HEIGHT // 2 + 10))

        # Restart hint
        hint = self._font.render("Press  R  to restart  |  ESC  to quit",
                                 True, COLOR_HUD_TEXT_DIM)
        hw = hint.get_width()
        surface.blit(hint, ((SCREEN_WIDTH - hw) // 2, SCREEN_HEIGHT // 2 + 50))
