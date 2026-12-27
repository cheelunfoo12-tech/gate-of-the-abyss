"""Procedural dark-fantasy music and sound effects with headless fallback."""

from array import array
import math
import random
from typing import Dict
import pygame

SAMPLE_RATE = 22050
MUSIC_VOLUME = 0.28


class SoundManager:
    """Synthesizes and plays procedural music and SFX."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.music: pygame.mixer.Sound | None = None
        self.music_channel: pygame.mixer.Channel | None = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_sounds()
            self.music = self._build_ambient_music()
            pygame.mixer.set_reserved(1)
            self.music_channel = pygame.mixer.Channel(0)
            self.music_channel.set_volume(MUSIC_VOLUME)
            self.music_channel.play(self.music, loops=-1)
        except pygame.error:
            self.enabled = False

    def _build_ambient_music(self) -> pygame.mixer.Sound:
        chord_duration = 3.0
        fade_duration = 0.6
        chords = (
            (73.42, 174.61, 220.00),  # D minor
            (58.27, 146.83, 174.61),  # B-flat major
            (87.31, 220.00, 261.63),  # F major
            (65.41, 164.81, 196.00),  # C major
        )
        melody = (293.66, 349.23, 440.00, 392.00, 349.23, 261.63, 293.66, 220.00)
        melody_step = chord_duration * len(chords) / len(melody)
        n_samples = int(SAMPLE_RATE * chord_duration * len(chords))
        buf = array("h")

        def chord_sample(chord: tuple[float, float, float], time: float) -> float:
            bass, middle, high = chord
            return (
                0.50 * math.sin(math.tau * bass * time)
                + 0.25 * math.sin(math.tau * middle * time)
                + 0.18 * math.sin(math.tau * high * time)
                + 0.07 * math.sin(math.tau * bass * 2 * time)
            )

        for i in range(n_samples):
            time = i / SAMPLE_RATE
            chord_index = int(time / chord_duration)
            chord_time = time - chord_index * chord_duration
            blend = min(1.0, chord_time / fade_duration)
            previous = chord_sample(chords[chord_index - 1], time)
            current = chord_sample(chords[chord_index], time)
            chord = previous * (1.0 - blend) + current * blend

            melody_index = int(time / melody_step) % len(melody)
            note_time = time % melody_step
            note_envelope = (1.0 - note_time / melody_step) ** 3
            pluck = 0.08 * math.sin(math.tau * melody[melody_index] * note_time) * note_envelope
            swell = 0.86 + 0.14 * math.sin(math.tau * time / (chord_duration * len(chords)))
            sample = (chord * 0.78 + pluck) * swell * 0.5
            buf.append(int(max(-1.0, min(1.0, sample)) * 32767))

        return pygame.mixer.Sound(buffer=buf)

    def _synth_tone(
        self,
        freq_start: float,
        freq_end: float,
        duration: float,
        volume: float = 0.25,
        noise: float = 0.0,
    ) -> pygame.mixer.Sound:
        n_samples = int(SAMPLE_RATE * duration)
        buf = array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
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
        if self.music_channel is not None:
            self.music_channel.set_volume(0.0 if self.muted else MUSIC_VOLUME)
        return self.muted
