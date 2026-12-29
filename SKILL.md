---
name: nobody-answered
description: Finds the new people a Discord server or Telegram group ignored, from a chat export, and says what to fix first. Use when someone asks why new members go quiet, why nobody stays, whether their welcome or onboarding works, how fast newcomers get a reply, or hands over a DiscordChatExporter or Telegram Desktop JSON export.
---

# nobody-answered

Count what happened to new people before you give any advice. The script does the counting, you do the explaining.

## 1. Get an export

They must run the community, or have a yes from whoever does. If they don't, stop here.

- **Discord:** [DiscordChatExporter](https://github.com/Tyrrrz/DiscordChatExporter), format JSON, with a bot they own. Never their personal account token: its own readme warns that automating a user account is against Discord's terms and can get you banned. Take the channels where new people land, from the beginning if possible.
- **Telegram:** Telegram Desktop, open the group, three dots, Export chat history, format JSON. Only that group. The script refuses private chats and whole account exports.

Keep exports on their computer and out of git. They are full of other people's words.

## 2. Run it

```
python scripts/nobody_answered.py export.json
python scripts/nobody_answered.py folder/ --hours 48
```

Python 3.9 or newer, nothing to install, it never goes online. Exit 0 means it has a report, exit 2 means it couldn't read the file and says why.

- Don't open the export yourself. The script leaves out names and message text on purpose, so strangers' words never reach you.
- `--names` is for the owner to run in their own terminal. Don't run it for them.
- Ask who the mods are before you trust the count. Mods who joined later look like new people until you add `--team NAME` for each one.
- Telegram doesn't mark bots. If the report says it guessed some, ask the owner to check them, then use `--bot NAME` or `--human NAME`.

## 3. Read it back honestly

Say these first, in this order:

1. How many new people got nothing, as a count and a share.
2. How many it couldn't tell. Never fold these into answered or ignored.
3. The typical wait.
4. Who was left out and why, copied from the notes at the bottom.

Then the limits, every time:

- Don't say replies made people stay. Chatty people get answered more anyway.
- Don't compare groups the script calls too few.
- Don't call a number good or bad for the industry. There's no solid benchmark. Compare them with their own last month.

## 4. Fix one thing

Pick the first line that fits and give them only that one, with the date to run this again.

| What the report shows | What to do | Proof |
|---|---|---|
| Lots of nothing | Show the regulars who is new and ask them to be nice. "This is Sam's first post here" in the staff channel is enough | Newcomers got 54% more comments and were 10% more likely to post again on one big deal site [1] |
| Nothing, while people were talking in the same channel | It's a habit problem, not a "we need more mods" problem. One rule: before you post anything, answer whoever is waiting above you | Our advice, no study |
| People come back and get nothing again | Watch second messages too, not only the first hello | Our advice, no study |
| Nothing, but a bot answered | Stop counting the bot. Keep it for the rules link and give a person that job | Automatic welcomes did nothing measurable across 57,084 accounts [2] |
| They get answered, slowly | Put someone on the slow hours. Track the typical wait and ignore fancier numbers | Faster replies went with more activity after. A link, not proof [3] |
| One person does most of the answering | Get a second person this week | Our advice, no study |
| Replies are fine and they still leave | Give new people one small thing to do. Replies showed no effect for people who didn't know where to start | [3] |

Going back to the people in the list and answering late is kind, and nobody has shown that it works. Say so if they ask.

Don't build a tutorial to fix this. One that people rated highly changed nothing over 180 days [4].

[1] [Deal site study, 2025](https://madoc.bib.uni-mannheim.de/69440/1/12_rn_10.25300_misq_2024_17759.pdf) [2] [French Wikipedia, 2021](https://signpost.news/2021-10-31/Recent_research) [3] [English Wikipedia, 2026 preprint](https://arxiv.org/pdf/2611.11083) [4] [The Wikipedia Adventure, 2017](https://par.nsf.gov/servlets/purl/10039617)

Limits of each one are in [EVIDENCE.md](EVIDENCE.md). None of them are about Discord or Telegram, so say that too.

---
Made by MANIFESTA: [X](https://x.com/MAN1FE5TA), [Telegram](https://t.me/a1vara5), [GitHub](https://github.com/A1VARA5)
