"""Movie as Code: short films built in Blender from Python, directed by a person, written by an AI.

The library holds the parts every film shares: one timeline, the scene renderer, the assembly with its checks
(missing frames, flashes, hidden joins), HDR10 and SDR encoding, sound helpers and a cost-capped cloud render.
A film lives in its own folder (see films/example) and imports from here."""

__version__ = "0.1.0"
BLENDER = "5.2.5"   # the bpy release the kit is tested with (pip install bpy==5.2.5, Python 3.13)
