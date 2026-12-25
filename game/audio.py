"""v3.0 原创程序化 Rage-Synth / 8-bit 朋克陷阱风格音效与 4 首原创 BGM 合成器。"""

from __future__ import annotations

import io
import math
import struct
import wave
from functools import lru_cache

import pygame

SAMPLE_RATE = 22050

BGM_TRACKS: tuple[tuple[str, str], ...] = (
    ("crimson_saw", "Crimson Saw"),
    ("vamp_808", "Vamp 808"),
    ("hyper_punk", "Hyper Punk"),
    ("neon_synth", "Neon Synth"),
)
BGM_TRACK_NAMES: dict[str, str] = dict(BGM_TRACKS)


def _pack_wav(samples: list[float], sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        clamped = [max(-32767, min(32767, int(s * 32767.0))) for s in samples]
        wf.writeframes(struct.pack(f"<{len(clamped)}h", *clamped))
    return buf.getvalue()


def _clip(val: float, drive: float = 2.0) -> float:
    return math.tanh(val * drive)


def _saw(phase: float) -> float:
    frac = (phase / math.tau) % 1.0
    return 2.0 * frac - 1.0


def _wave_sample(phase: float, waveform: str) -> float:
    if waveform == "sine":
        return math.sin(phase)
    if waveform == "square":
        return 1.0 if math.sin(phase) >= 0.0 else -1.0
    if waveform == "pulse25":
        return 1.0 if ((phase / math.tau) % 1.0) < 0.25 else -1.0
    if waveform == "saw":
        return _saw(phase)
    if waveform == "rage_saw":
        return _clip(0.55 * _saw(phase) + 0.45 * _saw(phase * 1.008) + 0.25 * (1.0 if math.sin(phase * 0.5) >= 0 else -1.0), 1.8)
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
    drive: float = 1.0,
) -> list[float]:
    n = max(1, int(SAMPLE_RATE * duration))
    samples: list[float] = []
    phase = 0.0
    atk = max(1, int(SAMPLE_RATE * 0.005))
    for i in range(n):
        t = i / n
        freq = start_freq + (end_freq - start_freq) * t
        phase += math.tau * freq / SAMPLE_RATE
        env = math.pow(1.0 - t, decay) * min(1.0, i / atk)
        v = _wave_sample(phase, waveform)
        if drive > 1.0:
            v = _clip(v, drive)
        samples.append(v * env * volume)
    return samples


def _synth_notes(
    notes: list[tuple[float, float]],
    waveform: str = "square",
    volume: float = 0.30,
    harmonics: bool = False,
) -> list[float]:
    samples: list[float] = []
    atk = max(1, int(SAMPLE_RATE * 0.006))
    for freq, dur in notes:
        n = max(1, int(SAMPLE_RATE * dur))
        for i in range(n):
            if freq <= 0:
                samples.append(0.0)
                continue
            t = i / n
            env = min(1.0, i / atk) * math.pow(1.0 - t * 0.80, 1.2)
            p = math.tau * freq * (i / SAMPLE_RATE)
            val = _wave_sample(p, waveform)
            if harmonics:
                val = 0.65 * val + 0.35 * _wave_sample(p * 2.0, "saw")
            samples.append(val * env * volume)
    return samples


def _mix_add(*tracks: list[float]) -> list[float]:
    length = max((len(tr) for tr in tracks), default=0)
    out = [0.0] * length
    for tr in tracks:
        for i, v in enumerate(tr):
            out[i] += v
    return [max(-0.98, min(0.98, v)) for v in out]


@lru_cache(maxsize=1)
def generate_sfx_wavs() -> dict[str, bytes]:
    """生成 v3.0 全套 Rage-Synth / 8-bit 战斗与机关音效 WAV。"""
    wavs: dict[str, bytes] = {}

    # 跳跃 / 二段跳 / 弹簧
    wavs["jump"] = _pack_wav(_synth_sweep(0.14, 250.0, 680.0, "pulse25", 0.36, 1.25))
    wavs["double_jump"] = _pack_wav(
        _synth_notes([(587.33, 0.045), (880.0, 0.055), (1174.66, 0.085)], "rage_saw", 0.30)
    )
    wavs["spring_bounce"] = _pack_wav(_synth_sweep(0.24, 180.0, 960.0, "saw", 0.32, 1.05))

    # 金币与顶问号砖（明亮合成器晶闪）
    wavs["coin"] = _pack_wav(_synth_notes([(1046.5, 0.045), (1567.98, 0.12)], "pulse25", 0.28, harmonics=True))
    wavs["block_bump"] = _pack_wav(_synth_sweep(0.10, 240.0, 96.0, "triangle", 0.44, 1.3, drive=1.6))

    # 道具与武器掉落/拾取
    wavs["powerup_spawn"] = _pack_wav(
        _synth_notes([(440.0, 0.04), (554.37, 0.04), (659.25, 0.04), (880.0, 0.05), (1108.73, 0.10)], "pulse25", 0.30)
    )
    wavs["powerup_speed"] = _pack_wav(
        _synth_notes([(523.25, 0.04), (659.25, 0.04), (783.99, 0.04), (1046.5, 0.055), (1318.5, 0.12)], "rage_saw", 0.28)
    )
    wavs["powerup_heal"] = _pack_wav(
        _synth_notes([(523.25, 0.06), (659.25, 0.06), (783.99, 0.07), (1046.5, 0.16)], "triangle", 0.38, harmonics=True)
    )
    wavs["powerup_shield"] = _pack_wav(
        _synth_notes([(659.25, 0.05), (987.77, 0.05), (1318.5, 0.07), (1567.98, 0.12)], "triangle", 0.35)
    )
    wavs["shield_block"] = _pack_wav(_synth_notes([(1174.66, 0.045), (880.0, 0.045), (1567.98, 0.11)], "square", 0.34))

    # v3.0 / v3.1 战斗音效：火球、5角色专属技能、武器拔出/挥砍/各流派攻击/拾取、哥布林受击/击败/踩头
    wavs["fireball"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.14, 780.0, 210.0, "rage_saw", 0.28, 1.35),
            _synth_sweep(0.12, 420.0, 110.0, "noise", 0.18, 1.9),
        )
    )
    wavs["skill_cheese"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.13, 660.0, 320.0, "pulse25", 0.30, 1.2),
            _synth_notes([(880.0, 0.04), (1174.66, 0.05)], "triangle", 0.20),
        )
    )
    wavs["skill_bubble"] = _pack_wav(
        _synth_notes([(523.25, 0.045), (783.99, 0.045), (1046.5, 0.065)], "sine", 0.34)
    )
    wavs["skill_dragon"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.22, 420.0, 96.0, "rage_saw", 0.36, 1.15, drive=2.2),
            _synth_sweep(0.18, 280.0, 70.0, "noise", 0.24, 1.5),
        )
    )
    wavs["skill_shuriken"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.09, 1480.0, 620.0, "pulse25", 0.26, 1.6),
            _synth_sweep(0.08, 920.0, 440.0, "noise", 0.14, 2.0),
        )
    )
    wavs["skill_frost"] = _pack_wav(
        _mix_add(
            _synth_notes([(1318.5, 0.04), (1760.0, 0.05), (1567.98, 0.07)], "triangle", 0.28),
            _synth_sweep(0.14, 880.0, 340.0, "sine", 0.22, 1.4),
        )
    )
    wavs["fireball_hit"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.16, 170.0, 48.0, "sine", 0.42, 1.2, drive=2.6),
            _synth_sweep(0.14, 340.0, 90.0, "noise", 0.26, 1.8),
        )
    )
    wavs["weapon_draw"] = _pack_wav(_synth_notes([(783.99, 0.035), (1174.66, 0.045), (1567.98, 0.075)], "saw", 0.24))
    wavs["weapon_slash"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.12, 920.0, 240.0, "saw", 0.28, 1.5),
            _synth_sweep(0.10, 620.0, 180.0, "noise", 0.20, 1.7),
        )
    )
    wavs["attack_whip"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.10, 380.0, 1420.0, "saw", 0.24, 1.1),
            _synth_sweep(0.08, 1200.0, 260.0, "noise", 0.24, 2.2),
        )
    )
    wavs["attack_thrust"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.12, 1180.0, 420.0, "pulse25", 0.28, 1.4),
            _synth_sweep(0.10, 520.0, 190.0, "sine", 0.22, 1.5),
        )
    )
    wavs["attack_twin"] = _pack_wav(
        _synth_notes([(1174.66, 0.035), (1567.98, 0.045), (1318.5, 0.04)], "saw", 0.26)
    )
    wavs["attack_cleave"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.16, 620.0, 140.0, "rage_saw", 0.32, 1.35, drive=1.8),
            _synth_sweep(0.14, 380.0, 110.0, "noise", 0.22, 1.7),
        )
    )
    wavs["attack_slam"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.20, 190.0, 48.0, "sine", 0.44, 1.15, drive=2.6),
            _synth_sweep(0.14, 260.0, 75.0, "noise", 0.22, 1.8),
        )
    )
    wavs["weapon_pickup"] = _pack_wav(
        _synth_notes([(440.0, 0.05), (587.33, 0.05), (880.0, 0.06), (1174.66, 0.15)], "rage_saw", 0.30)
    )
    wavs["goblin_hit"] = _pack_wav(_synth_sweep(0.11, 280.0, 92.0, "square", 0.34, 1.4, drive=1.8))
    wavs["goblin_defeat"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.18, 150.0, 44.0, "sine", 0.40, 1.2, drive=2.5),
            _synth_notes([(523.25, 0.045), (783.99, 0.055), (1046.5, 0.10)], "pulse25", 0.26),
        )
    )
    # 踩头：失真 808 弹跳重低音 + 清脆升调
    wavs["stomp"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.16, 165.0, 52.0, "sine", 0.46, 1.15, drive=2.6),
            _synth_sweep(0.12, 320.0, 740.0, "pulse25", 0.26, 1.3),
        )
    )

    # 受伤 / 坠落 / 机关（808 重锤、碎砖、喷火、炮台）
    wavs["hit"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.22, 200.0, 58.0, "rage_saw", 0.36, 1.1),
            _synth_sweep(0.16, 160.0, 52.0, "noise", 0.24, 2.0),
        )
    )
    wavs["fall_respawn"] = _pack_wav(_synth_notes([(392.0, 0.075), (311.13, 0.085), (261.63, 0.13)], "triangle", 0.35))
    wavs["hammer_slam"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.26, 145.0, 36.0, "sine", 0.48, 1.1, drive=2.8),
            _synth_sweep(0.16, 110.0, 38.0, "noise", 0.24, 2.0),
        )
    )
    wavs["crumble"] = _pack_wav(_synth_sweep(0.15, 220.0, 75.0, "noise", 0.26, 1.5))
    wavs["flame_erupt"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.22, 320.0, 110.0, "noise", 0.28, 1.25),
            _synth_sweep(0.20, 140.0, 72.0, "saw", 0.20, 1.4),
        )
    )
    wavs["cannon_fire"] = _pack_wav(
        _mix_add(
            _synth_sweep(0.22, 160.0, 38.0, "sine", 0.46, 1.15, drive=2.8),
            _synth_sweep(0.15, 190.0, 55.0, "noise", 0.25, 1.9),
        )
    )

    # 检查点 / 过关 / 终极胜利 / 失败 / UI
    wavs["checkpoint"] = _pack_wav(
        _synth_notes([(523.25, 0.06), (659.25, 0.06), (783.99, 0.06), (1046.5, 0.10), (1318.5, 0.18)], "pulse25", 0.30)
    )
    wavs["stage_clear"] = _pack_wav(
        _synth_notes(
            [(523.25, 0.06), (659.25, 0.06), (783.99, 0.06), (1046.5, 0.09), (1318.5, 0.11), (1567.98, 0.22)],
            "rage_saw",
            0.30,
        )
    )
    wavs["victory"] = _pack_wav(
        _synth_notes(
            [
                (392.0, 0.07), (523.25, 0.07), (659.25, 0.07), (783.99, 0.07),
                (1046.5, 0.09), (1318.5, 0.09), (1567.98, 0.20), (1318.5, 0.10), (1567.98, 0.34),
            ],
            "pulse25",
            0.32,
            harmonics=True,
        )
    )
    wavs["game_over"] = _pack_wav(
        _synth_notes([(440.0, 0.13), (392.0, 0.13), (349.23, 0.15), (293.66, 0.30)], "triangle", 0.34)
    )
    wavs["ui_select"] = _pack_wav(_synth_sweep(0.05, 560.0, 780.0, "pulse25", 0.20, 1.6))
    wavs["ui_confirm"] = _pack_wav(_synth_notes([(587.33, 0.05), (987.77, 0.09)], "rage_saw", 0.24))
    return wavs


def _render_rage_track(
    *,
    bpm: float,
    lead_notes: list[float],
    bass_notes: list[float],
    chord_stabs: list[tuple[float, float]] | None = None,
    lead_wave: str = "rage_saw",
    hat_pattern: tuple[int, ...] = (1, 1, 2, 1, 1, 1, 2, 1),
    snare_steps: tuple[int, ...] = (4, 12, 20, 28),
    bass_drive: float = 2.6,
    slide_bass: bool = False,
) -> bytes:
    """原创 32 步 16 分音符 Rage-Synth / 808 朋克陷阱循环合成内核。"""
    step_dur = 60.0 / bpm / 4.0  # 16th note
    step_n = max(1, int(SAMPLE_RATE * step_dur))
    total: list[float] = []
    snare_set = set(snare_steps)
    hat_len = len(hat_pattern)

    for idx in range(len(lead_notes)):
        lf = lead_notes[idx]
        bf = bass_notes[idx % len(bass_notes)]
        next_bf = bass_notes[(idx + 1) % len(bass_notes)]
        hat_mode = hat_pattern[idx % hat_len]
        is_snare = idx in snare_set
        stab = chord_stabs[idx % len(chord_stabs)] if chord_stabs else (0.0, 0.0)

        for i in range(step_n):
            t = i / step_n
            sec = i / SAMPLE_RATE
            v = 0.0

            # 1. Rage-Synth 主奏（失谐锯齿/脉冲）
            if lf > 0.0:
                env_l = min(1.0, i / 70.0) * math.pow(1.0 - t * 0.62, 1.15)
                v += _wave_sample(math.tau * lf * sec, lead_wave) * env_l * 0.145

            # 2. 失真 808 次低音（带冲击起音与可选滑音）
            if bf > 0.0:
                cur_bf = bf + (next_bf - bf) * (t * 0.35) if (slide_bass and next_bf > 0.0 and t > 0.65) else bf
                punch = 1.0 + 1.8 * math.exp(-t * 28.0)
                env_b = min(1.0, i / 45.0) * math.pow(1.0 - t * 0.55, 1.05)
                v += _clip(math.sin(math.tau * cur_bf * punch * sec), bass_drive) * env_b * 0.24

            # 3. 未来感合成器和弦点缀
            if stab[0] > 0.0:
                env_c = min(1.0, i / 60.0) * math.pow(1.0 - t * 0.82, 1.35)
                v += 0.065 * env_c * (_saw(math.tau * stab[0] * sec) + _saw(math.tau * stab[1] * sec))

            # 4. 陷阱 Hi-Hat（支持双倍快滚 32 分音符）
            if hat_mode == 1 and i < 240:
                v += _wave_sample(i * 1.37, "noise") * (1.0 - i / 240.0) * 0.055
            elif hat_mode == 2:
                half = step_n // 2
                local = i if i < half else (i - half)
                if local < 170:
                    v += _wave_sample(local * 1.63, "noise") * (1.0 - local / 170.0) * 0.062

            # 5. 脆响陷阱军鼓 / 拍手
            if is_snare and i < 900:
                sn_env = math.pow(1.0 - i / 900.0, 1.7)
                v += (_wave_sample(i * 0.92, "noise") * 0.13 + math.sin(math.tau * 210.0 * sec) * 0.08) * sn_env

            total.append(max(-0.96, min(0.96, v)))
    return _pack_wav(total)


@lru_cache(maxsize=1)
def generate_bgm_tracks() -> dict[str, bytes]:
    """生成 4 首 100% 原创 Rage-Synth / Punk-Trap 8-bit 循环背景音乐。"""
    # 音高表（C小调 / F#小调 / D小调 / E小调 独立原创乐句）
    C2, D2, Eb2, E2, F2, Fs2, G2, Ab2, A2, Bb2, B2 = (
        65.41, 73.42, 77.78, 82.41, 87.31, 92.50, 98.00, 103.83, 110.00, 116.54, 123.47
    )
    C4, D4, Eb4, E4, F4, Fs4, G4, Ab4, A4, Bb4, B4 = (
        261.63, 293.66, 311.13, 329.63, 349.23, 369.99, 392.00, 415.30, 440.00, 466.16, 493.88
    )
    C5, D5, Eb5, E5, F5, G5 = 523.25, 587.33, 622.25, 659.25, 698.46, 783.99

    tracks: dict[str, bytes] = {}

    # 1. Crimson Saw — 失谐狂暴锯齿主音 + 过载 808 + 密集 Hi-Hat
    tracks["crimson_saw"] = _render_rage_track(
        bpm=152.0,
        lead_notes=[
            C4, 0, Eb4, G4, 0, Ab4, G4, Eb4,
            C4, C4, Eb4, 0, Bb4, Ab4, G4, 0,
            C5, 0, Bb4, G4, Ab4, 0, G4, Eb4,
            D4, Eb4, G4, Ab4, G4, 0, Eb4, 0,
        ],
        bass_notes=[
            C2, 0, 0, C2, 0, 0, Ab2, 0,
            G2, 0, 0, G2, 0, 0, Bb2, 0,
            C2, 0, C2, 0, Ab2, 0, 0, G2,
            F2, 0, 0, G2, 0, G2, 0, 0,
        ],
        lead_wave="rage_saw",
        hat_pattern=(1, 1, 2, 1, 1, 2, 1, 2),
        bass_drive=3.0,
    )

    # 2. Vamp 808 — 暗黑小调合成器琶音 + 滑音重 808
    tracks["vamp_808"] = _render_rage_track(
        bpm=144.0,
        lead_notes=[
            Fs4, A4, C5, A4, Fs4, 0, E4, Fs4,
            D4, Fs4, A4, Fs4, E4, 0, D4, 0,
            Fs4, A4, B4, A4, Fs4, E4, Fs4, A4,
            G4, Fs4, E4, D4, E4, 0, Fs4, 0,
        ],
        bass_notes=[
            Fs2, 0, 0, Fs2, 0, 0, E2, 0,
            D2, 0, 0, D2, 0, E2, 0, 0,
            Fs2, 0, Fs2, 0, B2, 0, 0, A2,
            G2, 0, 0, Fs2, 0, E2, 0, 0,
        ],
        lead_wave="pulse25",
        hat_pattern=(1, 0, 1, 2, 1, 1, 2, 1),
        bass_drive=2.8,
        slide_bass=True,
    )

    # 3. Hyper Punk — 高速高能失真像素朋克 Riff + 弹跳 808
    tracks["hyper_punk"] = _render_rage_track(
        bpm=162.0,
        lead_notes=[
            D4, D4, F4, A4, 0, G4, F4, E4,
            D4, F4, A4, C5, 0, Bb4, A4, 0,
            D5, C5, A4, G4, F4, G4, A4, 0,
            Bb4, A4, G4, F4, E4, F4, D4, 0,
        ],
        bass_notes=[
            D2, 0, D2, 0, F2, 0, A2, 0,
            Bb2, 0, Bb2, 0, A2, 0, G2, 0,
            D2, 0, D2, 0, C2, 0, Bb2, 0,
            A2, 0, G2, 0, A2, 0, D2, 0,
        ],
        lead_wave="rage_saw",
        hat_pattern=(2, 1, 1, 2, 1, 2, 1, 1),
        bass_drive=2.7,
    )

    # 4. Neon Synth — 明亮未来感和弦点刺 + 颗粒次低音律动
    tracks["neon_synth"] = _render_rage_track(
        bpm=148.0,
        lead_notes=[
            E4, 0, G4, B4, 0, E5, D5, B4,
            A4, 0, B4, G4, 0, E4, G4, 0,
            E5, 0, D5, B4, C5, 0, B4, G4,
            A4, B4, D5, E5, D5, 0, B4, 0,
        ],
        bass_notes=[
            E2, 0, 0, E2, 0, 0, G2, 0,
            A2, 0, 0, G2, 0, 0, E2, 0,
            C2, 0, 0, C2, 0, 0, D2, 0,
            E2, 0, G2, 0, B2, 0, E2, 0,
        ],
        chord_stabs=[
            (E4, B4), (0, 0), (0, 0), (G4, D5),
            (0, 0), (0, 0), (A4, E5), (0, 0),
        ],
        lead_wave="saw",
        hat_pattern=(1, 1, 1, 2, 1, 1, 2, 1),
        bass_drive=2.2,
    )
    return tracks


def generate_bgm_wav() -> bytes:
    """兼容接口：返回默认主轨 Crimson Saw 的 WAV 字节流。"""
    return generate_bgm_tracks()["crimson_saw"]


class SoundManager:
    """v3.0 多轨 Rage-Synth BGM 与音效管理器，无声卡环境安全静默降级。"""

    def __init__(self, enabled: bool = True) -> None:
        self.muted = False
        self.available = False
        self.sfx_wavs: dict[str, bytes] = generate_sfx_wavs()
        self.bgm_wavs: dict[str, bytes] = generate_bgm_tracks()
        self.bgm_wav: bytes = self.bgm_wavs["crimson_saw"]
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._bgm_sounds: dict[str, pygame.mixer.Sound] = {}
        self._bgm_channel: pygame.mixer.Channel | None = None
        self.current_bgm_id: str = BGM_TRACKS[0][0]

        if enabled:
            self._init_mixer()

    @property
    def current_bgm_name(self) -> str:
        return BGM_TRACK_NAMES.get(self.current_bgm_id, "Crimson Saw")

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            for name, raw in self.sfx_wavs.items():
                self._sounds[name] = pygame.mixer.Sound(file=io.BytesIO(raw))
                self._sounds[name].set_volume(0.62)
            for tid, raw in self.bgm_wavs.items():
                snd = pygame.mixer.Sound(file=io.BytesIO(raw))
                snd.set_volume(0.32)
                self._bgm_sounds[tid] = snd
            self.available = True
        except Exception:
            self.available = False

    def start_bgm(self, track_id: str | None = None) -> None:
        if track_id and track_id in self.bgm_wavs:
            changed = track_id != self.current_bgm_id
            self.current_bgm_id = track_id
            if changed:
                self.stop_bgm()
        if not self.available or self.muted:
            return
        snd = self._bgm_sounds.get(self.current_bgm_id)
        if snd is None:
            return
        try:
            if self._bgm_channel is None or not self._bgm_channel.get_busy():
                self._bgm_channel = snd.play(loops=-1)
        except Exception:
            pass

    def next_bgm_track(self) -> tuple[str, str]:
        ids = [t[0] for t in BGM_TRACKS]
        cur_idx = ids.index(self.current_bgm_id) if self.current_bgm_id in ids else 0
        nxt = ids[(cur_idx + 1) % len(ids)]
        self.stop_bgm()
        self.current_bgm_id = nxt
        if not self.muted:
            self.start_bgm(nxt)
        return nxt, self.current_bgm_name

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
