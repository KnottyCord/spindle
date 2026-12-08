"""Multi-bot routing: which bot account's player serves a command (see HELPER_TOKENS)."""

import os
import sys
from types import SimpleNamespace as NS

from helpers import ROOT, fail, ok

NAME = "Multi-bot Routing"
DESCRIPTION = "get_player picks the player in the user's voice channel, or None when a helper is free."


def run() -> bool:
    sys.path.insert(0, ROOT)
    os.environ.setdefault("CLIENT_ID", "1")
    try:
        import voicelink
    except ImportError as e:  # the Tests workflow doesn't install requirements.txt
        ok(f"Skipped, needs requirements.txt installed ({e.name})")
        return True

    def bot(player=None, in_guild=True):
        guild = NS(id=1, voice_client=player)
        return NS(get_guild=lambda gid: guild if in_guild else None)

    def ctx(channel_id):
        voice = NS(channel=NS(id=channel_id)) if channel_id else None
        return NS(guild=NS(id=1), user=NS(voice=voice))

    a, b = NS(channel=NS(id=10)), NS(channel=NS(id=20))
    cases = [
        ("no helpers, busy elsewhere -> main's player", [bot(a)], 20, a),
        ("user in a helper's channel -> helper's player", [bot(a), bot(b)], 20, b),
        ("helper free -> None, so a helper joins", [bot(a), bot()], 20, None),
        ("helper not in this server -> main's player", [bot(a), bot(in_guild=False)], 20, a),
        ("user not in voice -> main's player", [bot(a), bot(b)], None, a),
        ("nothing playing -> None", [bot(), bot()], 10, None),
    ]
    passed = True
    for name, bots, channel_id, expected in cases:
        voicelink.BOTS[:] = bots
        if voicelink.get_player(ctx(channel_id)) is not expected:
            fail(name)
            passed = False
    voicelink.BOTS.clear()
    if passed:
        ok(f"{len(cases)} routing cases")
    return passed
