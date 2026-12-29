"""Builds made-up-server.json. Every person and message is invented, and the right answers are known:
34 answered, 9 can't tell, 7 emoji only, 30 nothing (11 of those heard from a bot)."""
import json
import os
import random
from datetime import datetime, timedelta, timezone

rng = random.Random(7)
T0 = datetime(2026, 3, 1, tzinfo=timezone.utc)
rows, serial = [], [0]
STAFF = ["9001"] * 6 + ["9002"] * 2 + ["9003"]


def say(who, when, text, reply=None, bot=False, react=None):
    serial[0] += 1
    m = {"id": str(serial[0]), "type": "Reply" if reply else "Default", "timestamp": when.isoformat(), "content": text,
         "author": {"id": who, "name": "helperbot" if bot else "member" + who, "isBot": bot},
         "reactions": [{"emoji": {"name": "wave"}, "count": 1, "users": [{"id": react, "name": "member" + react, "isBot": False}]}] if react else [],
         "mentions": []}
    if reply:
        m["reference"] = {"messageId": reply, "channelId": "500", "guildId": "400"}
    rows.append(m)
    return m["id"]


say("9001", T0, "right, this place is open")
say("9002", T0 + timedelta(hours=1), "here")
say("9003", T0 + timedelta(hours=2), "morning")
plan = ["answered"] * 34 + ["unclear"] * 9 + ["emoji"] * 7 + ["bot"] * 11 + ["nothing"] * 19
rng.shuffle(plan)
back = {"answered": 0.35, "unclear": 0.25, "emoji": 0.25, "bot": 0.2, "nothing": 0.2}
for i, what in enumerate(plan):
    who, day = str(1000 + i), T0 + timedelta(days=1 + i)
    when = day + timedelta(hours=rng.choice([1, 3, 9, 14, 15, 19, 20]), minutes=rng.randrange(50))
    first = say(who, when, rng.choice(["hi, how do I link my account?", "hey all", "is the event still on?", "anyone from the UK here?"]),
                react=rng.choice(STAFF) if what == "emoji" else None)
    if what == "answered":
        say(rng.choice(STAFF), when + timedelta(minutes=rng.choice([3, 8, 25, 70, 200, 600])), "welcome! here's how", reply=first)
    if what == "unclear":
        say(rng.choice(STAFF), when + timedelta(minutes=rng.randrange(2, 12)), "morning")
    if what == "bot":
        say("8000", when + timedelta(seconds=2), "Welcome! Read the rules.", reply=first, bot=True)
    say(rng.choice(STAFF), when + timedelta(hours=2, minutes=rng.randrange(40)), "patch is out by the way")
    if rng.random() < back[what]:
        say(who, when + timedelta(days=rng.randrange(2, 12)), "me again")
say("9001", T0 + timedelta(days=110), "quiet week")
rows.sort(key=lambda m: m["timestamp"])
out = {"guild": {"id": "400", "name": "Made up server"}, "channel": {"id": "500", "type": "GuildTextChat", "name": "general"},
       "dateRange": {"after": None, "before": None}, "messages": rows}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "made-up-server.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1)
