#!/usr/bin/env python3
"""Generate the Astral Age Sprint pilot video from scratch.

Everything is original and procedural: nebula skies, a chrome ring,
glowing sigils and a hooded traveller are drawn frame by frame with
Pillow, a synth-pad soundtrack is synthesised sample by sample, and
ffmpeg encodes the result as a vertical H.264 MP4 with AAC audio.
Eight five-second scenes carry the traveller from a starfield arrival
to a final portal, so the stills sheet tells the same story.
"""

import math
import os
import random
import struct
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 540, 960
FPS = 12
SECONDS = 40
FRAMES = FPS * SECONDS
HERE = os.path.dirname(os.path.abspath(__file__))
FRAME_DIR = os.path.join(HERE, "frames")

# Scene palettes: (top colour, bottom colour, nebula colour, accent)
SCENES = [
    ((8, 4, 32), (38, 10, 74), (120, 40, 180), (255, 190, 90)),
    ((4, 16, 44), (10, 60, 90), (30, 160, 200), (140, 240, 255)),
    ((26, 4, 40), (80, 16, 70), (220, 60, 140), (255, 170, 210)),
    ((6, 26, 30), (16, 70, 60), (40, 220, 170), (190, 255, 220)),
    ((30, 12, 4), (90, 40, 10), (255, 140, 50), (255, 220, 150)),
    ((10, 6, 50), (50, 20, 110), (150, 90, 255), (210, 190, 255)),
    ((4, 30, 50), (20, 90, 120), (80, 200, 255), (220, 250, 255)),
    ((16, 4, 44), (70, 14, 90), (255, 90, 200), (255, 215, 140)),
]
TITLES = [
    "ASTRAL AGE", "THE TRAVELLER", "CHROME RING", "SIGIL OF DAWN",
    "EMBER PLANET", "THE LONG STAIR", "STAR SEA", "THE PORTAL",
]


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(scene, rng):
    top, bottom, nebula, _ = SCENES[scene]
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        colour = lerp(top, bottom, y / H)
        for x in range(0, W, 4):
            for dx in range(4):
                px[x + dx, y] = colour
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for _ in range(26):
        cx, cy = rng.uniform(0, W), rng.uniform(0, H * 0.8)
        r = rng.uniform(40, 170)
        shade = tuple(int(c * rng.uniform(0.25, 0.7)) for c in nebula)
        gd.ellipse([cx - r, cy - r * 0.6, cx + r, cy + r * 0.6], fill=shade)
    glow = glow.filter(ImageFilter.GaussianBlur(38))
    img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), 0.0)
    from PIL import ImageChops
    img = ImageChops.add(img, glow)
    return img


def draw_stars(draw, stars, t, accent):
    for x, y, r, phase in stars:
        tw = 0.55 + 0.45 * math.sin(t * 2.2 + phase)
        yy = (y + t * 6) % H
        colour = tuple(int(c * tw) for c in (235, 240, 255))
        draw.ellipse([x - r, yy - r, x + r, yy + r], fill=colour)
    # a few accent stars with cross sparkle
    for x, y, r, phase in stars[::37]:
        yy = (y + t * 6) % H
        s = r * (5 + 2 * math.sin(t * 3 + phase))
        draw.line([x - s, yy, x + s, yy], fill=accent, width=1)
        draw.line([x, yy - s, x, yy + s], fill=accent, width=1)


def draw_ring(draw, cx, cy, radius, t, accent):
    # chrome ring: layered arcs with a rotating highlight
    for i, shade in enumerate((90, 150, 215, 245, 180, 110)):
        r = radius - i * 3
        grey = (shade, shade, min(255, shade + 18))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=grey, width=3)
    for k in range(3):
        a = t * 0.7 + k * 2.1
        x, y = cx + radius * math.cos(a), cy + radius * math.sin(a)
        draw.ellipse([x - 7, y - 7, x + 7, y + 7], fill=accent)
    # inner sigil: rotating polygon + spokes
    pts = []
    for k in range(7):
        a = t * 0.35 + k * 2 * math.pi / 7
        pts.append((cx + radius * 0.62 * math.cos(a),
                    cy + radius * 0.62 * math.sin(a)))
    draw.line(pts + [pts[0]], fill=accent, width=3)
    for x, y in pts:
        draw.line([cx, cy, x, y], fill=tuple(c // 2 for c in accent), width=1)
    pulse = 10 + 4 * math.sin(t * 2.6)
    draw.ellipse([cx - pulse, cy - pulse, cx + pulse, cy + pulse],
                 fill=(255, 245, 220))


def draw_traveller(draw, cx, base_y, scale, t, accent):
    bob = math.sin(t * 2.4) * 4 * scale
    top = base_y - 300 * scale + bob
    cloak = (18, 14, 38)
    rim = accent
    # cloak: a flowing triangle with a wavy hem
    hem = []
    for i in range(9):
        x = cx - 95 * scale + i * 24 * scale
        hem.append((x, base_y + math.sin(t * 3 + i) * 7 * scale))
    body = [(cx, top + 60 * scale)] + hem[::-1]
    draw.polygon(body, fill=cloak)
    draw.line(body + [body[0]], fill=rim, width=max(2, int(3 * scale)))
    # hood and shadowed face
    hr = 52 * scale
    draw.ellipse([cx - hr, top, cx + hr, top + 2.1 * hr], fill=cloak,
                 outline=rim, width=max(2, int(3 * scale)))
    draw.ellipse([cx - hr * 0.62, top + hr * 0.35,
                  cx + hr * 0.62, top + hr * 1.75], fill=(4, 3, 14))
    # glowing eyes
    ey = top + hr * 0.95
    for dx in (-0.28, 0.28):
        ex = cx + dx * hr
        draw.ellipse([ex - 5 * scale, ey - 3 * scale,
                      ex + 5 * scale, ey + 3 * scale], fill=(255, 225, 150))
    # staff with a star crystal
    sx = cx + 105 * scale
    draw.line([sx, base_y, sx - 14 * scale, top + 30 * scale],
              fill=(120, 90, 60), width=max(3, int(6 * scale)))
    gx, gy = sx - 16 * scale, top + 18 * scale
    glow_r = (16 + 5 * math.sin(t * 3.2)) * scale
    draw.ellipse([gx - glow_r, gy - glow_r, gx + glow_r, gy + glow_r],
                 fill=accent)
    draw.ellipse([gx - glow_r * 0.45, gy - glow_r * 0.45,
                  gx + glow_r * 0.45, gy + glow_r * 0.45],
                 fill=(255, 250, 235))
    # sash
    draw.line([cx - 55 * scale, top + 150 * scale,
               cx + 60 * scale, top + 205 * scale],
              fill=accent, width=max(3, int(9 * scale)))


def draw_planet(draw, cx, cy, r, scene, t):
    _, _, nebula, accent = SCENES[scene]
    for i in range(r, 0, -4):
        shade = lerp(nebula, (255, 255, 255), 0.25 * (1 - i / r))
        draw.ellipse([cx - i, cy - i, cx + i, cy + i], fill=shade)
    draw.arc([cx - r * 1.7, cy - r * 0.42, cx + r * 1.7, cy + r * 0.42],
             start=8, end=172, fill=accent, width=5)
    draw.arc([cx - r * 1.7, cy - r * 0.42, cx + r * 1.7, cy + r * 0.42],
             start=188, end=352, fill=tuple(c // 2 for c in accent), width=5)


def render_frames():
    os.makedirs(FRAME_DIR, exist_ok=True)
    rng = random.Random(1986)
    stars = [(rng.uniform(0, W), rng.uniform(0, H),
              rng.choice((1, 1, 1.6, 2.2)), rng.uniform(0, 6.28))
             for _ in range(260)]
    backgrounds = [background(s, random.Random(100 + s)) for s in range(8)]
    title_font = font(44)
    sub_font = font(21)
    for frame in range(FRAMES):
        t = frame / FPS
        scene = min(7, int(t // 5))
        local = (t % 5) / 5.0
        img = backgrounds[scene].copy()
        draw = ImageDraw.Draw(img)
        accent = SCENES[scene][3]
        draw_stars(draw, stars, t, accent)
        # ground silhouette
        draw.polygon([(0, H), (0, H - 130), (150, H - 175), (330, H - 140),
                      (W, H - 185), (W, H)], fill=(6, 4, 20))
        ring_r = 120 + 26 * math.sin(t * 0.8) + scene * 4
        draw_ring(draw, W // 2, 330, ring_r, t, accent)
        if scene in (1, 4, 6):
            draw_planet(draw, 105, 175, 52, scene, t)
        if scene == 7:  # portal swallows the ring light
            for i in range(6):
                r = ring_r * (0.25 + 0.13 * i) * (1 + 0.1 * math.sin(t * 4 - i))
                draw.ellipse([W // 2 - r, 330 - r, W // 2 + r, 330 + r],
                             outline=accent, width=2)
        scale = 0.82 + 0.22 * local if scene < 7 else 1.0
        cx = W // 2 + int(46 * math.sin(t * 0.55))
        draw_traveller(draw, cx, H - 118, scale, t, accent)
        # title card, fading by scene position
        title = TITLES[scene]
        tw = draw.textlength(title, font=title_font)
        alpha = min(1.0, local * 4, (1 - local) * 4 + 0.25)
        colour = tuple(int(c * alpha) for c in (255, 244, 214))
        draw.text(((W - tw) / 2, 58), title, font=title_font, fill=colour)
        sub = "an original star-magic pilot"
        sw = draw.textlength(sub, font=sub_font)
        draw.text(((W - sw) / 2, 116), sub, font=sub_font,
                  fill=tuple(int(c * alpha) for c in accent))
        img.save(os.path.join(FRAME_DIR, f"f{frame:04d}.png"))
    print(f"rendered {FRAMES} frames")


def synth_audio(path):
    rate = 22050
    chords = [(110.0, 164.8, 220.0, 261.6), (98.0, 146.8, 196.0, 246.9),
              (87.3, 130.8, 174.6, 220.0), (130.8, 196.0, 261.6, 329.6)]
    frames = []
    for n in range(rate * SECONDS):
        t = n / rate
        chord = chords[int(t // 5) % len(chords)]
        fade = min(1.0, t / 2.0, (SECONDS - t) / 3.0)
        value = 0.0
        for i, freq in enumerate(chord):
            swell = 0.6 + 0.4 * math.sin(t * 0.5 + i * 1.7)
            value += swell * math.sin(2 * math.pi * freq * t)
            value += 0.35 * swell * math.sin(2 * math.pi * freq * 2 * t + 0.4)
        # sparse bell notes on a pentatonic ladder
        beat = t % 2.5
        if beat < 1.2:
            note = (523.3, 587.3, 659.3, 784.0, 880.0)[int(t // 2.5) % 5]
            value += 0.8 * math.exp(-beat * 3.2) * math.sin(
                2 * math.pi * note * t)
        sample = int(max(-1.0, min(1.0, value * 0.16 * fade)) * 32767)
        frames.append(struct.pack("<h", sample))
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"".join(frames))
    print("synthesised soundtrack")


def encode():
    audio = os.path.join(HERE, "soundtrack.wav")
    synth_audio(audio)
    out = os.path.join(HERE, "video.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(FPS), "-i", os.path.join(FRAME_DIR, "f%04d.png"),
        "-i", audio,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
        "-c:a", "aac", "-b:a", "96k", "-shortest", out,
    ], check=True)
    print("wrote", out)


if __name__ == "__main__":
    render_frames()
    encode()
