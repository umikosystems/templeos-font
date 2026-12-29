"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Pixel-art pieces for the title art, drawn in TempleOS's 16 colors.

Every sprite is a list of rows of color names (see palette.NAMES) or None for
see-through, drawn on a small grid and scaled up with hard pixel edges, the
way TempleOS draws its own sprites. Nothing here is copied from anywhere:
TempleOS ships no sword sprite, so the sword is drawn new in its style.
"""

OUTLINE = "BLUE"
POMMEL_ROWS = 6
GRIP_ROWS = 10
GUARD_ROWS = 4


def blank(w, h):
    return [[None] * w for _ in range(h)]


def outlined(grid, color=OUTLINE):
    """Add a one-pixel outline around every filled pixel (4-neighborhood)."""
    h, w = len(grid), len(grid[0])
    out = blank(w + 2, h + 2)
    for r in range(h):
        for c in range(w):
            out[r + 1][c + 1] = grid[r][c]
    res = [row[:] for row in out]
    for r in range(h + 2):
        for c in range(w + 2):
            if out[r][c] is not None:
                continue
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                rr, cc = r + dr, c + dc
                if 0 <= rr < h + 2 and 0 <= cc < w + 2 and out[rr][cc] not in (None, color):
                    res[r][c] = color
                    break
    return res


def sword(blade_len=60):
    """A long sword pointing down: pommel, wrapped grip, crossguard, blade.

    The blade is white and light gray with a light cyan fuller, the guard and
    pommel gold (yellow with brown shade) with a red gem, the grip wrapped in
    purple, and the whole thing outlined in TempleOS blue.
    """
    w = 23
    mid = w // 2
    rows = []

    def row():
        r = [None] * w
        rows.append(r)
        return r

    # Pommel: a small round knob with a cyan gem
    for half, gem in ((1, False), (2, False), (3, True), (3, True), (2, False), (1, False)):
        r = row()
        for x in range(mid - half, mid + half + 1):
            r[x] = "YELLOW" if x <= mid else "BROWN"
        if gem:
            r[mid] = "LTCYAN"
    rows[1][mid - 1] = "WHITE"  # Glint
    # Grip: two pixels wide wrap pattern over three columns
    for i in range(GRIP_ROWS):
        r = row()
        for x in range(mid - 1, mid + 2):
            r[x] = "LTPURPLE" if (x - i) % 3 == 0 else "PURPLE"
    # Crossguard: gold bar with flared ends and a red gem
    guard = [
        (11, "YELLOW"), (11, "YELLOW"), (10, "BROWN"),
    ]
    for i, (half, color) in enumerate(guard):
        r = row()
        for x in range(mid - half, mid + half + 1):
            r[x] = color
        if i == 0:
            r[mid - half] = r[mid + half] = None  # Rounded tips
            r[mid - half + 1] = "WHITE"
        if i < 2:
            r[mid] = "LTRED" if i == 0 else "RED"
    # Flared ends hang down one more row
    r = row()
    r[mid - 10] = r[mid + 10] = "BROWN"
    r[mid - 1] = r[mid] = r[mid + 1] = "BROWN"
    # Blade: three pixels each side of a cyan fuller, then a long point
    taper = 8
    for i in range(blade_len):
        r = row()
        left = right = 3
        if i >= blade_len - taper:
            left = right = (blade_len - i - 1) // 2  # 3,3,2,2,1,1,0,0
        for x in range(mid - left, mid + right + 1):
            if x == mid:
                r[x] = "LTCYAN" if i < blade_len - taper // 2 else "WHITE"
            elif x < mid:
                r[x] = "WHITE"
            else:
                r[x] = "LTGRAY"
        if i < blade_len - taper:
            r[mid - left] = "LTGRAY" if left else r[mid - left]  # Bevel edge
    return outlined(rows)


def halo(w=33, h=11, band=3.2):
    """A gold ring seen at an angle, outlined in brown, with a white glint."""
    grid = blank(w, h)
    cx, cy = (w - 1) / 2, (h - 1) / 2
    ax, ay = w / 2, h / 2
    bx, by = ax - band, ay - band * 0.55
    for r in range(h):
        for c in range(w):
            dx, dy = (c - cx) / ax, (r - cy) / ay
            ix, iy = (c - cx) / bx, (r - cy) / by
            if dx * dx + dy * dy <= 1.0 and ix * ix + iy * iy >= 1.0:
                grid[r][c] = "YELLOW"
    # Glint along the top left of the ring
    for c in range(int(w * 0.22), int(w * 0.42)):
        for r in range(h):
            if grid[r][c]:
                grid[r][c] = "WHITE"
                break
    return outlined(grid, "BROWN")


def sparkle(n=4, color="LTPURPLE", core="WHITE", fat=1.0):
    """Four-pointed twinkle star with arms n pixels long. fat > 1 gives the
    chunkier star shape of the example art."""
    size = 2 * n + 1
    grid = blank(size, size)
    for r in range(size):
        for c in range(size):
            dx, dy = abs(c - n), abs(r - n)
            if (dx == 0 and dy <= n) or (dy == 0 and dx <= n) or (dx + 1) * (dy + 1) <= (n + 1) * fat:
                grid[r][c] = color
    grid[n][n] = core
    return grid


def plus(n=2, color="YELLOW"):
    size = 2 * n + 1
    grid = blank(size, size)
    for i in range(size):
        grid[n][i] = grid[i][n] = color
    return grid


def heart(color="LTRED"):
    pattern = [
        ".##.##.",
        "#######",
        "#######",
        ".#####.",
        "..###..",
        "...#...",
    ]
    grid = [[color if ch == "#" else None for ch in line] for line in pattern]
    grid[1][1] = "WHITE"
    return grid


def cross(color="YELLOW"):
    """Small Latin cross."""
    pattern = [
        ".#.",
        "###",
        ".#.",
        ".#.",
        ".#.",
    ]
    return [[color if ch == "#" else None for ch in line] for line in pattern]


def to_image(grid, scale, colors):
    """Render a sprite grid to an RGBA Pillow image with hard pixel edges."""
    from PIL import Image

    h, w = len(grid), len(grid[0])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for r in range(h):
        for c in range(w):
            if grid[r][c] is not None:
                px[c, r] = colors[grid[r][c]] + (255,)
    return img.resize((w * scale, h * scale), Image.NEAREST)
