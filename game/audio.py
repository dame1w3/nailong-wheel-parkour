"""v2.0 纯代码 8-bit Chiptune 音效与背景音乐合成器（无需任何外部音频文件）。"""

from __future__ import annotations

import io
import math
import struct
import wave

import pygame

SAMPLE_RATE = 22050


def _pack_wav(samples: list[float], sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        clamped = [max(-32767, min(32767, int(s * 32767.0))) for s in samples]
        wf.writeframes(struct.pack(f"<{len(clamped)}h", *clamped))
    return buf.getvalue()


def _wave_sample(phase: float, waveform: str) -> float:
    if waveform == "sine":
        return math.sin(phase)
    if waveform == "square":
        return 1.0 if math.sin(phase) >= 0.0 else -1.0
    if waveform == "pulse25":
        frac = (phase / math.tau) % 1.0
        return 1.0 if frac < 0.25 else -1.0
    if waveform == "triangle":
        return 2.0 / math.pi * math.asin(math.sin(phase))
    if waveform == "noise":
        x = math.sin(phase * 12.9898) * 43758.5453
        return (x - math.floor(x)) * 2.0 - 1.0
    return math.sin(phase)


def _synth_sweep(
    duration: float,
    start_freq: float,
    end_freq: float,
    waveform: str = "square",
    volume: float = 0.35,
    decay: float = 1.5,
) -> list[float]:
    n = max(1, int(SAMPLE_RATE * duration))
    samples: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = start_freq + (end_freq - start_freq) * t
        phase += math.tau * freq / SAMPLE_RATE
        env = math.pow(1.0 - t, decay) * min(1.0, i / max(1, int(SAMPLE_RATE * 0.006)))
        samples.append(_wave_sample(phase, waveform) * env * volume)
    return samples


def _synth_notes(
    notes: list[tuple[float, float]],
    waveform: str = "square",
    volume: float = 0.30,
    harmonics: bool = False,
) -> list[float]:
    samples: list[float] = []
    for freq, dur in notes:
        n = max(1, int(SAMPLE_RATE * dur))
        for i in range(n):
            t = i / n
            if freq <= 0:
                samples.append(0.0)
                continue
            env = min(1.0, i / max(1, int(SAMPLE_RATE * 0.008))) * math.pow(1.0 - t * 0.82, 1.25)
            p = math.tau * freq * (i / SAMPLE_RATE)
            val = _wave_sample(p, waveform)
            if harmonics:
                val = 0.7 * val + 0.3 * _wave_sample(p * 2.0, "triangle")
            samples.append(val * env * volume)
    return samples


def generate_sfx_wavs() -> dict[str, bytes]:
    """生成 v2.0 全部 8-bit 像素风格音效 WAV 字节流。"""
    wavs: dict[str, bytes] = {}

    # 跳跃 & 二段跳 & 弹簧弹射
    wavs["jump"] = _pack_wav(_synth_sweep(0.15, 240.0, 620.0, "pulse25", 0.36, 1.25))
    wavs["double_jump"] = _pack_wav(
        _synth_notes([(523.25, 0.05), (783.99, 0.06), (1046.5, 0.09)], "pulse25", 0.34)
    )
    wavs["spring_bounce"] = _pack_wav(_synth_sweep(0.24, 190.0, 920.0, "square", 0.34, 1.05))

    # 经典马里奥风格双音金币 (B5 -> E6)
    wavs["coin"] = _pack_wav(_synth_notes([(987.77, 0.055), (1318.51, 0.14)], "square", 0.30))

    # 顶撞 ? 问号砖块
    wavs["block_bump"] = _pack_wav(_synth_sweep(0.10, 260.0, 120.0, "triangle", 0.45, 1.4))

    # 满 10 金币 / 问号砖生成道具
    wavs["powerup_spawn"] = _pack_wav(
        _synth_notes(
            [(392.0, 0.045), (493.88, 0.045), (587.33, 0.045), (783.99, 0.055), (987.77, 0.11)],
            "pulse25",
            0.32,
        )
    )

    # 三大道具拾取专属音效
    wavs["powerup_speed"] = _pack_wav(
        _synth_notes(
            [(523.25, 0.045), (659.25, 0.045), (783.99, 0.045), (1046.5, 0.06), (1318.5, 0.13)],
            "square",
            0.30,
        )
    )
    wavs["powerup_heal"] = _pack_wav(
        _synth_notes(
            [(523.25, 0.07), (659.25, 0.07), (783.99, 0.08), (1046.5, 0.18)],
            "triangle",
            0.40,
            harmonics=True,
        )
    )
    wavs["powerup_shield"] = _pack_wav(
        _synth_notes(
            [(659.25, 0.06), (987.77, 0.06), (1318.5, 0.08), (1567.98, 0.14)],
            "triangle",
            0.36,
        )
    )

    # 护盾抵挡伤害清脆弹开音
    wavs["shield_block"] = _pack_wav(
        _synth_notes([(1174.66, 0.05), (880.0, 0.05), (1567.98, 0.12)], "square", 0.34)
    )

    # 受伤 / 坠落回档 / 陷阱重锤砸地
    hit_a = _synth_sweep(0.22, 220.0, 72.0, "square", 0.38, 1.1)
    hit_n = _synth_sweep(0.16, 150.0, 55.0, "noise", 0.24, 2.0)
    wavs["hit"] = _pack_wav([hit_a[i] + (hit_n[i] if i < len(hit_n) else 0.0) for i in range(len(hit_a))])
    wavs["fall_respawn"] = _pack_wav(
        _synth_notes([(392.0, 0.08), (311.13, 0.09), (261.63, 0.14)], "triangle", 0.36)
    )

    slam_a = _synth_sweep(0.24, 135.0, 40.0, "triangle", 0.45, 1.4)
    slam_n = _synth_sweep(0.18, 95.0, 36.0, "noise", 0.24, 2.1)
    wavs["hammer_slam"] = _pack_wav(
        [slam_a[i] + (slam_n[i] if i < len(slam_n) else 0.0) for i in range(len(slam_a))]
    )

    # 检查点旗帜 (25m / 50m / 75m)
    wavs["checkpoint"] = _pack_wav(
        _synth_notes(
            [(523.25, 0.07), (659.25, 0.07), (783.99, 0.07), (1046.5, 0.11), (1318.5, 0.20)],
            "pulse25",
            0.32,
        )
    )

    # 100m 马里奥旗杆登顶胜利号角
    wavs["victory"] = _pack_wav(
        _synth_notes(
            [
                (392.0, 0.08),
                (523.25, 0.08),
                (659.25, 0.08),
                (783.99, 0.08),
                (1046.5, 0.10),
                (1318.5, 0.10),
                (1567.98, 0.22),
                (1318.5, 0.12),
                (1567.98, 0.36),
            ],
            "pulse25",
            0.34,
            harmonics=True,
        )
    )

    # 挑战失败
    wavs["game_over"] = _pack_wav(
        _synth_notes(
            [(440.0, 0.14), (392.0, 0.14), (349.23, 0.16), (293.66, 0.32)],
            "triangle",
            0.34,
        )
    )

    # 菜单交互
    wavs["ui_select"] = _pack_wav(_synth_sweep(0.055, 520.0, 720.0, "square", 0.20, 1.6))
    wavs["ui_confirm"] = _pack_wav(_synth_notes([(587.33, 0.055), (880.0, 0.095)], "pulse25", 0.26))
    return wavs


def generate_bgm_wav() -> bytes:
    """合成约 7.5 秒无缝循环 8-bit 复古平台跳跃 Chiptune 背景音乐（C大调 138 BPM）。"""
    bpm = 138.0
    step = 60.0 / bpm / 2.0
    C5, D5, E5, F5, G5, A5, B5, C6 = (
        523.25, 587.33, 659.25, 698.46, 783.99, 880.00, 987.77, 1046.50
    )
    melody = [
        E5, E5, 0, E5, 0, C5, E5, 0,
        G5, 0, 0, 0, D5, 0, 0, 0,
        C5, 0, E5, G5, A5, F5, G5, 0,
        E5, C5, D5, B5, C6, 0, G5, 0,
    ]
    C3, D3, E3, F3, G3, A3 = 130.81, 146.83, 164.81, 174.61, 196.00, 220.00
    bass = [
        C3, 0, G3, 0, C3, 0, G3, 0,
        G3, 0, D3, 0, G3, 0, D3, 0,
        A3, 0, E3, 0, F3, 0, G3, 0,
        C3, 0, G3, 0, C3, 0, G3, 0,
    ]

    step_samples = int(SAMPLE_RATE * step)
    total_samples: list[float] = []
    for idx in range(len(melody)):
        m_freq = melody[idx]
        b_freq = bass[idx]
        for i in range(step_samples):
            t = i / step_samples
            val = 0.0
            if m_freq > 0:
                env = min(1.0, i / 100.0) * math.pow(1.0 - t * 0.65, 1.2)
                p = math.tau * m_freq * (i / SAMPLE_RATE)
                val += _wave_sample(p, "pulse25") * env * 0.14
            if b_freq > 0:
                env_b = min(1.0, i / 90.0) * math.pow(1.0 - t * 0.78, 1.35)
                pb = math.tau * b_freq * (i / SAMPLE_RATE)
                val += _wave_sample(pb, "triangle") * env_b * 0.18
            if idx % 2 == 1 and i < int(SAMPLE_RATE * 0.022):
                env_h = 1.0 - i / max(1, int(SAMPLE_RATE * 0.022))
                val += _wave_sample(i * 0.85, "noise") * env_h * 0.045
            total_samples.append(val)

    return _pack_wav(total_samples)


class SoundManager:
    """8-bit 音效与 BGM 管理器，在无声卡或 dummy 环境下安全静默降级。"""

    def __init__(self, enabled: bool = True) -> None:
        self.muted = False
        self.available = False
        self.sfx_wavs: dict[str, bytes] = generate_sfx_wavs()
        self.bgm_wav: bytes = generate_bgm_wav()
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._bgm_sound: pygame.mixer.Sound | None = None
        self._bgm_channel: pygame.mixer.Channel | None = None

        if enabled:
            self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            for name, raw in self.sfx_wavs.items():
                self._sounds[name] = pygame.mixer.Sound(file=io.BytesIO(raw))
                self._sounds[name].set_volume(0.62)
            self._bgm_sound = pygame.mixer.Sound(file=io.BytesIO(self.bgm_wav))
            self._bgm_sound.set_volume(0.30)
            self.available = True
        except Exception:
            self.available = False

    def start_bgm(self) -> None:
        if not self.available or self.muted or self._bgm_sound is None:
            return
        try:
            if self._bgm_channel is None or not self._bgm_channel.get_busy():
                self._bgm_channel = self._bgm_sound.play(loops=-1)
        except Exception:
            pass

    def stop_bgm(self) -> None:
        if self._bgm_channel is not None:
            try:
                self._bgm_channel.stop()
            except Exception:
                pass

    def play(self, name: str) -> None:
        if not self.available or self.muted:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted:
            self.stop_bgm()
        else:
            self.start_bgm()
        return self.muted
