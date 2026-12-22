"""Bug creatures for the cooties story (2026-11-19): chunky Roblox-style bugs built from bevelled parts.

Styles (all face +y at yaw 0, base at z = 0, kid-sized so `scale` sets the size the same way turkeys do):
  beetle      a kid turned into a beetle: green shell, big cartoon eyes      ("beetle:#ef4444" adds a cap in that colour)
  ladybug     red shell with black dots                                       ("ladybug:sash" adds the mayor's sash)
  firefly     dark body, glowing yellow tail, flapping wings (fly it with "z")
  cootie      the small cootie bug that spreads it (green, big eyes); scale 0.3-0.5 for swarms
  queen       the Cootie Queen: crowned, angry face, purple-spotted, big wings; use scale 3.5-4.5
  dog         a friendly brown dog with floppy ears and a red collar (scale 0.8)
  monster     a person turned monster, in their colour ("monster:#d9342b[:up|:reach|:point][:granny|:mayor]")
  gatekeeper  the maze's stone giant ("gatekeeper[:reach|:wide][:red]"); use scale 3.5-4.5

Wing pivots are empties named "bugwing_L/R"; sets.prop() keyframes their flap along the prop's path.
Used through the turkey/creature system: plan beat "turkeys": [{"id": "q", "style": "queen", "scale": 4, ...}].
"""
import math

import proplib

STYLES = ("beetle", "ladybug", "firefly", "cootie", "queen", "dog", "gatekeeper", "monster", "hand", "foot")


def _eyes(k, x0, y, z, r=0.32, angry=False):
    for sx in (-1, 1):
        k.sphere(r, (sx * x0, y, z), "#ffffff", scale=(1, 0.55, 1.15), rough=0.3)
        k.sphere(r * 0.48, (sx * x0 * 0.92, y + r * 0.42, z - r * 0.15), "#111111", scale=(1, 0.5, 1), rough=0.2)
        k.sphere(r * 0.14, (sx * x0 * 0.86, y + r * 0.62, z), "#ffffff", rough=0.2)           # catch-light
        if angry:
            k.box((r * 2.2, 0.18, 0.2), (sx * x0, y + 0.05, z + r * 1.25), "#111111", rot=(0, sx * 22, 0), bevel=0.05)


def _legs(k, color, n=3, half_w=1.1, ys=(0.9, 0.0, -0.9), z=0.75, thick=0.22, reach=0.9):
    for sx in (-1, 1):
        for y in ys[:n]:
            k.box((reach, thick, thick), (sx * (half_w + reach / 2 - 0.1), y, z), color, rot=(0, sx * -20, 0), bevel=0.06)
            k.box((thick, thick, z + 0.1), (sx * (half_w + reach - 0.15), y, (z + 0.1) / 2), color, bevel=0.06)


def _antennae(k, x0, y, z, color, tip, length=1.1):
    for sx in (-1, 1):
        k.box((0.1, 0.1, length), (sx * x0, y + 0.25, z + length / 2), color, rot=(-25, sx * 20, 0), bevel=0.03)
        k.sphere(0.16, (sx * (x0 + 0.2), y + 0.55, z + length * 0.95), tip)


def _wings(k, x0, y, z, L, W, color="#dff6ff", emit=0.35, tilt=20):
    """Two wing pivots (bugwing_L / bugwing_R) at the back; each holds a translucent-looking pane + a vein."""
    import bpy
    for sx, nm in ((-1, "L"), (1, "R")):
        piv = bpy.data.objects.new("bugwing_" + nm, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent = k.root
        piv.location = (sx * x0, y, z)
        piv["side"] = sx
        w = k.sphere(1.0, (0, 0, 0), color, scale=(L / 2, W / 2, 0.05), emit=emit, rough=0.2)   # oval wing
        v = k.box((L * 0.85, 0.08, 0.07), (0, 0, 0), "#7dd3fc", bevel=0.02)                     # vein
        for o in (w, v):
            o.parent = piv
            o.location = (sx * L / 2, -W * 0.3, 0.0 if o is w else 0.05)
            o.rotation_euler = (0, 0, math.radians(sx * -tilt))


def beetle(k, cap=None, shell="#2fa84f", dots=None):
    dark = "#14532d" if not dots else "#111111"
    k.box((2.3, 3.0, 0.6), (0, -0.1, 0.75), "#1f2937", bevel=0.2)                          # belly
    k.sphere(1.45, (0, -0.25, 1.35), shell, scale=(0.95, 1.2, 0.62), rough=0.25)           # shell
    k.box((0.09, 3.2, 0.12), (0, -0.25, 2.25), dark, rot=(0, 0, 0), bevel=0.02)             # wing-case split
    if dots:
        for (x, y) in ((-0.7, 0.4), (0.7, 0.4), (-0.85, -0.7), (0.85, -0.7), (-0.4, -1.5), (0.4, -1.5), (0, 0.9)):
            k.sphere(0.28, (x, y - 0.25, 2.0 - 0.15 * abs(x)), "#111111", scale=(1, 1, 0.45), rough=0.3)
    k.box((1.5, 1.2, 1.15), (0, 1.7, 1.3), "#1f2937", bevel=0.3)                            # head
    _eyes(k, 0.42, 2.25, 1.55, r=0.3)
    k.box((0.5, 0.1, 0.12), (0, 2.32, 0.95), "#111111", bevel=0.03)                         # mouth
    _antennae(k, 0.35, 1.9, 1.85, "#111111", "#111111")
    _legs(k, "#111111", half_w=1.0, ys=(0.8, -0.1, -1.0), z=0.7)
    if cap:                                                                                 # the kid's cap
        k.box((1.3, 1.2, 0.45), (0, 1.65, 2.05), cap, bevel=0.15)
        k.box((1.2, 0.8, 0.12), (0, 2.4, 1.86), cap, bevel=0.04)


def ladybug(k, sash=False):
    beetle(k, shell="#e11d2e", dots=True)
    if sash:
        k.box((0.35, 0.12, 2.6), (0, 0.5, 1.75), "#facc15", rot=(55, 0, 90), bevel=0.04)


def firefly(k):
    k.box((1.3, 1.4, 1.1), (0, 0.4, 1.5), "#3f2a1d", bevel=0.3)                             # thorax
    k.box((1.15, 1.8, 1.0), (0, -1.1, 1.35), "#fde047", emit=3.0, bevel=0.35)               # glowing tail
    k.box((1.1, 1.0, 1.0), (0, 1.5, 1.6), "#1f2937", bevel=0.3)                             # head
    k.box((1.25, 0.5, 0.25), (0, 1.3, 2.15), "#ef4444", bevel=0.08)                         # red head shield
    _eyes(k, 0.32, 2.0, 1.65, r=0.26)
    _antennae(k, 0.25, 1.6, 2.0, "#111111", "#111111", length=1.0)
    _legs(k, "#111111", half_w=0.6, ys=(0.7, 0.2, -0.3), z=0.85, thick=0.16, reach=0.6)
    _wings(k, 0.35, 0.2, 2.1, 2.3, 1.3)


def cootie(k):
    k.sphere(1.0, (0, -0.1, 1.15), "#5fd13f", scale=(1.0, 1.2, 0.85), rough=0.4)            # round body
    for (x, y, z) in ((-0.55, -0.6, 1.7), (0.6, -0.2, 1.8), (0.0, -1.1, 1.3), (0.7, -0.9, 1.1)):
        k.sphere(0.22, (x, y, z), "#3c9a2a", scale=(1, 1, 0.5), rough=0.4)
    k.sphere(0.75, (0, 1.05, 1.4), "#7ee05a", rough=0.4)                                     # head
    _eyes(k, 0.3, 1.62, 1.55, r=0.3)
    k.box((0.45, 0.1, 0.1), (0, 1.78, 1.05), "#14532d", bevel=0.03)
    _antennae(k, 0.3, 1.05, 2.0, "#14532d", "#a3e635", length=0.9)
    _legs(k, "#14532d", half_w=0.85, ys=(0.6, -0.1, -0.8), z=0.6, thick=0.17, reach=0.7)


def queen(k):
    body, spot, dark = "#4fbf35", "#7c3aed", "#14532d"
    k.sphere(1.3, (0, -1.4, 1.5), body, scale=(1.0, 1.35, 0.8), rough=0.35)                 # abdomen
    k.box((2.1, 1.6, 1.6), (0, 0.4, 1.7), body, bevel=0.4)                                   # thorax
    for (x, y, z) in ((-0.7, -1.2, 2.3), (0.75, -1.8, 2.1), (0.1, -2.5, 1.8), (-0.9, -2.2, 1.3), (0.9, -0.7, 2.2)):
        k.sphere(0.3, (x, y, z), spot, scale=(1, 1, 0.5), rough=0.3)
    k.box((2.0, 1.7, 1.7), (0, 1.75, 2.35), "#5fd13f", bevel=0.45)                           # big head
    _eyes(k, 0.48, 2.6, 2.55, r=0.38, angry=True)
    k.box((1.0, 0.12, 0.2), (0, 2.66, 1.85), "#111111", bevel=0.04)                          # frown
    for sx in (-1, 1):                                                                       # mandibles
        k.box((0.25, 0.8, 0.25), (sx * 0.45, 2.75, 1.55), dark, rot=(0, 0, sx * 25), bevel=0.08)
    gold = "#facc15"
    k.box((1.5, 1.2, 0.3), (0, 1.75, 3.35), gold, bevel=0.08)                                # crown band
    for i, x in enumerate((-0.55, 0.0, 0.55)):
        k.cyl(0.22, 0.6, (x, 1.75 + (0.35 if i == 1 else 0.0), 3.75), gold, r2=0.02, sides=4, bevel=0.0)
        k.sphere(0.1, (x, 2.3, 3.4), ("#ef4444", "#3b82f6", "#ef4444")[i])
    _antennae(k, 0.55, 1.75, 3.3, dark, "#a3e635", length=1.3)
    _legs(k, dark, half_w=1.0, ys=(0.9, 0.0, -0.9), z=1.0, thick=0.3, reach=1.2)
    _wings(k, 0.6, -0.2, 2.6, 3.2, 1.8, color="#e9d5ff", emit=0.4, tilt=25)


def dog(k, coat="#c58a50"):
    k.box((1.3, 2.6, 1.2), (0, 0, 1.55), coat, bevel=0.3)                                  # body
    k.box((1.15, 1.1, 1.05), (0, 1.55, 2.35), coat, bevel=0.3)                             # head
    k.box((0.7, 0.7, 0.5), (0, 2.25, 2.15), "#e8c79c", bevel=0.18)                         # snout
    k.sphere(0.16, (0, 2.62, 2.3), "#111111", rough=0.3)                                   # nose
    k.box((0.4, 0.04, 0.12), (0, 2.6, 1.98), "#7f1d1d", bevel=0.03)                        # mouth
    k.box((0.3, 0.15, 0.32), (0, 2.5, 1.8), "#f472b6", bevel=0.08)                         # tongue
    for sx in (-1, 1):
        k.sphere(0.13, (sx * 0.3, 2.1, 2.6), "#111111", rough=0.2)                         # eyes
        k.sphere(0.04, (sx * 0.27, 2.21, 2.65), "#ffffff", rough=0.2)
        k.box((0.3, 0.45, 0.7), (sx * 0.62, 1.4, 2.5), "#7c4a24", rot=(0, sx * -15, 0), bevel=0.1)   # floppy ears
        for y in (0.9, -0.9):
            k.box((0.38, 0.38, 1.0), (sx * 0.4, y, 0.5), coat, bevel=0.1)                  # legs
            k.box((0.42, 0.5, 0.18), (sx * 0.4, y + 0.08, 0.09), "#e8c79c", bevel=0.06)    # paws
    k.box((0.22, 0.9, 0.22), (0, -1.6, 2.2), coat, rot=(-40, 0, 0), bevel=0.08)            # tail
    k.box((1.2, 0.2, 0.25), (0, 1.0, 2.0), "#ef4444", bevel=0.06)                          # collar


def _limb(k, p0, p1, thick, color):
    """A box running from p0 to p1."""
    d = [b - a for a, b in zip(p0, p1)]
    L = math.sqrt(sum(v * v for v in d)) or 1e-6
    rx = math.degrees(math.asin(max(-1.0, min(1.0, -d[1] / L))))
    ry = math.degrees(math.atan2(d[0], d[2]))
    mid = tuple((a + b) / 2 for a, b in zip(p0, p1))
    k.box((thick, thick, L), mid, color, rot=(rx, ry, 0), bevel=0.18)


def monster(k, color="#d9342b", pose="down", granny=False, mayor=False, stone=False, bag=False, flat=False, scared=False):
    """A kid (or grown-up) turned monster (the NOT IT story, 2026-12-22): a hulking blocky beast in the person's own
    colour, so the viewer knows who it is. Horns, angry eyes, fangs, big clawed hands; about 7 tall at scale 1.
    pose: "down" | "up" (arms raised, roaring) | "reach" (both forward) | "point" (one clawed finger stretched out
    at kid face height, ~4.4 ahead at scale 1). "granny": grey bun + glasses. "mayor": top hat, moustache, sash."""
    dark, belly, claw, horn = "#3b1020", "#ffd9a8", "#fff6e0", "#f5e6b8"
    for sx in (-1, 1):
        leg, foot = ("#9aa0a6", "#7c828a") if stone else (color, dark)                      # "stone": turning at sunset
        k.box((1.15, 1.3, 1.7), (sx * 0.8, 0.0, 1.05), leg, rough=0.9, bevel=0.3)           # legs
        k.box((1.45, 2.0, 0.55), (sx * 0.85, 0.3, 0.28), foot, rough=0.9, bevel=0.18)       # feet
    k.box((3.2, 2.1, 2.5), (0, 0.0, 3.05), color, bevel=0.6)                                # body
    k.box((2.0, 0.25, 1.7), (0, 1.03, 2.85), belly, bevel=0.1)                              # belly patch
    k.box((2.6, 2.1, 2.1), (0, 0.25, 5.3), color, bevel=0.55)                               # head
    _eyes(k, 0.55, 1.3, 5.65, r=0.5 if scared else 0.42, angry=not scared)
    if scared:                                                                              # worried brows
        for sx in (-1, 1):
            k.box((0.9, 0.16, 0.18), (sx * 0.55, 1.4, 6.35), "#111111", rot=(0, sx * -24, 0), bevel=0.05)
    k.box((1.7, 0.2, 0.75), (0, 1.32, 4.75), "#1a0508", bevel=0.12)                         # roaring mouth
    for x in (-0.6, -0.2, 0.2, 0.6):
        k.box((0.24, 0.14, 0.26), (x, 1.43, 5.0), "#ffffff", bevel=0.04)                    # top teeth
    for x in (-0.55, 0.55):
        k.box((0.26, 0.14, 0.34), (x, 1.43, 4.54), "#ffffff", bevel=0.04)                   # fangs
    for sx in (-1, 1):                                                                      # horns
        k.cyl(0.42, 1.3, (sx * 1.0, 0.1, 6.85), horn, rot=(0, sx * 25, 0), r2=0.03, sides=10, bevel=0.0)
    for i, z in enumerate((4.3, 3.4, 2.5)):                                                 # back spikes
        k.cyl(0.4, 0.9, (0, -1.3, z), dark, rot=(70, 0, 0), r2=0.02, sides=4, bevel=0.0)
    for sx in (-1, 1):
        sh = (sx * 1.75, 0.0, 4.0)
        if pose == "up":
            hand = (sx * 3.1, 0.3, 6.6)
        elif pose == "reach":
            hand = (sx * 1.5, 3.4, 3.0)
        elif pose == "point" and sx == -1:
            hand = (-0.7, 3.9, 3.0)
        else:
            hand = (sx * 2.7, 0.5, 1.9)
        _limb(k, sh, hand, 0.9, color)
        k.box((1.25, 1.25, 1.1), hand, color, bevel=0.35)                                   # fist
        if pose == "point" and sx == -1:
            _limb(k, hand, (hand[0], hand[1] + 1.0, hand[2]), 0.34, claw)                   # one long finger
        else:
            for dx in (-0.35, 0.0, 0.35):
                up = 0.75 if pose == "up" else -0.75
                k.cyl(0.14, 0.55, (hand[0] + dx, hand[1] + 0.3, hand[2] + up), claw,
                      rot=(180 if up < 0 else 0, 0, 0), r2=0.01, sides=8, bevel=0.0)        # claws
    if granny:
        k.sphere(0.75, (0, -0.2, 6.75), "#d1d5db", scale=(1.1, 1.0, 0.85))                  # bun
        for sx in (-1, 1):
            for dx, dz, w, h in ((0, 0.52, 1.0, 0.1), (0, -0.52, 1.0, 0.1), (0.5, 0, 0.1, 1.1), (-0.5, 0, 0.1, 1.1)):
                k.box((w, 0.08, h), (sx * 0.58 + dx, 1.66, 5.6 + dz), "#111111", bevel=0.02)   # glasses
    if mayor:
        k.cyl(1.05, 0.18, (0, 0.2, 6.45), "#111111", bevel=0.04)                            # top hat
        k.cyl(0.68, 1.4, (0, 0.2, 7.2), "#111111", bevel=0.06)
        k.cyl(0.71, 0.25, (0, 0.2, 6.75), "#dc2626", bevel=0.02)
        for sx in (-1, 1):
            k.box((0.8, 0.16, 0.24), (sx * 0.4, 1.45, 5.18), "#5b3a1e", rot=(0, sx * 18, 0), bevel=0.06)
        k.box((0.5, 0.14, 3.0), (0, 1.2, 3.05), "#facc15", rot=(0, 45, 0), bevel=0.04)      # gold sash
    if bag:                                                                                 # grandma's handbag
        k.box((1.5, 0.8, 1.2), (2.9, 1.0, 1.6), "#7c2d12", bevel=0.25)
        k.box((0.12, 0.12, 0.9), (2.55, 1.0, 2.5), "#451a03", rot=(0, 25, 0), bevel=0.03)
        k.box((0.12, 0.12, 0.9), (3.25, 1.0, 2.5), "#451a03", rot=(0, -25, 0), bevel=0.03)
        k.sphere(0.14, (2.9, 1.42, 1.9), "#facc15")
    if flat:                                                                                # knocked flat on its back
        import bpy
        parts = list(k.root.children)
        piv = bpy.data.objects.new("monster_flat", None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent = k.root
        piv.location = (0, 0, 1.3)
        piv.rotation_euler = (math.radians(90), 0, 0)
        for o in parts:
            o.parent = piv


def hand(k, color="#d9342b", point=False):
    """A giant hand on its arm, reaching forward (+y), centred on z = 0 (give it a "z"). About 2.6 wide at scale 1.
    point: one finger stretched out, the others curled."""
    claw = "#fff6e0" if color != "#a2a6aa" else "#b3b6b8"
    k.box((1.3, 3.4, 1.3), (0, -2.6, 0), color, bevel=0.35)                                 # forearm
    k.box((2.4, 1.7, 1.2), (0, -0.1, 0), color, bevel=0.4)                                  # palm
    for i, x in enumerate((-0.8, 0.0, 0.8)):
        long_ = (i == 1) if point else True
        L = (2.4 if point else 1.3) if long_ else 0.45
        k.box((0.62, L, 0.62), (x, 0.7 + L / 2, 0.15), color, bevel=0.2)                    # fingers
        k.box((0.34, 0.4, 0.3), (x, 0.8 + L, 0.15), claw, bevel=0.08)
    k.box((0.6, 1.0, 0.6), (-1.45, 0.3, -0.2), color, rot=(0, 0, 30), bevel=0.2)            # thumb


def foot(k, color="#d9342b"):
    """One huge monster foot and shin (stomps down with "z_keys"). About 3 wide, 6 tall at scale 1."""
    k.box((3.0, 4.0, 1.3), (0, 0.5, 0.65), color, bevel=0.45)
    k.box((2.0, 2.0, 5.0), (0, -0.5, 3.6), color, bevel=0.5)
    for x in (-1.0, 0.0, 1.0):
        k.box((0.6, 0.6, 0.5), (x, 2.6, 0.35), "#fff6e0", bevel=0.18)

def gatekeeper(k, pose="down", red=False, shut=False, mayor=False, peek=False):
    """The maze's Gatekeeper (2026-11-20): a hunched stone giant, mossy, heavy brow, glowing eyes (cyan, or red when
    it hunts), a big nose (it sniffs) and arms so long the fists hang by its ankles. Kid-sized like the other
    creatures: about 7.3 tall at scale 1, so scale 3.5-4.5 makes it 26-33 studs (the maze walls are 36).
    pose: "down" (arms hanging), "reach" (both arms straight forward, hands open), "wide" (arms out to the sides,
    wall to wall). Build variants and swap them with show/hide to change pose or eye colour."""
    import bpy
    st, st2, moss = "#a2a6aa", "#b3b6b8", "#4f9a3f"
    eye = "#ff2a2a" if red else "#5ef2ff"
    if shut:                                                           # a sleeping statue: nothing glows
        eye = "#8b8f94"
    glow = 0.0 if shut else 1.0
    dark = "#6b7075" if shut else eye                                  # cracks glow with the eyes (reads at night)
    for sx in (-1, 1):                                                                    # legs + feet
        k.box((1.2, 1.3, 2.4), (sx * 0.8, -0.1, 1.3), st, rough=0.9, bevel=0.12)
        k.box((1.5, 1.9, 0.6), (sx * 0.8, 0.15, 0.3), st2, rough=0.9, bevel=0.12)
        k.box((0.7, 0.12, 0.07), (sx * 0.8, 0.56, 1.6), dark, emit=2.5 * glow, rough=0.9, bevel=0.0)       # knee crack
    k.box((2.9, 1.5, 0.9), (0, -0.1, 2.9), st2, rough=0.9, bevel=0.15)                   # hips
    k.box((3.8, 2.1, 2.9), (0, 0.1, 4.7), st, rot=(10, 0, 0), rough=0.9, bevel=0.2)       # hunched torso
    k.box((1.6, 0.12, 0.08), (0.6, 1.2, 4.2), dark, rot=(10, 0, 20), emit=2.5 * glow, rough=0.9, bevel=0.0)    # cracks
    k.box((0.08, 0.12, 1.0), (-0.9, 1.2, 5.2), dark, rot=(10, 12, 0), emit=2.5 * glow, rough=0.9, bevel=0.0)
    for sx in (-1, 1):                                                                    # mossy shoulders
        k.box((1.5, 1.9, 0.5), (sx * 1.6, 0.0, 6.25), moss, rough=0.95, bevel=0.15)
    k.box((2.2, 2.0, 1.8), (0, 0.75, 6.8), st2, rough=0.9, bevel=0.2)                     # head
    k.box((2.4, 0.7, 0.55), (0, 1.75, 7.35), st, rough=0.9, bevel=0.12)                   # heavy brow
    for sx in (-1, 1):
        k.box((0.6, 0.12, 0.3), (sx * 0.5, 1.78, 6.95), eye, emit=9.0 * glow, rough=0.4, bevel=0.03)   # glowing eyes
    k.box((0.55, 0.7, 0.75), (0, 1.95, 6.55), st, rough=0.9, bevel=0.12)                  # big nose
    k.box((1.3, 0.12, 0.14), (0, 1.77, 6.0), "#2b2f36", rough=0.9, bevel=0.0)                  # stone mouth slit
    k.box((1.2, 1.4, 0.4), (0.2, 0.6, 7.85), moss, rough=0.95, bevel=0.12)                # moss on its head
    for sx, nm in ((-1, "L"), (1, "R")):                                                  # long arms on pivots
        piv = bpy.data.objects.new("gk_arm_" + nm, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent = k.root
        piv.location = (sx * 2.35, 0.2, 6.0)
        parts = [k.box((1.1, 1.1, 2.8), (0, 0, -1.4), st, rough=0.9, bevel=0.12),        # upper arm
                 k.box((1.2, 1.2, 2.6), (0, 0.05, -4.0), st2, rough=0.9, bevel=0.12),     # forearm
                 k.box((1.6, 1.4, 1.3), (0, 0.1, -5.9), st, rough=0.9, bevel=0.15),       # big hand
                 k.box((0.35, 0.4, 0.8), (-0.5, 0.55, -6.7), st2, rough=0.9, bevel=0.06),  # fingers
                 k.box((0.35, 0.4, 0.8), (0.0, 0.6, -6.75), st2, rough=0.9, bevel=0.06),
                 k.box((0.35, 0.4, 0.8), (0.5, 0.55, -6.7), st2, rough=0.9, bevel=0.06),
                 k.box((0.6, 0.12, 0.07), (0.1, 0.6, -2.6), dark, emit=2.5 * glow, rough=0.9, bevel=0.0)]    # elbow crack
        for o in parts:
            loc = o.location.copy()
            o.parent = piv
            o.location = loc
        if pose == "reach" or (pose == "point" and sx == -1):
            piv.rotation_euler = (math.radians(95), 0, math.radians(sx * 6))
        elif pose == "wide":
            piv.rotation_euler = (math.radians(-15), math.radians(sx * 95), 0)
        else:
            piv.rotation_euler = (math.radians(6), math.radians(sx * 6), 0)
    if peek:                                                           # one eye open a crack
        k.box((0.5, 0.14, 0.1), (0.5, 1.8, 6.95), "#ff2a2a", emit=7.0, rough=0.4, bevel=0.02)
    if mayor:                                                          # the mayor's statue: top hat + sash
        k.cyl(1.55, 0.25, (0, 0.6, 8.15), "#3f434a", rough=0.9, bevel=0.06)
        k.cyl(1.0, 1.8, (0, 0.6, 9.1), "#3f434a", rough=0.9, bevel=0.08)
        k.cyl(1.04, 0.35, (0, 0.6, 8.5), "#facc15", bevel=0.03)
        k.box((0.6, 0.15, 3.8), (0, 1.4, 4.7), "#dc2626", rot=(10, 45, 0), bevel=0.04)


def build(style_spec, loc=(0, 0, 0), yaw=0.0, scale=1.0):
    style, _, arg = str(style_spec).partition(":")
    k = proplib.Kit("bug_" + style)
    if style == "beetle":
        beetle(k, cap=arg or None)
    elif style == "ladybug":
        ladybug(k, sash=(arg == "sash"))
    elif style == "firefly":
        firefly(k)
    elif style == "cootie":
        cootie(k)
    elif style == "queen":
        queen(k)
    elif style == "dog":
        dog(k)
    elif style == "gatekeeper":                      # "gatekeeper", "gatekeeper:reach", "gatekeeper:wide:red"
        opts = arg.split(":") if arg else []
        gatekeeper(k, pose=next((o for o in opts if o in ("down", "reach", "wide", "point")), "down"),
                   red="red" in opts, shut="shut" in opts, mayor="mayor" in opts, peek="peek" in opts)
    elif style == "monster":                         # "monster:#d9342b:point:granny" (colour first)
        opts = arg.split(":") if arg else []
        monster(k, color=next((o for o in opts if o.startswith("#")), "#d9342b"),
                pose=next((o for o in opts if o in ("down", "up", "reach", "point")), "down"),
                granny="granny" in opts, mayor="mayor" in opts, stone="stone" in opts, bag="bag" in opts,
                flat="flat" in opts, scared="scared" in opts)
    elif style in ("hand", "foot"):                  # "hand:#d9342b[:point]", "foot:#d9342b"
        opts = arg.split(":") if arg else []
        col = next((o for o in opts if o.startswith("#")), "#d9342b")
        hand(k, col, "point" in opts) if style == "hand" else foot(k, col)
    else:
        raise ValueError("unknown creature style %r" % style_spec)
    k.root.location = loc
    k.root.rotation_euler = (0, 0, math.radians(yaw))
    k.root.scale = (scale, scale, scale)
    return k.root


def is_bug(style_spec):
    return str(style_spec).partition(":")[0] in STYLES
