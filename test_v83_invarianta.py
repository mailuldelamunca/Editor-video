"""
Test v8.3.0 (faza A-1) — neutralizarea tehnică: trăsăturile folosite la antrenare NU depind de culoare / expunere / curbă
tonală / grain / vignetă. Dacă pică, nu se merge mai departe (altfel modelul ar învăța „gradat = ales”).
Fără Resolve, fără Ollama, fără ffmpeg: video sintetic cu OpenCV / numpy.
Rulare (Python 3.13, cu opencv + numpy):  python test_v83_invarianta.py
"""
import sys
import numpy as np
import cv2
import analiza_referinte as ar

W, H = ar.W, ar.H
RNG_SEED = 7


def check(name, cond):
    print(f"  {'OK   ' if cond else 'ESUAT'} {name}")
    return bool(cond)


def scene_image(seed: int, w=W * 2, h=H * 2):
    """O scenă sintetică structurată (pete + linii), float 0–1, mai mare decât cadrul ca să putem „panorama”."""
    rng = np.random.RandomState(seed)
    img = np.full((h, w), rng.uniform(0.25, 0.6), np.float32)
    for _ in range(14):
        c = (int(rng.randint(0, w)), int(rng.randint(0, h)))
        cv2.circle(img, c, int(rng.randint(6, 30)), float(rng.uniform(0.05, 0.95)), -1)
    for _ in range(8):
        p, q = (int(rng.randint(0, w)), int(rng.randint(0, h))), (int(rng.randint(0, w)), int(rng.randint(0, h)))
        cv2.line(img, p, q, float(rng.uniform(0.0, 1.0)), int(rng.randint(1, 4)))
    tex = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 2.5)   # textură fină, ca într-o scenă reală
    img = img + 0.35 * tex / float(tex.std()) * 0.12
    return cv2.GaussianBlur(np.clip(img, 0, 1), (0, 0), 1.2)


def shot_frames(seed: int, n: int, dx: float = 0.4, dy: float = 0.0):
    """n cadre ale aceleiași scene, cu o derivă (dx px / cadru): „camera” se mișcă puțin."""
    img = scene_image(seed)
    out = []
    for k in range(n):
        x0 = int(round(W // 2 + dx * k))
        y0 = int(round(H // 2 + dy * k))
        x0 = max(0, min(img.shape[1] - W, x0))
        y0 = max(0, min(img.shape[0] - H, y0))
        out.append(img[y0:y0 + H, x0:x0 + W].copy())
    return out


def to_u8(f):
    return np.clip(f * 255.0 + 0.5, 0, 255).astype(np.uint8)


# transformările tehnice (monotone sau aproape): ce face o gradare / o expunere diferită
def t_ev(ev):
    return lambda f: np.clip(f * (2.0 ** ev), 0, 1)


def t_log(f):                                    # curbă log aplatizată (brut → 709 invers)
    k = 40.0
    return np.log1p(k * f) / np.log1p(k) * 0.8 + 0.1


def t_gamma(g):
    return lambda f: np.power(np.clip(f, 0, 1), g)


def t_contrast(c):
    return lambda f: np.clip((f - 0.5) * c + 0.5, 0, 1)


def t_lut(f):                                    # un LUT S-curve monoton
    return f * f * (3 - 2 * f)


def t_grain(f):
    rng = np.random.RandomState(1)
    return np.clip(f + rng.normal(0, 0.012, f.shape), 0, 1).astype(np.float32)


def t_vignette(f):
    ys, xs = np.mgrid[0:f.shape[0], 0:f.shape[1]].astype(np.float32)
    r = np.hypot((xs - f.shape[1] / 2) / (f.shape[1] / 2), (ys - f.shape[0] / 2) / (f.shape[0] / 2))
    return f * (1.0 - 0.28 * np.clip(r, 0, 1) ** 2)


def color_roundtrip(f, tint):
    """Balans de alb / saturație: se aplică pe RGB, apoi luminanța (Rec.709) — ce ajunge la analiză."""
    rgb = np.stack([f * tint[0], f * tint[1], f * tint[2]], axis=-1)
    return np.clip(0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2], 0, 1).astype(np.float32)


def main() -> int:
    ok = True
    base = shot_frames(RNG_SEED, 4)[0]
    other = shot_frames(RNG_SEED + 1, 4)[0]
    fb = ar.features(to_u8(base))
    fo = ar.features(to_u8(other))
    diff = ar.frame_similarity(fb, fo)
    ok &= check(f"două scene diferite NU seamănă (sim {diff:.2f} < 0,5)", diff < 0.5)

    print("\n1) invarianța trăsăturilor la transformări tehnice")
    transforms = {
        "expunere +2 EV (fără clipping puternic)": lambda f: t_ev(2)(f * 0.22),
        "expunere −2 EV": t_ev(-2),
        "curbă log": t_log,
        "gamma 0,6": t_gamma(0.6),
        "gamma 1,8": t_gamma(1.8),
        "contrast ×1,5": t_contrast(1.5),
        "contrast ×0,5 (aplatizat)": t_contrast(0.5),
        "LUT S-curve": t_lut,
        "balans de alb cald": lambda f: color_roundtrip(f, (1.0, 0.92, 0.75)),
        "balans de alb rece": lambda f: color_roundtrip(f, (0.8, 0.95, 1.0)),
        "saturație 150% (tentă)": lambda f: color_roundtrip(f, (1.05, 0.98, 0.9)),
        "grain": t_grain,
        "vignetă": t_vignette,
    }
    for name, fn in transforms.items():
        sims = []
        for seed in range(RNG_SEED, RNG_SEED + 5):
            f = shot_frames(seed, 1)[0]
            sims.append(ar.frame_similarity(ar.features(to_u8(f)), ar.features(to_u8(fn(f)))))
        worst = min(sims)
        ok &= check(f"{name}: similaritate minimă {worst:.2f} ≥ 0,88", worst >= 0.88)

    print("\n2) tăieturile găsite sunt aceleași pe imaginea brută și pe cea gradată")
    fps = 25.0
    shots_src = [(10, 40), (11, 60), (12, 30), (13, 50)]
    raw = []
    for seed, n in shots_src:
        raw += shot_frames(seed, n)
    expected = [0.0]
    for _, n in shots_src[:-1]:
        expected.append(expected[-1] + n / fps)
    for name, fn in (("brut (curbă log + contrast mic)", lambda f: t_contrast(0.6)(t_log(f))),
                     ("gradat (S-curve + cald + vignetă)", lambda f: t_vignette(color_roundtrip(t_lut(f), (1.0, 0.92, 0.8)))),
                     ("expus greșit −2 EV + grain", lambda f: t_grain(t_ev(-2)(f)))):
        frames = np.stack([to_u8(fn(f)) for f in raw])
        shots = ar.detect_shots(frames, fps)
        starts = [round(s["start"], 2) for s in shots]
        ok &= check(f"{name}: {len(shots)} planuri, începuturi {starts}",
                    len(shots) == len(shots_src) and all(abs(a - b) <= 1 / fps + 1e-6 for a, b in zip(starts, expected)))

    print("\n3) testul de scurgere: scorul NU se schimbă când un plan e gradat sintetic")
    # „trăsătura de gust” = vectorul din features(); un plan brut și același plan gradat trebuie să dea aceleași trăsături
    f = shot_frames(RNG_SEED + 3, 1)[0]
    a = ar.features(to_u8(t_contrast(0.5)(t_log(f))))           # brut aplatizat
    b = ar.features(to_u8(t_lut(f)))                              # gradat
    leak = ar.frame_similarity(a, b)
    ok &= check(f"brut aplatizat ≈ gradat (sim {leak:.2f} ≥ 0,88)", leak >= 0.88)
    mean_raw, mean_gr = float(to_u8(t_contrast(0.5)(t_log(f))).mean()), float(to_u8(t_lut(f)).mean())
    ok &= check(f"dar luminozitatea brută diferă (Δ {abs(mean_raw - mean_gr):.0f} > 10): trăsătura de luminozitate ar fi scurgere",
                abs(mean_raw - mean_gr) > 10)

    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
