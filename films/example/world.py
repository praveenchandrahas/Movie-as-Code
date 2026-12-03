"""What both scenes share: the camera's path through the whole film, the cloud field and the light.

The camera path is one function of film time, so the two scenes cannot disagree about where the camera is: at the
join both render the same place inside the same cloud, lit the same way, and the crossfade between them is invisible.

Coordinates: metres, x to the right, y ahead, z up. The sea is at z = 0."""
import math

from film import TL

FPS_INTEGRATE = 240          # the path is integrated at 10x the frame rate


def _pitch(t):
    """Camera pitch in degrees (negative = looking down) through the film."""
    ev = TL.events
    if t < ev["dive"]:
        return -6.0
    if t < ev["core"]:                      # tip down into the cloud
        x = (t - ev["dive"]) / (ev["core"] - ev["dive"])
        return -6.0 - 42.0 * (x * x * (3 - 2 * x))
    if t < ev["level"]:                     # pull out of the dive under the cloud
        x = (t - ev["core"]) / (ev["level"] - ev["core"])
        return -48.0 + 44.0 * (x * x * (3 - 2 * x))
    return -4.0 + 2.5 * min(1.0, (t - ev["level"]) / 5.0)   # level, lifting the eye to the horizon and the sun


def _speed(t):
    """Metres per second along the view direction."""
    if t < TL.events["level"]:
        return 150.0
    return 150.0 - 60.0 * min(1.0, (t - TL.events["level"]) / 3.0)


def _integrate():
    pts, z, y = [], 0.0, 0.0
    dt = 1.0 / FPS_INTEGRATE
    n = int(TL.duration * FPS_INTEGRATE) + FPS_INTEGRATE
    for k in range(n + 1):
        t = k * dt
        pts.append((y, z))
        p = math.radians(_pitch(t))
        y += _speed(t) * math.cos(p) * dt
        z += _speed(t) * math.sin(p) * dt
    return pts


_PATH = _integrate()
_CORE = _PATH[int(round(TL.events["core"] * FPS_INTEGRATE))]
SEA_BELOW_CORE = 620.0       # the sea lies this far under the middle of the join
Z0 = SEA_BELOW_CORE - _CORE[1]   # shift so the sea is at z = 0


def position(t):
    """Camera position at film time t, as an (x, y, z) tuple."""
    k = min(max(t, 0.0), TL.duration + 0.99) * FPS_INTEGRATE
    i = int(k)
    f = k - i
    (y0, z0), (y1, z1) = _PATH[i], _PATH[i + 1]
    return (0.0, y0 + (y1 - y0) * f, Z0 + z0 + (z1 - z0) * f)


def look(t, ahead=60.0):
    """A point the camera looks at: ahead along the pitch of that moment."""
    x, y, z = position(t)
    p = math.radians(_pitch(t))
    return (x, y + ahead * math.cos(p), z + ahead * math.sin(p))


CORE = position(TL.events["core"])
CLOUD_BASE = CORE[2] - 160.0     # broken cumulus between these heights
CLOUD_TOP = CORE[2] + 260.0
SUN = dict(elev=7.0, heading=-22.0)  # low sun ahead and a little to the left


def clouds(sc, P):
    """The same cloud field in both scenes, with a cloud guaranteed around the join (CORE)."""
    return P.cumulus(sc, "cumulus", CLOUD_BASE, CLOUD_TOP, 40000, density=0.035, color=(0.95, 0.93, 0.92),
                     coverage=0.5, scale=0.0007, glow=((0.8, 0.84, 0.92), 0.004), core=(CORE, 220.0),
                     center=(0, CORE[1]))


def light(sc, P):
    """The sky and the sun (the same in both scenes)."""
    sky, bg = P.sky_model(sc, altitude=1200.0, sun_elev=SUN["elev"], sun_heading=SUN["heading"], strength=0.06,
                          sun_intensity=0.02)
    sun, li = P.sun_lamp(sc, SUN["elev"], SUN["heading"], 4.0, color=(1.0, 0.86, 0.7))
    return sky, sun
