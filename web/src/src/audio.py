"""Procedural dark-fantasy sound effects with graceful headless fallback."""

from array import array
import math
import random
from typing import Dict
import pygame


class SoundManager:
    """Synthesizes and plays lightweight procedural SFX."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_sounds()
        except pygame.error:
            self.enabled = False

    def _synth_tone(
        self,
        freq_start: float,
        freq_end: float,
        duration: float,
        volume: float = 0.25,
        noise: float = 0.0,
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            env = (1.0 - t) ** 1.6
            val = math.sin(phase) * (1.0 - noise) + random.uniform(-1.0, 1.0) * noise
            buf.append(int(max(-1.0, min(1.0, val * env * volume)) * 32767))
        return pygame.mixer.Sound(buffer=buf)

    def _build_sounds(self) -> None:
        self.sounds["slash"] = self._synth_tone(320, 110, 0.12, volume=0.22, noise=0.45)
        self.sounds["fireball"] = self._synth_tone(480, 160, 0.22, volume=0.24, noise=0.35)
        self.sounds["hit"] = self._synth_tone(180, 65, 0.10, volume=0.28, noise=0.5)
        self.sounds["dash"] = self._synth_tone(240, 520, 0.11, volume=0.18, noise=0.3)
        self.sounds["potion"] = self._synth_tone(420, 760, 0.18, volume=0.20, noise=0.05)
        self.sounds["loot"] = self._synth_tone(580, 880, 0.15, volume=0.20, noise=0.0)
        self.sounds["level_up"] = self._synth_tone(330, 990, 0.38, volume=0.26, noise=0.0)

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted
