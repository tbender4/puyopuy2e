"""PlayStation skit and ending voice subtitles (ps1_build -> ps1_subs). Same format as subtitles_en (the
SPEAKER (x, y) in Saturn pixels, used as is: the same 224-line picture); frames on the PS1 skit counter
0x800b1328.

shortcut: skit 84 and ending 152 with Saturn's frames, to prove the hooks in BizHawk; Segment 3 (XA timing)
replaces this with all 78 entries timed on the PS1."""
from subtitles_en import SUBTITLES as _SATURN

SUBTITLES = {e: _SATURN[e] for e in (84, 152)}
