# nobody-answered

Somebody joined your server, said hi, and nobody said anything back. This finds them.

Give it a chat export from Discord or Telegram. It counts how many new people got a human reply, how long they waited, how many got an emoji and how many got nothing at all, with a link to every ignored message so you can go and feel bad about it.

```
New people who said something: 80
  Got a human reply:            34 of 80 (42%)
  Can't tell:                   9 of 80 (11%), someone spoke within 15 min but not clearly to them
  Got an emoji and no words:    7 of 80 (9%)
  Got nothing in 24h:           30 of 80 (38%)
    11 of those did hear from a bot. A bot doesn't count.
    30 of 30 times somebody else was talking in the same channel within 3 hours. People were there.
  Typical wait for a reply:     25 min, the longest was 10.0 hours
```

That's from a server I made up, it's in `example/` so you can run it yourself before you trust it with yours.

## Why I care

You can spend a week on a welcome bot. French Wikipedia tried automatic welcomes on 57,084 new accounts and couldn't find a real difference in who stayed. An actual person answering your first question does go with people sticking around a bit more, about 22% against 20%. That's small, and it's not proven that the reply did it. I'd still rather answer people.

One warning. All the research I found is Wikipedia, Reddit and one German deals site. Nobody tested this on Discord or Telegram, so your own numbers matter more than theirs. What I read and where it falls short is in [EVIDENCE.md](EVIDENCE.md).

## Run it

You need Python 3.9 or newer (on a Mac type `python3` where I write `python`). There's nothing else to install.

```
git clone https://github.com/A1VARA5/nobody-answered
cd nobody-answered
python scripts/nobody_answered.py example/made-up-server.json
```

Then your own:

1. **Discord:** use [DiscordChatExporter](https://github.com/Tyrrrz/DiscordChatExporter), pick JSON, and use a bot you own. Not your personal token, that's against Discord's terms and you can lose the account.
2. **Telegram:** in Telegram Desktop open the group, three dots, Export chat history, JSON.
3. `python scripts/nobody_answered.py your-export.json --team YourMod --team OtherMod`

More than one channel? Put the files in a folder and give it the folder.

## Use it as a skill

It works in Claude Code. Put it here and ask "why do new people go quiet on my server?"

```
git clone https://github.com/A1VARA5/nobody-answered ~/.claude/skills/nobody-answered
```

The skill makes it count first and talk after, tell you what it can't know, and give you one thing to fix instead of a 12 point plan you'll never open again.

## Does the skill help?

I gave Claude Sonnet the made up server six times, three with the skill and three without, all my own settings off. Without the skill it still counted right, so don't install this because you think AI can't count. The difference was this:

- With it, about 17 seconds and the same 30 ignored people every time. Without it, about 41 seconds, and "completely ignored" was 28, 19 or 28 because it made up its own rule each time. If you want to compare March with April the rule has to stay the same.
- With it, Claude never opened the messages. Without it, it read them all.
- Without it, Claude noticed that mods were chatting while new people got ignored, and that people who came back got ignored again. My version didn't, so I stole both and put them in.

Six runs on one invented server is a look, not a study.

## What it does with people's messages

Nothing leaves your computer, the script never goes online. The report has no names and no message text, so if an AI reads it, it isn't reading your members. `--names` shows names, keep that one for yourself. Only export a place you run, or ask whoever does.

## Where it's wrong

- "New" means new to the channels you exported. If you only give it one, somebody who's been in another one for a year looks new.
- Mods who joined later look new too, that's what `--team` is for.
- When someone talks straight after a new person without replying or tagging them, it can't tell who they meant. It says so and doesn't guess.
- Telegram doesn't mark bots in the export, so it goes by names ending in "bot" and tells you it guessed.
- It can't see deleted messages or DMs.
- I tested it on made up exports built from the real formats of both apps. If yours breaks it, tell me, and please don't send me the export.

## Credits

Made by MANIFESTA. If you use it in a post, a video or your own tool, tag me so I can see it: [@MAN1FE5TA on X](https://x.com/MAN1FE5TA), [@a1vara5 on Telegram](https://t.me/a1vara5). I also post messy community problems and what I'd do about them at [Mod Room Stories](https://t.me/modroomstories).

MIT licence, so use it for whatever you like and keep my name in the licence file.

Not made or approved by Discord, Telegram or DiscordChatExporter. It counts messages, it doesn't know why people leave, and what you do with the list is on you.
