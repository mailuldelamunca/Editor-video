from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    size = 256
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((8, 8, 248, 248), radius=58, fill=255)

    gradient = Image.new("RGBA", (size, size))
    pixels = gradient.load()
    for y in range(size):
        amount = y / (size - 1)
        color = (
            int(34 + (25 - 34) * amount),
            int(170 + (123 - 170) * amount),
            int(151 + (147 - 151) * amount),
            255,
        )
        for x in range(size):
            pixels[x, y] = color
    base = Image.composite(gradient, base, mask)

    draw = ImageDraw.Draw(base)
    draw.line([(67, 187), (67, 73), (128, 139), (189, 73), (189, 187)],
              fill=(244, 255, 252, 255), width=20, joint="curve")
    draw.rounded_rectangle((57, 177, 77, 197), radius=9, fill=(244, 255, 252, 255))
    draw.rounded_rectangle((179, 177, 199, 197), radius=9, fill=(244, 255, 252, 255))

    Path(__file__).with_name("app.ico").parent.mkdir(parents=True, exist_ok=True)
    base.save(Path(__file__).with_name("app.ico"), format="ICO",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


if __name__ == "__main__":
    main()
