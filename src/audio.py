from __future__ import annotations

import io
import math
import os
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
            "intro": pygame.mixer.Channel(4),
        }

        # Try to load original audio files
        assets_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")

        self.sounds = {}

        # Load original Pac-Man audio files if available
        audio_files = {
            "chomp": "pacman_chomp.wav",
            "death": "pacman_death.wav",
            "ghost": "pacman_eatghost.wav",
            "intro": "pacman_beginning.wav",
        }

        for key, filename in audio_files.items():
            filepath = os.path.join(assets_dir, filename)
            if os.path.exists(filepath):
                try:
                    self.sounds[key] = pygame.mixer.Sound(filepath)
                except pygame.error:
                    pass

        # Generate synthetic sounds for missing files or fallbacks
        if "chomp" not in self.sounds:
            self.sounds["wakka_a"] = self._generate_tone([420], 90, volume=0.22)
            self.sounds["wakka_b"] = self._generate_tone([520], 90, volume=0.22)
        if "power" not in self.sounds:
            self.sounds["power"] = self._generate_tone([210, 260], 420, volume=0.28)
        if "fruit" not in self.sounds:
            self.sounds["fruit"] = self._generate_tone([880], 220, volume=0.3)
        if "ghost" not in self.sounds:
            self.sounds["ghost_synth"] = self._generate_tone([1320], 200, volume=0.3)
        if "death" not in self.sounds:
            self.sounds["death_synth"] = self._generate_sweep(700, 280, 900, volume=0.35)

        # Always generate these sounds
        self.sounds["victory"] = self._generate_melody([(660, 180), (880, 180), (990, 220)], volume=0.3)
        self.sounds["siren_normal"] = self._generate_loop([320, 340], 420, volume=0.18)
        self.sounds["siren_fast"] = self._generate_loop([480, 520], 300, volume=0.18)
        self.sounds["siren_frightened"] = self._generate_loop([180], 520, volume=0.18)
    def set_muted(self, muted: bool) -> None:
        self.muted = muted
        if muted:
            self.reset()


    def play_wakka_step(self) -> None:
        if not self.enabled or self.muted:
            return
        # Use original chomp sound if available, otherwise use synthetic wakka
        if "chomp" in self.sounds:
            self.channels["wakka"].play(self.sounds["chomp"])
        else:
            key = "wakka_a" if self.wakka_toggle else "wakka_b"
            self.wakka_toggle = not self.wakka_toggle
            self.channels["wakka"].play(self.sounds[key])

    def play_power_pellet(self) -> None:
        # Disable power pellet sound - only use original audio files
        pass

    def play_ghost_eaten(self) -> None:
        if not self.enabled or self.muted:
            return
        # Use original ghost eaten sound if available, otherwise use synthetic
        sound_key = "ghost" if "ghost" in self.sounds else "ghost_synth"
        if sound_key in self.sounds:
            self.channels["effects"].play(self.sounds[sound_key])

    def play_fruit(self) -> None:
        # Disable fruit sound - only use original audio files
        pass

    def play_death(self) -> None:
        if not self.enabled or self.muted:
            return
        self.channels["wakka"].stop()
        self.stop_siren()
        # Use original death sound if available, otherwise use synthetic
        sound_key = "death" if "death" in self.sounds else "death_synth"
        if sound_key in self.sounds:
            self.channels["voice"].play(self.sounds[sound_key], fade_ms=50)

    def play_intro(self) -> None:
        if not self.enabled or self.muted:
            return
        # Play intro music if available
        if "intro" in self.sounds:
            self.channels["intro"].play(self.sounds["intro"])

    def play_victory(self) -> None:
        # Disable victory sound - only use original audio files
        if not self.enabled or self.muted:
            return
        self.channels["wakka"].stop()
        self.stop_siren()

    def update_siren(self, *, active: bool, frightened: bool, pellet_ratio: float) -> None:
        # Disable siren sounds - only use original audio files
        self.stop_siren()
        return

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
