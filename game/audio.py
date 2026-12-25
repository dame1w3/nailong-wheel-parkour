"""纯代码程序化音效与轻快 Chiptune 背景音乐合成器（无需外部音频文件）。"""

from __future__ import annotations

import io
import math
import struct
import wave

import pygame

SAMPLE_RATE = 22050


def _pack_wav(samples: list[float], sample_rate: int = SAMPLE_RATE) -> bytes:
    """将 [-1.0, 1.0] 浮点采样列表打包为标准 16-bit PCM WAV 字节流。"""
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
    if waveform == "triangle":
        return 2.0 / math.pi * math.asin(math.sin(phase))
    if waveform == "noise":
        # 确定性伪随机噪声，无需外部状态
        x = math.sin(phase * 12.9898) * 43758.5453
        return (x - math.floor(x)) * 2.0 - 1.0
    return math.sin(phase)


def _synth_sweep(
    duration: float,
    start_freq: float,
    end_freq: float,
    waveform: str = "triangle",
    volume: float = 0.4,
    decay: float = 1.6,
) -> list[float]:
    n = max(1, int(SAMPLE_RATE * duration))
    samples: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = start_freq + (end_freq - start_freq) * t
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.pow(1.0 - t, decay) * min(1.0, i / max(1, int(SAMPLE_RATE * 0.008)))
        samples.append(_wave_sample(phase, waveform) * env * volume)
    return samples


def _synth_notes(
    notes: list[tuple[float, float]],
    waveform: str = "square",
    volume: float = 0.32,
    harmonics: bool = True,
) -> list[float]:
    """根据 (频率Hz, 持续秒数) 列表合成一段旋律音符。"""
    samples: list[float] = []
    for freq, dur in notes:
        n = max(1, int(SAMPLE_RATE * dur))
        for i in range(n):
            t = i / n
            if freq <= 0:
                samples.append(0.0)
                continue
            env = min(1.0, i / max(1, int(SAMPLE_RATE * 0.01))) * math.pow(1.0 - t * 0.85, 1.3)
            p = 2.0 * math.pi * freq * (i / SAMPLE_RATE)
            val = _wave_sample(p, waveform)
            if harmonics:
                val = 0.72 * val + 0.28 * math.sin(p * 2.0)
            samples.append(val * env * volume)
    return samples


def generate_sfx_wavs() -> dict[str, bytes]:
    """生成游戏全部音效的 WAV 字节字典。"""
    wavs: dict[str, bytes] = {}

    # 跳跃：轻快弹性上扬
    wavs["jump"] = _pack_wav(_synth_sweep(0.16, 260.0, 620.0, "triangle", 0.45, 1.3))

    # 二段跳：双音星光弹跳
    dj = _synth_notes([(523.25, 0.06), (783.99, 0.08), (1046.5, 0.09)], "triangle", 0.4)
    wavs["double_jump"] = _pack_wav(dj)

    # 切轨：柔和嗖声
    wavs["lane_switch"] = _pack_wav(_synth_sweep(0.09, 380.0, 520.0, "sine", 0.28, 1.8))

    # 收集奶星：清脆双音叮咚
    wavs["star_pickup"] = _pack_wav(
        _synth_notes([(880.0, 0.055), (1318.5, 0.11)], "triangle", 0.38)
    )

    # 冲刺跳板：元气上升和弦
    wavs["boost"] = _pack_wav(
        _synth_notes([(440.0, 0.05), (554.37, 0.05), (659.25, 0.06), (880.0, 0.14)], "square", 0.32)
    )

    # 受伤碰撞：低沉撞击 + 滑稽下行
    hit_a = _synth_sweep(0.24, 210.0, 68.0, "square", 0.42, 1.1)
    hit_n = _synth_sweep(0.18, 140.0, 60.0, "noise", 0.28, 2.0)
    hit = [hit_a[i] + (hit_n[i] if i < len(hit_n) else 0.0) for i in range(len(hit_a))]
    wavs["hit"] = _pack_wav(hit)

    # 锤子重击地面：重金属低频冲击
    slam_a = _synth_sweep(0.26, 130.0, 38.0, "triangle", 0.48, 1.5)
    slam_n = _synth_sweep(0.20, 90.0, 35.0, "noise", 0.26, 2.2)
    slam = [slam_a[i] + (slam_n[i] if i < len(slam_n) else 0.0) for i in range(len(slam_a))]
    wavs["hammer_slam"] = _pack_wav(slam)

    # 里程碑（25m / 50m / 75m）：欢快上行四音
    wavs["milestone"] = _pack_wav(
        _synth_notes(
            [(523.25, 0.08), (659.25, 0.08), (783.99, 0.09), (1046.5, 0.22)],
            "triangle",
            0.40,
        )
    )

    # 100m 登顶胜利号角
    wavs["victory"] = _pack_wav(
        _synth_notes(
            [
                (523.25, 0.09),
                (659.25, 0.09),
                (783.99, 0.09),
                (1046.5, 0.14),
                (783.99, 0.08),
                (1046.5, 0.12),
                (1318.5, 0.14),
                (1567.98, 0.34),
            ],
            "triangle",
            0.42,
        )
    )

    # 挑战失败：温柔下行
    wavs["game_over"] = _pack_wav(
        _synth_notes(
            [(440.0, 0.14), (392.0, 0.14), (349.23, 0.15), (293.66, 0.32)],
            "triangle",
            0.35,
        )
    )

    # 菜单交互
    wavs["ui_select"] = _pack_wav(_synth_sweep(0.06, 520.0, 680.0, "sine", 0.24, 1.6))
    wavs["ui_confirm"] = _pack_wav(
        _synth_notes([(587.33, 0.06), (880.0, 0.10)], "triangle", 0.32)
    )

    return wavs


def generate_bgm_wav() -> bytes:
    """合成一段约 8 秒无缝循环的轻快元气 Chiptune 背景音乐（C大调 132 BPM）。"""
    bpm = 132.0
    step = 60.0 / bpm / 2.0  # 八分音符时长 ~0.227s
    # 32 步主旋律（单位 Hz，0 为休止）
    C5, D5, E5, F5, G5, A5, B5, C6 = (
        523.25,
        587.33,
        659.25,
        698.46,
        783.99,
        880.00,
        987.77,
        1046.50,
    )
    melody = [
        C5, E5, G5, E5, A5, G5, E5, 0,
        F5, A5, C6, A5, G5, E5, D5, 0,
        C5, E5, G5, C6, B5, A5, G5, E5,
        F5, G5, A5, G5, E5, D5, C5, 0,
    ]
    # 对应弹跳低音伴奏
    C3, D3, E3, F3, G3, A3 = 130.81, 146.83, 164.81, 174.61, 196.00, 220.00
    bass = [
        C3, 0, G3, 0, A3, 0, E3, 0,
        F3, 0, C3, 0, G3, 0, D3, 0,
        C3, 0, G3, 0, A3, 0, E3, 0,
        F3, 0, G3, 0, C3, 0, G3, 0,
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
                env = min(1.0, i / 120.0) * math.pow(1.0 - t * 0.65, 1.2)
                p = 2.0 * math.pi * m_freq * (i / SAMPLE_RATE)
                # 柔和方波 + 泛音
                lead = 0.55 * _wave_sample(p, "triangle") + 0.45 * _wave_sample(p, "square")
                val += lead * env * 0.16
            if b_freq > 0:
                env_b = min(1.0, i / 100.0) * math.pow(1.0 - t * 0.8, 1.4)
                pb = 2.0 * math.pi * b_freq * (i / SAMPLE_RATE)
                val += _wave_sample(pb, "triangle") * env_b * 0.20
            # 轻快节拍点
            if idx % 2 == 1 and i < int(SAMPLE_RATE * 0.025):
                env_h = 1.0 - i / max(1, int(SAMPLE_RATE * 0.025))
                val += _wave_sample(i * 0.9, "noise") * env_h * 0.05
            total_samples.append(val)

    return _pack_wav(total_samples)


class SoundManager:
    """音效与背景音乐管理器，在无音频硬件或 dummy 驱动下安全降级。"""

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
                self._sounds[name].set_volume(0.65)
            self._bgm_sound = pygame.mixer.Sound(file=io.BytesIO(self.bgm_wav))
            self._bgm_sound.set_volume(0.32)
            self.available = True
        except Exception:
            # 无音频设备或驱动异常时安全降级，绝不崩溃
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
