"""Generate the mouse + battery app icon used by the executable."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
CANVAS_SIZE = 1024


def rounded_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=radius, fill=255
    )
    return mask


def make_icon() -> Image.Image:
    scale = CANVAS_SIZE
    icon = Image.new("RGBA", (scale, scale), (0, 0, 0, 0))

    shadow = Image.new("RGBA", icon.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle(
        (72, 86, 952, 966), radius=224, fill=(24, 44, 72, 72)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))
    icon.alpha_composite(shadow)

    background = Image.new("RGBA", icon.size, (0, 0, 0, 0))
    background_draw = ImageDraw.Draw(background)
    for y in range(72, 936):
        t = (y - 72) / 864
        color = (
            round(75 + 15 * t),
            round(145 + 25 * t),
            round(255 - 8 * t),
            255,
        )
        background_draw.line((72, y, 936, y), fill=color, width=2)
    background.putalpha(rounded_mask(864, 216).resize(icon.size))

    # The resized mask above is intentionally replaced by a precisely placed
    # mask so that the transparent margin remains visible in the .ico file.
    placed = Image.new("L", icon.size, 0)
    placed_draw = ImageDraw.Draw(placed)
    placed_draw.rounded_rectangle((72, 72, 936, 936), radius=216, fill=255)
    background.putalpha(placed)
    icon.alpha_composite(background)

    draw = ImageDraw.Draw(icon)

    # Mouse body.
    mouse_box = (228, 176, 646, 824)
    draw.rounded_rectangle(
        mouse_box,
        radius=205,
        fill=(250, 252, 255, 255),
        outline=(255, 255, 255, 255),
        width=18,
    )
    draw.line((437, 190, 437, 410), fill=(65, 126, 222, 255), width=18)
    draw.rounded_rectangle(
        (406, 264, 468, 366), radius=31, fill=(65, 126, 222, 255)
    )

    # Battery badge overlaps the lower-right of the mouse.
    badge_shadow = Image.new("RGBA", icon.size, (0, 0, 0, 0))
    badge_shadow_draw = ImageDraw.Draw(badge_shadow)
    badge_shadow_draw.rounded_rectangle(
        (485, 584, 878, 812), radius=82, fill=(17, 42, 70, 82)
    )
    badge_shadow = badge_shadow.filter(ImageFilter.GaussianBlur(20))
    icon.alpha_composite(badge_shadow)

    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle(
        (468, 562, 862, 790),
        radius=76,
        fill=(246, 250, 255, 255),
        outline=(255, 255, 255, 255),
        width=10,
    )
    draw.rounded_rectangle((846, 627, 890, 725), radius=18, fill=(246, 250, 255, 255))
    draw.rounded_rectangle((513, 612, 805, 740), radius=47, fill=(225, 232, 241, 255))
    draw.rounded_rectangle((513, 612, 742, 740), radius=47, fill=(48, 209, 88, 255))

    return icon


def make_ui_shell() -> Image.Image:
    """Render anti-aliased outer and card borders for the compact window."""

    scale = 4
    width, height = 440, 330
    shell = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(shell)
    draw.rounded_rectangle(
        (1 * scale, 1 * scale, (width - 1) * scale, (height - 1) * scale),
        radius=24 * scale,
        fill=(244, 244, 246, 255),
        outline=(202, 202, 207, 255),
        width=1 * scale,
    )
    draw.rounded_rectangle(
        (20 * scale, 46 * scale, (width - 20) * scale, (height - 18) * scale),
        radius=22 * scale,
        fill=(255, 255, 255, 255),
        outline=(226, 226, 231, 255),
        width=1 * scale,
    )
    return shell.resize((width, height), Image.Resampling.LANCZOS)


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    icon = make_icon()
    png_path = ASSETS / "mouse_battery.png"
    ico_path = ASSETS / "mouse_battery.ico"
    shell_path = ASSETS / "ui_shell.png"
    icon.resize((512, 512), Image.Resampling.LANCZOS).save(png_path)
    icon.save(
        ico_path,
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    make_ui_shell().save(shell_path)
    print(png_path)
    print(ico_path)
    print(shell_path)


if __name__ == "__main__":
    main()
