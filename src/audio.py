from __future__ import annotations

import io
import math
import struct
import wave
from typing import Dict

import pygame



class AudioManager:
    def __init__(self) -> None:
        self.enabled = bool(pygame.mixer and pygame.mixer.get_init())
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.channels: Dict[str, pygame.mixer.Channel] = {}
        self.wakka_toggle = False
        self.current_siren_key: str | None = None
        self.muted = False
        if not self.enabled:
            return

        self.channels = {
            "wakka": pygame.mixer.Channel(0),
            "siren": pygame.mixer.Channel(1),
            "effects": pygame.mixer.Channel(2),
            "voice": pygame.mixer.Channel(3),
        }

        self.sounds = {
            "wakka_a": self._generate_tone([420], 90, volume=0.22),
            "wakka_b": self._generate_tone([520], 90, volume=0.22),
            "power": self._generate_tone([210, 260], 420, volume=0.28),
            "fruit": self._generate_tone([880], 220, volume=0.3),
            "ghost": self._generate_tone([1320], 200, volume=0.3),
            "death": self._generate_sweep(700, 280, 900, volume=0.35),
            "victory": self._generate_melody([(660, 180), (880, 180), (990, 220)], volume=0.3),
            "siren_normal": self._generate_loop([320, 340], 420, volume=0.18),
            "siren_fast": self._generate_loop([480, 520], 300, volume=0.18),
            "siren_frightened": self._generate_loop([180], 520, volume=0.18),
        }
    def set_muted(self, muted: bool) -> None:
        self.muted = muted
        if muted:
            self.reset()


    def play_wakka_step(self) -> None:
        if not self.enabled or self.muted:
            return
        key = "wakka_a" if self.wakka_toggle else "wakka_b"
        self.wakka_toggle = not self.wakka_toggle
        self.channels["wakka"].play(self.sounds[key])

    def play_power_pellet(self) -> None:
        self._play_effect("power")

    def play_ghost_eaten(self) -> None:
        self._play_effect("ghost")

    def play_fruit(self) -> None:
        self._play_effect("fruit")

    def play_death(self) -> None:
        if not self.enabled or self.muted:
            return
        self.channels["wakka"].stop()
        self.stop_siren()
        self.channels["voice"].play(self.sounds["death"], fade_ms=50)

    def play_victory(self) -> None:
        if not self.enabled or self.muted:
            return
        self.channels["wakka"].stop()
        self.stop_siren()
        self.channels["voice"].play(self.sounds["victory"], fade_ms=50)

    def update_siren(self, *, active: bool, frightened: bool, pellet_ratio: float) -> None:
        if not self.enabled:
            return
        if self.muted:
            self.stop_siren()
            return
        if not active:
            self.stop_siren()
            return
        key = "siren_frightened" if frightened else ("siren_fast" if pellet_ratio < 0.3 else "siren_normal")
        if key == self.current_siren_key:
            return
        sound = self.sounds.get(key)
        if sound:
            self.channels["siren"].play(sound, loops=-1, fade_ms=100)
            self.current_siren_key = key

    def stop_siren(self) -> None:
        if not self.enabled:
            return
        if self.current_siren_key is not None:
            self.channels["siren"].fadeout(150)
            self.current_siren_key = None

    def reset(self) -> None:
        if not self.enabled:
            return
        self.stop_siren()
        self.channels["wakka"].stop()
        self.channels["effects"].stop()
        self.channels["voice"].stop()

    def _play_effect(self, key: str) -> None:
        if not self.enabled or self.muted:
            return
        sound = self.sounds.get(key)
        if sound:
            channel = self.channels["effects"]
            channel.play(sound)

    def _generate_tone(self, freqs: list[int], duration_ms: int, volume: float, sample_rate: int = 22050) -> pygame.mixer.Sound:
        n_samples = int(sample_rate * duration_ms / 1000)
        frames = bytearray()
        for i in range(n_samples):
            sample = sum(math.sin(2 * math.pi * freq * i / sample_rate) for freq in freqs) / len(freqs)
            value = int(sample * 32767 * volume)
            frames += struct.pack("<h", value)
        return self._build_sound(bytes(frames), sample_rate)

    def _generate_loop(self, freqs: list[int], duration_ms: int, volume: float) -> pygame.mixer.Sound:
        return self._generate_tone(freqs, duration_ms, volume)

    def _generate_sweep(self, start_freq: int, end_freq: int, duration_ms: int, volume: float, sample_rate: int = 22050) -> pygame.mixer.Sound:
        n_samples = int(sample_rate * duration_ms / 1000)
        frames = bytearray()
        for i in range(n_samples):
            t = i / n_samples
            freq = start_freq + (end_freq - start_freq) * t
            sample = math.sin(2 * math.pi * freq * i / sample_rate)
            value = int(sample * 32767 * volume)
            frames += struct.pack("<h", value)
        return self._build_sound(bytes(frames), sample_rate)

    def _generate_melody(self, notes: list[tuple[int, int]], volume: float, sample_rate: int = 22050) -> pygame.mixer.Sound:
        frames = bytearray()
        for freq, duration_ms in notes:
            n_samples = int(sample_rate * duration_ms / 1000)
            for i in range(n_samples):
                sample = math.sin(2 * math.pi * freq * i / sample_rate)
                value = int(sample * 32767 * volume)
                frames += struct.pack("<h", value)
        return self._build_sound(bytes(frames), sample_rate)

    def _build_sound(self, frames: bytes, sample_rate: int) -> pygame.mixer.Sound:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(frames)
        buffer.seek(0)
        return pygame.mixer.Sound(buffer=buffer.getvalue())
