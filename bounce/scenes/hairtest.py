"""Hair kit check: python bounce/run.py bounce/scenes/hairtest.py --fps 24 --sheet-only -> one still per check
(cloud: gh workflow run scene-test.yml -f scene=bounce/scenes/hairtest.py -f env="SET=cafeteria").

Frames: 1 bald principal, 2 one lie-hair (close), 3 three lie-hairs, 4 Jax with the mane half grown (side),
5 full mane trailing on the floor (back three-quarter), 6 full mane from the front, 7 Jax shaved bald with one
lie-hair, 8-15 the lunch lady shaving a long-haired Jax (clippers, hair clumps flying and landing).
"""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera"), os.path.join(B, "tools")]
import anim, shots as C, act as A, walk as W  # noqa
import plan_story as P  # noqa

FPS = 24
SHAVE_FRAMES = 8


def build():
    n = 7 + SHAVE_FRAMES
    S = anim.Scene("hairtest", duration=(n + 14) / FPS, set_name=os.environ.get("SET", "cafeteria"))
    k = 0

    def shot(t, who, **kw):
        C.shot(S, t, who, move="hold", **kw)

    p0 = S.actor("pr0", avatar="principal_bald", x=-14.0, y=0.0, yaw=0)
    P.hair_init(p0)
    P.chan_to(p0, "hairs", 0.0, 0.0)
    shot(k / FPS, p0, size="medium", height="chest", az=15)
    k += 1
    p1 = S.actor("pr1", avatar="principal_bald", x=-7.0, y=0.0, yaw=0)
    P.chan_to(p1, "hairs", 0.0, 1.0)
    shot(k / FPS, p1, size="close", height="chest", az=-10)
    k += 1
    p3 = S.actor("pr3", avatar="principal_bald", x=0.0, y=0.0, yaw=0)
    P.chan_to(p3, "hairs", 0.0, 3.0)
    shot(k / FPS, p3, size="close", height="chest", az=20)
    k += 1
    jm = S.actor("jaxmid", avatar="jax", x=8.0, y=-12.0, yaw=0)
    P.chan_to(jm, "mane", 0.0, 0.5)
    shot(k / FPS, jm, size="medium", height="chest", az=90)
    k += 1
    jf = S.actor("jaxfull", avatar="jax", x=16.0, y=2.0, yaw=0)
    P.chan_to(jf, "mane", 0.0, 1.0)
    shot(k / FPS, jf, size="wide", height="high", az=140)
    k += 1
    shot(k / FPS, jf, size="medium", height="chest", az=10)
    k += 1
    jb = S.actor("jaxbald", avatar="jax", x=24.0, y=0.0, yaw=0)
    P.hair_init(jb, {"lie_color": "#8a5a12"})
    P.chan_to(jb, "bald", 0.0, 1.0)
    P.chan_to(jb, "hairs", 0.0, 1.0)
    shot(k / FPS, jb, size="close", height="chest", az=0)
    k += 1
    # the shave: lunch lady with clippers over a long-haired Jax, hair clumps flying
    js = S.actor("jaxshave", avatar="jax", x=-6.0, y=-14.0, yaw=20)
    ll = S.actor("lady", avatar="lunchlady", x=-8.6, y=-13.0, yaw=-70)
    P.chan_to(js, "mane", 0.0, 1.0)
    t0, t1 = k / FPS - 0.25, (k + SHAVE_FRAMES + 12) / FPS
    P.hold_item(ll, "clippers", 0.0, t1)
    A.loop(ll, t0, t1, kind="shave")
    P.chan_to(js, "mane", t0 + 0.15, 0.0, 0.5)
    P.chan_to(js, "bald", t0 + 0.4, 1.0)
    tt = t0 + 0.05
    while tt < t1:
        hx, hy, hz = P._head_top(js, tt)
        S.effect(tt, "hair_burst", pos=(hx, hy, hz - 0.3), color=js.hair_info["color"], n=7, floor=0.0)
        tt += 0.3
    shot(k / FPS, dict(pos=(-7.3, -13.5, 0.0), size=(5.0, 3.0, 5.6)), size="medium", height="chest", az=15)
    print("jax hair colour", js.hair_info["color"])
    return S
