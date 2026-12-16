#!/usr/bin/env python3
"""ГЕНЕРАТОР ЗВУКОВ для второго сборщика (21.10.2026).

ПРИНЯТЫ пользователем: pulse_bed (ритмичная подложка), impact (удар под
титру), projector, stamp, tension — ПЕРВЫЕ их версии.

ВАЖНО: 21.10 я переписал projector, stamp и tension «качественнее» — все
три переделки отклонены («это не подходит, верни ту версию»). Слова
«второго качества» означали оценку, а не заказ на переделку. Не трогать
принятые звуки без прямой просьбы.

ОТБРАКОВАНО пользователем 21.10: три варианта печати сводки (data_type*,
ждём его образец — «как в Матрице», еле слышное), низкая подложка-дрон (drone), шорох бумаги (paper), «данные встали» (data_lock), «бип-метка» (blip),
«нарастание» (riser) и «свип плашки»
(scan_sweep) — не возвращать без прямой просьбы, функции оставлены с
приставкой _rejected только чтобы не писать их заново.

В скилле были только короткие маркеры: щелчок, динь, машинка, вжух. Не
хватало того, что и делает «кино»: подложки, нарастания перед выводом,
удара под титру, фактурных шорохов. Покупать или качать нечего — поэтому
синтезируем сами, из шума и синусов, с честной огибающей и отражениями.

Все звуки моно 48 кГц, пишутся в WAV, затем жмутся в MP3.
  python3 sfx_make.py <папка>
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np

SR = 48000


def _w(path, x, peak=0.82):
    x = np.asarray(x, np.float64)
    m = np.max(np.abs(x)) or 1.0
    x = x / m * peak
    # мягкое ограничение, чтобы не щёлкало на пиках
    x = np.tanh(x * 1.2) / math.tanh(1.2)
    data = (x * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes(data)
    return path


def _env(n, a=0.01, d=0.2, s=0.0, r=0.4):
    """Огибающая ADSR в долях длительности."""
    t = np.linspace(0, 1, n)
    e = np.zeros(n)
    ai, di = int(n * a), int(n * d)
    e[:ai] = np.linspace(0, 1, ai) if ai else 0
    e[ai:ai + di] = np.linspace(1, s if s else 0, di)
    if s:
        ri = int(n * r)
        e[ai + di:n - ri] = s
        e[n - ri:] = np.linspace(s, 0, n - (n - ri))
    return e


def _noise(n, seed=0):
    return np.random.default_rng(seed).normal(0, 1, n)


def _lp(x, cut, sr=SR):
    """Однополюсный фильтр нижних частот."""
    a = math.exp(-2 * math.pi * cut / sr)
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def _hp(x, cut, sr=SR):
    return x - _lp(x, cut, sr)


def _tail(x, amount=0.28, delay=0.035, times=6, sr=SR):
    """Короткие ранние отражения — звук перестаёт быть «сухим»."""
    y = x.copy()
    for k in range(1, times + 1):
        d = int(delay * k * sr)
        if d < len(x):
            y[d:] += x[:len(x) - d] * (amount ** k)
    return y



def soften(x, cut=3000.0, fade_in=0.010, fade_out=0.090, peak=0.52, sr=SR):
    """ОБЩЕЕ СМЯГЧЕНИЕ ВСЕХ ЗВУКОВ (user, 21.10).

    «Мне более мягкие нужны звуки, более нейтральные. Там же пенсионеры
    смотрят, они же охренеют от этих звуков». Поэтому каждый звук перед
    записью проходит одну и ту же обработку:
      · срез верха — уходит «иголка», из-за которой звук колет ухо;
      · плавный вход и выход — нет щелчка на старте и обрыва в конце;
      · мягкое ограничение и пониженный уровень: громкость ниже обычной
        примерно вдвое, чтобы звук подкладывался под голос, а не спорил
        с ним.
    """
    x = np.asarray(x, np.float64)
    x = _lp(x, cut, sr)
    n = len(x)
    ai, ro = int(sr * fade_in), int(sr * fade_out)
    if ai and ai < n:
        x[:ai] *= np.linspace(0, 1, ai) ** 0.6
    if ro and ro < n:
        x[-ro:] *= np.linspace(1, 0, ro) ** 0.8
    m = np.max(np.abs(x)) or 1.0
    x = x / m * peak
    return np.tanh(x * 1.05) / math.tanh(1.05)


# ─────────────────────────────── звуки ───────────────────────────────────
def impact(dur=1.9):
    """Удар под титру: низкий провал частоты, щелчок и хвост."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    f = 95 * np.exp(-t * 3.4) + 34
    body = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6)
    click = _hp(_noise(n, 1), 1400) * np.exp(-t * 34) * 0.22   # щелчок приглушён
    sub = np.sin(2 * math.pi * 44 * t) * np.exp(-t * 1.6) * 0.6
    return _tail(body + click + sub, 0.22, 0.045, 5)


def _riser_rejected(dur=2.6):
    """Нарастание перед выводом: шум поднимается и обрывается."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    nz = _noise(n, 2)
    cut = 300 * (1 - t / dur) + 5200 * (t / dur) ** 2
    y = np.empty(n); acc = 0.0
    for i in range(n):
        a = math.exp(-2 * math.pi * cut[i] / SR)
        acc = (1 - a) * nz[i] + a * acc
        y[i] = acc
    tone = np.sin(2 * math.pi * (120 + 420 * (t / dur) ** 2) * t) * 0.35
    env = (t / dur) ** 1.7
    env[int(n * 0.97):] *= np.linspace(1, 0, n - int(n * 0.97))
    return (y * 2.2 + tone) * env


def paper(dur=0.75):
    """Шорох бумаги: лист достали, лист положили."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    nz = _hp(_noise(n, 3), 900)
    env = np.exp(-((t - 0.18) ** 2) / 0.006) + 0.7 * np.exp(-((t - 0.42) ** 2) / 0.012)
    # треск убран: на слух он и был той самой «иголкой» (21.10)
    return _tail(nz * env * 1.1, 0.14, 0.025, 4)


def projector(dur=4.0, rate=24.0):
    """Стрёкот кинопроектора — петля под плёнку.

    ВЕРНУТА ПЕРВАЯ ВЕРСИЯ (21.10). Переписанный «качественный» вариант с
    четырьмя слоями пользователь отклонил: «это не подходит, верни ту
    версию, те нормальные». Здесь простое и работающее: тики зацепа плюс
    ровный низкий мотор, оба приглушены, дальше общий soften.
    """
    n = int(SR * dur)
    y = np.zeros(n)
    step = int(SR / rate)
    rng = np.random.default_rng(6)
    for i in range(0, n - step, step):
        ln = int(step * 0.42)
        tick = _hp(rng.normal(0, 1, ln), 700) * np.exp(-np.linspace(0, 1, ln) * 16)
        y[i:i + ln] += tick * (0.8 + 0.2 * rng.random())
    motor = _lp(_noise(n, 7), 160) * 0.5
    return _tail(y * 0.9 + motor, 0.10, 0.03, 3)


def drone(dur=20.0, root=55.0):
    """Низкая подложка: гудит и дышит, не мешает голосу."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    y = np.zeros(n)
    for k, amp in ((1, 1.0), (2, 0.42), (3, 0.22), (4.98, 0.14), (6, 0.08)):
        det = 1 + 0.0012 * math.sin(k)
        y += np.sin(2 * math.pi * root * k * det * t) * amp
    lfo = 0.75 + 0.25 * np.sin(2 * math.pi * t / 7.5)
    air = _lp(_noise(n, 8), 420) * 0.12
    y = (y / 2.0 + air) * lfo
    y[:SR] *= np.linspace(0, 1, SR)
    y[-SR:] *= np.linspace(1, 0, SR)
    return y


def pulse_bed(dur=16.0, bpm=84):
    """Ритмичная новостная подложка: пульс и тихая гармония."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    y = np.zeros(n)
    beat = int(SR * 60 / bpm)
    for i in range(0, n - beat, beat):
        ln = int(beat * 0.5)
        tt = np.linspace(0, ln / SR, ln)
        f = 70 * np.exp(-tt * 18) + 42
        y[i:i + ln] += np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-tt * 9) * 0.9
    for k, amp in ((110, 0.22), (164.8, 0.16), (220, 0.12)):
        y += np.sin(2 * math.pi * k * t) * amp * (0.6 + 0.4 * np.sin(2 * math.pi * t / 8))
    # хэты сняты: шелест на 6 кГц — первое, что режет ухо пожилому зрителю
    y = _lp(y, 1400)
    y[:SR] *= np.linspace(0, 1, SR)
    y[-SR:] *= np.linspace(1, 0, SR)
    return y


def stamp(dur=0.9):
    """Удар штампа по бумаге.

    ВЕРНУТА ПЕРВАЯ ВЕРСИЯ (21.10): вариант с замахом и отрывом отклонён
    («тоже не подходит»). Здесь один глухой удар — он и устроил.
    """
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    thud = np.sin(2 * math.pi * (180 * np.exp(-t * 14) + 60) * t) * np.exp(-t * 16)
    wood = _hp(_noise(n, 10), 700) * np.exp(-t * 26) * 0.45    # без сухого треска
    return _tail(thud + wood, 0.18, 0.025, 4)


def tension(dur=3.2):
    """Тревожный тон под ожидание.

    ВЕРНУТА ПЕРВАЯ ВЕРСИЯ (21.10). Струнный вариант с обертонами и
    смычковым входом отклонён — как и переделки проектора и штампа.
    Здесь ровный низкий тон с медленным биением, дальше общий soften.
    """
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    # биения слабые: частая «качка» громкости утомляет
    y = (np.sin(2 * math.pi * 174.6 * t) + np.sin(2 * math.pi * 175.1 * t) * 0.8
         + np.sin(2 * math.pi * 261.6 * t) * 0.32)
    env = np.clip(t / (dur * 0.7), 0, 1) ** 1.4
    env[int(n * 0.9):] *= np.linspace(1, 0, n - int(n * 0.9))
    return y * env * 0.6


# ── ЭЛЕКТРОННАЯ СВОДКА: «тр-тр-тр» под появляющийся текст ────────────────
# User, 21.10: «мягкий, электронный… когда электронная информация
# появляется, в фильмах — место, горы Кавказа, тр-тр-тр-тр». Это звук
# печати данных: серия коротких тонов с лёгким расстроем и тихим эхом.

def data_type(dur=2.4, rate=10.0, f0=760.0, seed=31):
    """МЯГКАЯ печать электронной сводки — «тр-тр-тр» под текст.

    Первая версия била по ушам (user, 21.10: «резкий, по башке режет»).
    Что изменено:
      · тон опущен с 1680 до 760 Гц — выше начинается «укол»;
      · атака не мгновенная, а 7 мс: щелчок превращается в бип;
      · затухание втрое длиннее, с мягким хвостом;
      · срезаны верхние гармоники фильтром — остаётся круглый звук;
      · частота повторов 10 в секунду вместо 15, и тон слегка гуляет,
        поэтому строка «печатается», а не трещит.
    """
    n = int(SR * dur)
    y = np.zeros(n)
    rng = np.random.default_rng(seed)
    step = int(SR / rate)
    ln = int(SR * 0.085)
    atk = int(SR * 0.007)
    for i in range(0, n - ln, step):
        f = f0 * (1 + 0.05 * (rng.random() - 0.5))
        t = np.linspace(0, ln / SR, ln)
        tone = np.sin(2 * math.pi * f * t) + 0.18 * np.sin(2 * math.pi * f * 2 * t)
        env = np.exp(-t * 26)
        env[:atk] *= np.linspace(0, 1, atk) ** 0.7      # мягкая атака
        y[i:i + ln] += tone * env * (0.8 + 0.2 * rng.random())
    y = _lp(y, 2600)                                     # снять «иголки»
    y[-int(SR * 0.2):] *= np.linspace(1, 0, int(SR * 0.2))
    return _tail(y, 0.26, 0.055, 5) * 0.75


def data_type_soft(dur=2.4, rate=8.0, f0=560.0, seed=41):
    """Ещё мягче и реже: низкий бип сдлинным хвостом, почти «капли»."""
    n = int(SR * dur)
    y = np.zeros(n)
    rng = np.random.default_rng(seed)
    step = int(SR / rate)
    ln = int(SR * 0.16)
    atk = int(SR * 0.012)
    for i in range(0, n - ln, step):
        f = f0 * (1 + 0.04 * (rng.random() - 0.5))
        t = np.linspace(0, ln / SR, ln)
        tone = np.sin(2 * math.pi * f * t) * 1.0 + 0.10 * np.sin(2 * math.pi * f * 3 * t)
        env = np.exp(-t * 13)
        env[:atk] *= np.linspace(0, 1, atk)
        y[i:i + ln] += tone * env * (0.85 + 0.15 * rng.random())
    y = _lp(y, 1900)
    y[-int(SR * 0.25):] *= np.linspace(1, 0, int(SR * 0.25))
    return _tail(y, 0.3, 0.07, 6) * 0.7


def data_type_pad(dur=2.6, rate=9.0, f0=640.0, seed=43):
    """Печать на подушке: тихий гул под рядом бипов — самый спокойный."""
    n = int(SR * dur)
    t_all = np.linspace(0, dur, n)
    pad = (np.sin(2 * math.pi * 160 * t_all) * 0.5 +
           np.sin(2 * math.pi * 240.5 * t_all) * 0.3)
    pad = _lp(pad, 700) * np.clip(np.sin(math.pi * t_all / dur) * 1.2, 0, 1) * 0.35
    y = np.zeros(n)
    rng = np.random.default_rng(seed)
    step = int(SR / rate)
    ln = int(SR * 0.11)
    atk = int(SR * 0.009)
    for i in range(0, n - ln, step):
        f = f0 * (1 + 0.03 * (rng.random() - 0.5))
        t = np.linspace(0, ln / SR, ln)
        tone = np.sin(2 * math.pi * f * t)
        env = np.exp(-t * 18)
        env[:atk] *= np.linspace(0, 1, atk)
        y[i:i + ln] += tone * env * 0.8
    y = _lp(y, 2200)
    out = y + pad
    out[-int(SR * 0.3):] *= np.linspace(1, 0, int(SR * 0.3))
    return _tail(out, 0.24, 0.06, 5) * 0.72


def data_lock(dur=1.1, seed=32):
    """Подтверждение: данные встали на место."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    a = np.sin(2 * math.pi * 1240 * t) * np.exp(-t * 26)
    b = np.sin(2 * math.pi * 1860 * t) * np.exp(-t * 18) * 0.7
    c = np.sin(2 * math.pi * 2480 * np.clip(t - 0.09, 0, None)) * \
        np.exp(-np.clip(t - 0.09, 0, None) * 12) * 0.55
    return _tail(a + b + c, 0.26, 0.05, 5)


def _scan_sweep_rejected(dur=1.4, seed=33):
    """Мягкий свип: плашка выезжает, данные подгружаются."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    f = 420 + 2600 * (t / dur) ** 1.6
    tone = np.sin(2 * math.pi * np.cumsum(f) / SR)
    nz = _hp(_noise(n, seed), 2500) * 0.25
    env = np.sin(math.pi * np.clip(t / dur, 0, 1)) ** 1.3
    return _tail((tone * 0.7 + nz) * env, 0.2, 0.03, 4)


def blip(dur=0.4, f=1480.0):
    """Одиночный мягкий бип — метка на карте, точка на схеме."""
    n = int(SR * dur)
    t = np.linspace(0, dur, n)
    y = (np.sin(2 * math.pi * f * t) + 0.3 * np.sin(2 * math.pi * f * 1.5 * t))
    return _tail(y * np.exp(-t * 22), 0.22, 0.04, 4)


SOUNDS = {
    "impact": (impact, "удар под титру и вывод"),
    # ОТКЛОНЕНО 21.10: "paper": (paper, "шорох бумаги: лоскут, досье"),
    "projector": (projector, "стрёкот проектора под плёнку"),
    # ОТКЛОНЕНО 21.10: "drone": (drone, "низкая подложка, 20 с, петля"),
    "pulse_bed": (pulse_bed, "ритмичная подложка, 16 с, петля"),
    "stamp": (stamp, "удар штампа в досье"),
    "tension": (tension, "тревожный тон, ожидание"),
    # ОТКЛОНЕНО 21.10, ждём образец: "data_type": (data_type, "тр-тр-тр: печать сводки, мягкий"),
    # ОТКЛОНЕНО 21.10, ждём образец: "data_type_soft": (data_type_soft, "печать сводки: ещё мягче и реже"),
    # ОТКЛОНЕНО 21.10, ждём образец: "data_type_pad": (data_type_pad, "печать сводки на тихой подушке"),
    # ОТКЛОНЕНО 21.10: "data_lock": (data_lock, "данные встали на место"),
    # ОТКЛОНЕНО 21.10: "blip": (blip, "одиночный бип: метка на карте"),
}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for name, (fn, what) in SOUNDS.items():
        wav = os.path.join(out, name + ".wav")
        # подложкам срез мягче: у них и так нет верха, зато есть тело
        cut = 1600.0 if name in ("drone", "pulse_bed") else 3000.0
        _w(wav, soften(fn(), cut=cut), peak=0.9)
        mp3 = os.path.join(out, name + ".mp3")
        subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-i", wav,
                        "-codec:a", "libmp3lame", "-b:a", "192k", mp3], check=True)
        os.remove(wav)
        print(f"{name:10s} — {what}", flush=True)
