"""Story menu and subtitle placement shared by Saturn and PlayStation."""

STORY_VALUES = (b'OFF', b'SUBTITLES', b'SPEAKER', b'SIGNS ONLY')
SUBTITLE_BOTTOM = (160, 221)                # bottom-centre of the SUBTITLES placement (lane 0; lane 1 above)
SUBTITLE_STACK = 15     # lane 1 sits on a one-line lane 0 caption (14 px); make_subs.py overlaps only one-line captions
SUBTITLE_GAP = 2        # px between letters: the black edges then leave a seam, so letters don't fuse


def lanes(lines, context='subtitles'):
    """Assign time-ordered cues to at most two lanes. Touching cues share a lane."""
    out = []
    for line in lines:
        lane = next((lane for lane in out if lane[-1][1] <= line[0]), None)
        if lane is None:
            out.append(lane := [])
        lane.append(line)
    assert len(out) <= 2, f'{context}: more than two lines at once'
    return out
