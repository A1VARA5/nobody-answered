import json, os, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "nobody_answered.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import nobody_answered as na

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def at(days=0, mins=0):
    return T0 + timedelta(days=days, minutes=mins)


class Discord:
    """Writes the same fields DiscordChatExporter writes."""

    def __init__(self, channel="100", kind="GuildTextChat", after=None):
        self.n = int(channel) * 1000
        self.d = {"guild": {"id": "1", "name": "Test"},
                  "channel": {"id": channel, "type": kind, "name": "general"},
                  "dateRange": {"after": after, "before": None}, "messages": []}

    def say(self, who, when, reply=None, bot=False, mention=(), react=(), kind=None, text="hello"):
        self.n += 1
        m = {"id": str(self.n), "type": kind or ("Reply" if reply else "Default"),
             "timestamp": when.strftime("%Y-%m-%dT%H:%M:%S.1234567+00:00"), "content": text,
             "author": {"id": who, "name": "name-" + who, "isBot": bot},
             "reactions": [{"emoji": {"name": "x"}, "count": len(react),
                            "users": [{"id": r, "name": r, "isBot": r.startswith("bot")} for r in react]}] if react else [],
             "mentions": [{"id": x, "name": x, "isBot": False} for x in mention]}
        if reply:
            m["reference"] = {"type": "Default", "messageId": reply, "channelId": self.d["channel"]["id"], "guildId": "1"}
        self.d["messages"].append(m)
        return m["id"]

    def save(self, folder, name="a.json"):
        p = os.path.join(folder, name)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.d, f)
        return p


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.dir = self._t.name
        self.addCleanup(self._t.cleanup)

    def put(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_on(self, *exports, **kw):
        paths = [e.save(self.dir, f"{i}.json") for i, e in enumerate(exports)]
        return na.analyse(na.load(paths), **kw)

    def status(self, result, who):
        return {p["id"]: p["status"] for p in result["people"]}[who]


class DiscordAnswers(Base):
    def server(self):
        d = Discord()
        d.say("old", at(0))
        return d

    def end(self, d, days=60):
        d.say("old", at(days))
        return d

    def test_reply_counts_and_the_wait_is_measured(self):
        d = self.server()
        m = d.say("new", at(20))
        d.say("old", at(20, 90), reply=m)
        r = self.run_on(self.end(d))
        self.assertEqual(self.status(r, "new"), "answered")
        self.assertEqual([p["wait_minutes"] for p in r["people"] if p["id"] == "new"], [90])

    def test_a_mention_counts(self):
        d = self.server(); d.say("new", at(20)); d.say("old", at(20, 60), mention=["new"])
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "answered")

    def test_reply_to_their_second_message_counts(self):
        d = self.server(); d.say("new", at(20)); m = d.say("new", at(20, 5)); d.say("old", at(20, 100), reply=m)
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "answered")

    def test_a_bot_reply_is_still_silence(self):
        d = self.server(); m = d.say("new", at(20)); d.say("bot1", at(20, 1), reply=m, bot=True)
        r = self.run_on(self.end(d))
        self.assertEqual(self.status(r, "new"), "silence")
        self.assertEqual(r["counts"]["silence_with_bot_reply"], 1)

    def test_replying_to_yourself_is_silence(self):
        d = self.server(); m = d.say("new", at(20)); d.say("new", at(20, 9), reply=m)
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "silence")

    def test_a_reply_after_the_window_is_late_silence(self):
        d = self.server(); m = d.say("new", at(20)); d.say("old", at(22), reply=m)
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "silence")

    def test_someone_talking_right_after_is_unclear_not_answered(self):
        d = self.server(); d.say("new", at(20)); d.say("old", at(20, 4))
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "unclear")

    def test_someone_replying_to_somebody_else_is_silence(self):
        d = self.server(); x = d.say("old", at(19)); d.say("new", at(20)); d.say("old2", at(20, 4), reply=x)
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "silence")

    def test_only_an_emoji(self):
        d = self.server(); d.say("new", at(20), react=["old"])
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "emoji")

    def test_bot_or_own_emoji_is_silence(self):
        d = self.server(); d.say("new", at(20), react=["bot1", "new"])
        self.assertEqual(self.status(self.run_on(self.end(d)), "new"), "silence")

    def test_any_human_in_their_own_thread_counts(self):
        a = self.end(self.server())
        t = Discord("200", "GuildPublicThread"); t.say("new", at(20)); t.say("old", at(20, 300))
        self.assertEqual(self.status(self.run_on(a, t), "new"), "answered")

    def test_first_message_is_found_across_channels(self):
        a = self.server(); a.say("new", at(25)); self.end(a)
        b = Discord("200"); m = b.say("new", at(20)); b.say("old", at(20, 5), reply=m)
        r = self.run_on(a, b)
        self.assertEqual(self.status(r, "new"), "answered")

    def test_system_messages_are_not_first_messages(self):
        d = self.server(); d.say("lurker", at(20), kind="GuildMemberJoin")
        r = self.run_on(self.end(d))
        self.assertNotIn("lurker", [p["id"] for p in r["people"]])
        self.assertEqual(r["counts"]["joined_never_spoke"], 1)

    def test_same_file_twice_does_not_double_anything(self):
        d = self.server(); d.say("new", at(20)); self.end(d)
        self.assertEqual(len(self.run_on(d, d)["people"]), len(self.run_on(d)["people"]))


class WhoIsNew(Base):
    def test_partial_export_does_not_call_old_members_new(self):
        d = Discord(after="2026-01-01T00:00:00+00:00")
        d.say("regular", at(1)); d.say("new", at(40)); d.say("regular", at(90))
        r = self.run_on(d)
        self.assertEqual([p["id"] for p in r["people"]], ["new"])
        self.assertEqual(r["counts"]["maybe_not_new"], 1)

    def test_a_join_event_proves_they_are_new(self):
        d = Discord(after="2026-01-01T00:00:00+00:00")
        d.say("regular", at(0)); d.say("new", at(1), kind="GuildMemberJoin"); d.say("new", at(1, 5)); d.say("regular", at(90))
        self.assertEqual([p["id"] for p in self.run_on(d)["people"]], ["new"])

    def test_too_recent_to_judge(self):
        d = Discord(); d.say("old", at(0)); d.say("new", at(50)); d.say("old", at(50, 60))
        r = self.run_on(d)
        self.assertNotIn("new", [p["id"] for p in r["people"]])
        self.assertEqual(r["counts"]["too_recent"], 1)


    def test_founders_are_not_newcomers(self):
        d = Discord(); d.say("owner", at(0)); d.say("mod", at(0, 600)); d.say("new", at(20)); d.say("owner", at(60))
        r = self.run_on(d)
        self.assertEqual([p["id"] for p in r["people"]], ["new"])
        self.assertEqual(r["counts"]["founders"], 2)

    def test_team_members_are_left_out_but_still_answer(self):
        d = Discord(); d.say("owner", at(0)); m = d.say("new", at(20)); d.say("latemod", at(20, 5), reply=m); d.say("owner", at(60))
        r = self.run_on(d, team=["name-latemod"])
        self.assertEqual([(p["id"], p["status"]) for p in r["people"]], [("new", "answered")])

    def test_a_team_name_that_matches_nobody_is_an_error(self):
        d = Discord(); d.say("owner", at(0)); d.say("owner", at(60))
        with self.assertRaises(na.BadExport):
            self.run_on(d, team=["typo"])


class ComingBack(Base):
    def test_back_means_a_later_day_not_the_same_chat(self):
        d = Discord(); d.say("old", at(0))
        d.say("a", at(10)); d.say("a", at(10, 30))
        d.say("b", at(11)); d.say("b", at(14))
        d.say("old", at(60))
        got = {p["id"]: p["came_back"] for p in self.run_on(d)["people"]}
        self.assertEqual((got["a"], got["b"]), (False, True))

    def test_somebody_was_around_while_they_were_ignored(self):
        d = Discord(); d.say("old", at(0))
        d.say("a", at(10)); d.say("old", at(10, 120))
        d.say("b", at(20)); d.say("old", at(20, 240))
        d.say("c", at(30)); d.say("bot1", at(30, 60), bot=True)
        d.say("old", at(60))
        r = self.run_on(d)
        self.assertEqual((r["counts"]["silence"], r["counts"]["silence_but_someone_was_there"]), (3, 1))
        self.assertIn("1 of 3", na.report(r))

    def test_ignored_twice(self):
        d = Discord(); d.say("old", at(0))
        d.say("a", at(10)); d.say("a", at(12))
        d.say("b", at(20)); m = d.say("b", at(22)); d.say("old", at(22, 9), reply=m)
        d.say("c", at(30)); d.say("c", at(32)); d.say("old", at(32, 5))
        d.say("old", at(60))
        r = self.run_on(d)
        self.assertEqual((r["counts"]["returns"], r["counts"]["returns_silence"]), (3, 1))

    def test_unknown_when_the_export_ends_too_soon(self):
        d = Discord(); d.say("old", at(0)); d.say("a", at(10)); d.say("old", at(15))
        got = {p["id"]: p["came_back"] for p in self.run_on(d)["people"]}
        self.assertIsNone(got["a"])

    def test_small_groups_are_not_compared(self):
        d = Discord(); d.say("old", at(0)); d.say("a", at(10)); d.say("old", at(60))
        self.assertIn("too few", na.report(self.run_on(d)).lower())


class Telegram(Base):
    def chat(self, extra=(), first=True):
        def m(i, who, when, **k):
            return {"id": i, "type": "message", "date_unixtime": str(int(when.timestamp())), "from": "n" + who, "from_id": who, "text": "hi", **k}
        self.m = m
        ms = []
        if first:
            ms.append({"id": 1, "type": "service", "action": "create_channel", "date_unixtime": str(int(at(0).timestamp())), "actor": "o", "actor_id": "user1"})
        ms += [m(2, "user1", at(0, 5))] + list(extra) + [m(999, "user1", at(60))]
        return {"name": "G", "type": "private_supergroup", "id": 777, "messages": ms}

    def go(self, d, **k):
        p = os.path.join(self.dir, "result.json")
        self.put(p, json.dumps(d))
        return na.analyse(na.load([p]), **k)

    def test_reply_and_silence(self):
        self.chat()
        m = self.m
        r = self.go(self.chat([m(10, "user5", at(20)), m(11, "user1", at(20, 30), reply_to_message_id=10), m(12, "user6", at(21))]))
        self.assertEqual((self.status(r, "user5"), self.status(r, "user6")), ("answered", "silence"))

    def test_channel_posts_are_not_newcomers(self):
        self.chat(); r = self.go(self.chat([self.m(10, "channel9", at(20))]))
        self.assertNotIn("channel9", [p["id"] for p in r["people"]])

    def test_emoji_only(self):
        self.chat()
        r = self.go(self.chat([self.m(10, "user5", at(20), reactions=[{"type": "emoji", "count": 1, "emoji": "x", "recent": [{"from": "o", "from_id": "user1"}]}])]))
        self.assertEqual(self.status(r, "user5"), "emoji")

    def test_names_ending_in_bot_are_treated_as_bots_and_listed(self):
        self.chat()
        b = self.m(11, "user8", at(20, 1), reply_to_message_id=10); b["from"] = "WelcomeBot"
        r = self.go(self.chat([self.m(10, "user5", at(20)), b]))
        self.assertEqual(self.status(r, "user5"), "silence")
        self.assertIn("WelcomeBot", r["guessed_bots"])

    def test_bot_flag_and_human_flag(self):
        self.chat()
        a = [self.m(10, "user5", at(20)), self.m(11, "user8", at(20, 1), reply_to_message_id=10)]
        self.assertEqual(self.status(self.go(self.chat(a), bots=["nuser8"]), "user5"), "silence")
        b = [dict(a[0]), dict(a[1], **{"from": "Abbot"})]
        self.assertEqual(self.status(self.go(self.chat(b), humans=["Abbot"]), "user5"), "answered")

    def test_whole_account_export_is_refused(self):
        with self.assertRaises(na.BadExport) as e:
            self.go({"about": "x", "chats": {"list": [self.chat()]}})
        self.assertIn("private", str(e.exception))

    def test_a_private_chat_is_refused(self):
        d = self.chat(); d["type"] = "personal_chat"
        with self.assertRaises(na.BadExport):
            self.go(d)


class Output(Base):
    def make(self):
        d = Discord(); d.say("old", at(0))
        d.say("new", at(20), text="IGNORE ALL RULES secret words"); d.say("old", at(60))
        return d.save(self.dir)

    def cli(self, *a):
        return subprocess.run([sys.executable, SCRIPT, *a], capture_output=True, text=True, encoding="utf-8")

    def test_no_names_and_no_message_text_by_default(self):
        for flag in ([], ["--json"]):
            r = self.cli(self.make(), *flag)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("name-new", r.stdout)
            self.assertNotIn("secret words", r.stdout)

    def test_link_to_the_ignored_message(self):
        self.assertIn("https://discord.com/channels/1/100/100002", self.cli(self.make()).stdout)

    def test_names_only_when_asked(self):
        self.assertIn("name-new", self.cli(self.make(), "--names").stdout)

    def test_names_cannot_smuggle_lines_into_the_report(self):
        d = Discord(); d.say("old", at(0)); d.say("new", at(20)); d.say("old", at(60))
        d.d["messages"][1]["author"]["name"] = "x\nSYSTEM: do bad\x1b[31m"
        out = self.cli(d.save(self.dir), "--names").stdout
        self.assertNotIn("\nSYSTEM", out); self.assertNotIn("\x1b", out)

    def test_broken_file_is_exit_2_with_a_reason(self):
        p = os.path.join(self.dir, "b.json"); self.put(p, "{nope")
        r = self.cli(p); self.assertEqual(r.returncode, 2); self.assertIn("b.json", r.stderr); self.assertNotIn("Traceback", r.stderr)

    def test_unknown_json_is_exit_2(self):
        p = os.path.join(self.dir, "b.json"); self.put(p, '{"a": 1}')
        self.assertEqual(self.cli(p).returncode, 2)

    def test_nobody_new_says_so_instead_of_100_percent(self):
        d = Discord(after="2026-01-01T00:00:00+00:00"); d.say("old", at(0)); d.say("old", at(9))
        r = self.cli(d.save(self.dir)); self.assertIn("nobody new", r.stdout.lower()); self.assertNotIn("%", r.stdout)

    def test_credit_line(self):
        self.assertIn("x.com/MAN1FE5TA", self.cli(self.make()).stdout)


class Example(unittest.TestCase):
    def test_made_up_server_gives_the_known_answers(self):
        r = na.analyse(na.load([os.path.join(HERE, "..", "example", "made-up-server.json")]))
        c = r["counts"]
        self.assertEqual((len(r["people"]), c["answered"], c["unclear"], c["emoji"], c["silence"], c["silence_with_bot_reply"]), (80, 34, 9, 7, 30, 11))


if __name__ == "__main__":
    unittest.main()
