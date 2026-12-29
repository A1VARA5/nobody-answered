#!/usr/bin/env python3
"""Find the new people your community ignored, from a Discord or Telegram export.

Runs on your computer, needs Python 3.9 or newer and nothing else, never goes online.
Prints no names and no message text unless you ask for names.

    python nobody_answered.py export.json [more.json or a folder]

Made by MANIFESTA. https://x.com/MAN1FE5TA   MIT licence.
"""
import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median

CREDIT = "nobody-answered by MANIFESTA: github.com/A1VARA5/nobody-answered, x.com/MAN1FE5TA"
FEW = 20  # smaller groups than this are not compared
THERE = 3  # hours, for "somebody was around"
STATUSES = ("answered", "unclear", "emoji", "silence")
TELEGRAM_START = {"create_group", "create_channel", "migrate_from_group"}
TELEGRAM_JOIN = {"join_group_by_link", "join_group_by_request", "join_group_via_community"}


class BadExport(Exception):
    pass


def clean(name):
    """Names are written by strangers. Keep them on one line, with no control codes."""
    return "".join(c if c.isprintable() else " " for c in str(name or "deleted account"))[:60]


def iso(text):
    text = re.sub(r"(\.\d{6})\d+", r"\1", text).replace("Z", "+00:00")
    when = datetime.fromisoformat(text)
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def read_discord(d):
    channel, guild = d["channel"], d.get("guild", {})
    if "Direct" in str(channel.get("type")):
        raise BadExport("this is a private chat. Export a server channel instead")
    room, messages, joins = str(channel["id"]), [], []
    for m in d["messages"]:
        a = m["author"]
        if m["type"] == "GuildMemberJoin":
            joins.append((a["id"], iso(m["timestamp"])))
        if m["type"] not in ("Default", "Reply"):
            continue
        reactors = set()
        for r in m.get("reactions") or []:
            reactors |= {u["id"] for u in r.get("users") or [] if not u.get("isBot")}
        messages.append({
            "id": m["id"], "room": room, "who": a["id"], "name": clean(a.get("name")),
            "bot": bool(a.get("isBot")), "when": iso(m["timestamp"]),
            "reply_to": (m.get("reference") or {}).get("messageId") if m["type"] == "Reply" else None,
            "mentions": {u["id"] for u in m.get("mentions") or []}, "reactors": reactors,
            "link": f"https://discord.com/channels/{guild.get('id', '@me')}/{room}/{m['id']}",
        })
    return {"app": "discord", "room": room, "thread": "Thread" in str(channel.get("type")),
            "full": not (d.get("dateRange") or {}).get("after"), "messages": messages, "joins": joins}


def read_telegram(d, bots, humans):
    if "group" not in str(d.get("type")):
        raise BadExport("this is not a group chat. Open the group, press the three dots, Export chat history, JSON")
    room, messages, joins, guessed = str(d["id"]), [], [], set()
    first_event = d["messages"][0] if d["messages"] else {}
    for m in d["messages"]:
        when = datetime.fromtimestamp(int(m["date_unixtime"]), timezone.utc)
        if m["type"] == "service":
            if m.get("action") in TELEGRAM_JOIN and m.get("actor_id"):
                joins.append((m["actor_id"], when))
            continue
        who, name = m.get("from_id"), clean(m.get("from"))
        if not who:
            continue
        # The export does not mark bots, so go by name and tell the owner who was guessed.
        looks_bot = name.lower().endswith("bot") and name.lower() not in humans
        if looks_bot and name.lower() not in bots:
            guessed.add(name)
        reactors = set()
        for r in m.get("reactions") or []:
            known = {x.get("from_id") for x in r.get("recent") or []}
            reactors |= known
            if int(r.get("count") or 0) > len(known):
                reactors.add("someone")
        reply = m.get("reply_to_message_id")
        messages.append({
            "id": str(m["id"]), "room": room, "who": who, "name": name,
            "bot": looks_bot or name.lower() in bots, "when": when,
            "reply_to": str(reply) if reply else None, "mentions": set(), "reactors": reactors,
            "link": f"https://t.me/c/{room}/{m['id']}",
        })
    return {"app": "telegram", "room": room, "thread": False,
            "full": first_event.get("action") in TELEGRAM_START,
            "messages": messages, "joins": joins, "guessed": guessed}


def load(paths):
    """Read files or folders. Returns [(path, parsed json)]."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(".json"))
        else:
            files.append(p)
    if not files:
        raise BadExport("no .json files found there")
    out = []
    for f in files:
        try:
            with open(f, encoding="utf-8-sig") as h:
                out.append((f, json.load(h)))
        except (OSError, ValueError) as e:
            raise BadExport(f"{f}: could not read it ({e})")
    return out


def parse(exports, bots, humans):
    rooms = []
    for path, d in exports:
        try:
            if isinstance(d, dict) and isinstance(d.get("chats"), dict):
                raise BadExport("this is your whole account, private chats included. Export only the one group")
            if isinstance(d, dict) and "channel" in d and "messages" in d:
                rooms.append(read_discord(d))
            elif isinstance(d, dict) and "messages" in d and "type" in d:
                rooms.append(read_telegram(d, bots, humans))
            else:
                raise BadExport("not a DiscordChatExporter or Telegram Desktop JSON export")
        except BadExport as e:
            raise BadExport(f"{path}: {e}")
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise BadExport(f"{path}: looks like an export but a field is wrong ({type(e).__name__}: {e})")
    return rooms


def judge(person, first, rooms, window, soon):
    """What happened in the hours after somebody's first message."""
    room = rooms[first["room"]]
    end = first["when"] + window
    after = [m for m in room["messages"] if first["when"] <= m["when"] <= end and m["id"] != first["id"]]
    mine = {first["id"]} | {m["id"] for m in after if m["who"] == person}
    own_thread = room["thread"] and room["messages"][0]["id"] == first["id"]
    others = [m for m in after if m["who"] != person]
    aimed = [m for m in others if m["reply_to"] in mine or person in m["mentions"] or own_thread]
    human = [m for m in aimed if not m["bot"]]
    if human:
        return "answered", human[0], False
    bot = bool(aimed)
    if any(not m["bot"] and not m["reply_to"] and not m["mentions"] and m["when"] - first["when"] <= soon for m in others):
        return "unclear", None, bot
    reacted = set().union(*(m["reactors"] for m in room["messages"] if m["id"] in mine)) - {person}
    return ("emoji" if reacted else "silence"), None, bot


def someone_there(first, room, hours):
    """Did another person talk in the same channel soon after, about anything at all?"""
    return any(not m["bot"] and m["who"] != first["who"] and timedelta(0) <= m["when"] - first["when"] <= timedelta(hours=hours)
               for m in room["messages"])


def analyse(exports, bots=(), humans=(), team=(), hours=24, soon_minutes=15, warmup_days=14, back_days=14):
    bots, humans = {b.lower() for b in bots}, {h.lower() for h in humans}
    parsed = parse(exports, bots, humans)
    seen, rooms, joined, guessed = set(), {}, {}, set()
    for r in parsed:
        room = rooms.setdefault(r["room"], {"thread": r["thread"], "messages": []})
        for m in r["messages"]:
            if (m["room"], m["id"]) not in seen:
                seen.add((m["room"], m["id"]))
                m["bot"] = (m["bot"] or m["name"].lower() in bots) and m["name"].lower() not in humans
                room["messages"].append(m)
        for who, when in r["joins"]:
            joined[who] = min(when, joined.get(who, when))
        guessed |= r.get("guessed", set())
    for room in rooms.values():
        room["messages"].sort(key=lambda m: m["when"])
    everything = sorted((m for r in rooms.values() for m in r["messages"]), key=lambda m: m["when"])
    if not everything:
        raise BadExport("there are no messages in that export")
    start, end = everything[0]["when"], everything[-1]["when"]
    full = all(r["full"] for r in parsed)

    spoke, bot_ids = {}, set()
    for m in everything:
        if m["bot"]:
            bot_ids.add(m["who"])
        elif not str(m["who"]).startswith("channel"):
            spoke.setdefault(m["who"], []).append(m)

    team = {t.lower() for t in team}
    missing = team - {m["name"].lower() for m in everything}
    if missing:
        raise BadExport(f"nobody called {', '.join(sorted(missing))} in that export, check --team")

    window, soon = timedelta(hours=hours), timedelta(minutes=soon_minutes)
    counts = Counter({k: 0 for k in STATUSES})
    counts.update(founders=0, team=0, maybe_not_new=0, too_recent=0, silence_with_bot_reply=0,
                  silence_but_someone_was_there=0, returns=0, returns_silence=0)
    counts["joined_never_spoke"] = len(set(joined) - set(spoke) - bot_ids)
    people, helpers = [], Counter()
    for who, said in spoke.items():
        first = said[0]
        if team & {m["name"].lower() for m in said}:
            counts["team"] += 1
            continue
        if full and first["when"] - start < timedelta(days=1):
            counts["founders"] += 1  # there on day one, so there was no community yet to ignore them
            continue
        proven = who in joined and joined[who] <= first["when"]
        if not full and not proven and first["when"] - start < timedelta(days=warmup_days):
            counts["maybe_not_new"] += 1
            continue
        if end - first["when"] < window:
            counts["too_recent"] += 1
            continue
        status, answer, bot = judge(who, first, rooms, window, soon)
        counts[status] += 1
        counts["silence_with_bot_reply"] += status == "silence" and bot
        if status == "silence" and someone_there(first, rooms[first["room"]], THERE):
            counts["silence_but_someone_was_there"] += 1
        if answer:
            helpers[answer["who"]] += 1
        later = [m for m in said if timedelta(days=1) < m["when"] - first["when"] <= timedelta(days=back_days)]
        if later and end - later[0]["when"] >= window:
            counts["returns"] += 1
            counts["returns_silence"] += judge(who, later[0], rooms, window, soon)[0] == "silence"
        people.append({
            "id": who, "name": first["name"], "status": status, "first_message": first["when"].isoformat(),
            "hour_utc": first["when"].astimezone(timezone.utc).hour, "link": first["link"],
            "wait_minutes": round((answer["when"] - first["when"]).total_seconds() / 60) if answer else None,
            "came_back": bool(later) if end - first["when"] >= timedelta(days=back_days) else None,
        })
    return {"from": start.isoformat(), "to": end.isoformat(), "whole_history": full, "rooms": len(rooms),
            "window_hours": hours, "soon_minutes": soon_minutes, "warmup_days": warmup_days, "back_days": back_days,
            "counts": dict(counts), "people": people, "guessed_bots": sorted(guessed),
            "top_helper_share": max(helpers.values()) / sum(helpers.values()) if helpers else None}


def pct(a, b):
    return f"{a} of {b} ({round(100 * a / b)}%)"


def waited(minutes):
    return f"{round(minutes)} min" if minutes < 90 else f"{minutes / 60:.1f} hours"


def report(r, names=False, show=20):
    c, people, out = r["counts"], r["people"], []
    add = out.append
    add(f"{r['from'][:10]} to {r['to'][:10]}, {r['rooms']} channel(s)")
    add("")
    if not people:
        add("Nobody new to judge in this export.")
    else:
        n = len(people)
        add(f"New people who said something: {n}")
        add(f"  Got a human reply:            {pct(c['answered'], n)}")
        add(f"  Can't tell:                   {pct(c['unclear'], n)}, someone spoke within {r['soon_minutes']} min but not clearly to them")
        add(f"  Got an emoji and no words:    {pct(c['emoji'], n)}")
        add(f"  Got nothing in {r['window_hours']}h:           {pct(c['silence'], n)}")
        if c["silence_with_bot_reply"]:
            add(f"    {c['silence_with_bot_reply']} of those did hear from a bot. A bot doesn't count.")
        if c["silence_but_someone_was_there"]:
            add(f"    {c['silence_but_someone_was_there']} of {c['silence']} times somebody else was talking in the same channel within {THERE} hours. People were there.")
        waits = [p["wait_minutes"] for p in people if p["wait_minutes"] is not None]
        if waits:
            add(f"  Typical wait for a reply:     {waited(median(waits))}, the longest was {waited(max(waits))}")
        if len(waits) >= FEW and r["top_helper_share"] >= 0.4:
            add(f"  One person gave {round(100 * r['top_helper_share'])}% of the first replies. When they're on holiday, so is your welcome.")
        add("")
        add(f"Posted again 1 to {r['back_days']} days later:")
        for label, group in (("answered", ("answered",)), ("ignored", ("silence",))):
            known = [p["came_back"] for p in people if p["status"] in group and p["came_back"] is not None]
            if len(known) >= FEW:
                add(f"  {label}: {pct(sum(known), len(known))}")
            else:
                add(f"  {label}: {sum(known)} of {len(known)}, too few to read anything into")
        add("  This doesn't prove replies make people stay. Chatty people get answered more anyway.")
        if c["returns"]:
            add(f"  Of the {c['returns']} who came back, {c['returns_silence']} got nothing the second time either.")
        blocks = []
        for h in range(0, 24, 6):
            g = [p for p in people if h <= p["hour_utc"] < h + 6]
            if len(g) >= FEW:
                blocks.append(f"  {h:02d}:00 to {h + 6:02d}:00  {pct(sum(p['status'] == 'silence' for p in g), len(g))}")
        if len(blocks) > 1:
            add("")
            add("Got nothing, by time of day (UTC):")
            out += blocks
        ignored = sorted((p for p in people if p["status"] == "silence"), key=lambda p: p["first_message"], reverse=True)
        if ignored:
            add("")
            add(f"The ones who got nothing, newest first ({min(show, len(ignored))} of {len(ignored)}):")
            for p in ignored[:show]:
                add(f"  {p['first_message'][:16].replace('T', ' ')}  {p['link']}" + (f"  {p['name']}" if names else ""))
    add("")
    notes = []
    if c["joined_never_spoke"]:
        notes.append(f"{c['joined_never_spoke']} joined and never said a word in these channels.")
    if c["founders"]:
        notes.append(f"{c['founders']} left out: they were there on day one, so they're founders, not new people.")
    if c["team"]:
        notes.append(f"{c['team']} left out because you said they're on the team.")
    if c["maybe_not_new"]:
        notes.append(f"{c['maybe_not_new']} left out: they first show up in the first {r['warmup_days']} days of a partial export, so they may be old members.")
    if c["too_recent"]:
        notes.append(f"{c['too_recent']} left out: they posted less than {r['window_hours']}h before the export ends.")
    if r["guessed_bots"]:
        names_ = ", ".join(r["guessed_bots"]) if names else f"{len(r['guessed_bots'])} account(s), run with --names to see them"
        notes.append(f"Telegram doesn't mark bots. Treated as bots because of the name: {names_}. Fix with --human NAME or --bot NAME.")
    if not c["team"]:
        notes.append("Mods who joined later count as new people too. Leave them out with --team NAME.")
    notes.append("New means new to the channels you exported. Deleted messages and DMs are invisible here.")
    out += notes + ["", CREDIT]
    return "\n".join(out)


def main():
    a = argparse.ArgumentParser(description="Find the new people your community ignored.")
    a.add_argument("export", nargs="+", help="JSON file(s) from DiscordChatExporter or Telegram Desktop, or a folder")
    a.add_argument("--hours", type=int, default=24, help="how long a reply may take before it counts as silence (24)")
    a.add_argument("--bot", action="append", default=[], metavar="NAME", help="treat this account as a bot")
    a.add_argument("--human", action="append", default=[], metavar="NAME", help="this account is a person, not a bot")
    a.add_argument("--team", action="append", default=[], metavar="NAME", help="a mod or staff member, never counted as new")
    a.add_argument("--names", action="store_true", help="show names, for your eyes only")
    a.add_argument("--show", type=int, default=20, help="how many ignored messages to list (20)")
    a.add_argument("--json", action="store_true", help="print the result as JSON")
    o = a.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    if o.hours < 1 or o.show < 0:
        a.error("--hours must be 1 or more and --show can't be negative")
    try:
        r = analyse(load(o.export), bots=o.bot, humans=o.human, team=o.team, hours=o.hours)
    except BadExport as e:
        print(f"Could not check it. {e}", file=sys.stderr)
        return 2
    if o.json:
        if not o.names:
            for p in r["people"]:
                del p["name"], p["id"]
            r["guessed_bots"] = len(r["guessed_bots"])
        print(json.dumps({**r, "made_by": CREDIT}, indent=2, ensure_ascii=False))
    else:
        print(report(r, o.names, o.show))
    return 0


if __name__ == "__main__":
    sys.exit(main())
