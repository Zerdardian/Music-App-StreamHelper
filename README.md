# Stream helper for Music Player

A plugin for [Music Player](https://github.com/Zerdardian/Music-App): your own chat commands, timers and rewards on Twitch, without another
program next to it.

- **Commands**, such as !discord, !hug or !death. Choose who can use one, how long it waits, and other names for it.
- **Every command in one list**: the ones for songs (!sr, !song, !skip, …) and for sounds are between your own, with their texts. Give them
  other names, choose who can use them, or let more happen after them, such as an alert.
- **Keywords**: a command can also answer when somebody says something, such as “where is your discord”.
- **Timers**: a message every so many minutes, but only when viewers have chatted, and only while you stream if you like.
- **Rewards**: everything for channel points and Bits in one list, also song requests and sounds. Make your own, and let a reward wait
  until you say that it's done.
- **More than a text**: a command, timer or reward does a list of things, one after the other. It says one of several texts, plays a sound,
  shows an alert on your stream, goes to the next song, waits, or counts.
- **In OBS**: show a source or a video, turn on a filter, go to a scene, change a text, mute your microphone, save a replay. Or shake,
  zoom, spin or flip your camera, without making anything in OBS first. It all goes back by itself.
- **If … otherwise**, such as “if {obs.scene} is Gameplay”, and **variables** such as {var.deaths} that every command can change and
  use, kept when the player closes.
- **Alerts** for follows, subs, gifted subs, raids, Bits and goals, in their own OBS source, with a sound and whatever else you
  want to happen after them. {last.follower} and the like remember who it was.
- **Events**: everything that happened on stream in one list, in the player's window and in OBS, with “Show again”.
- **Counters**, with {count} in a text. They can start again with every stream, have a number for each game, and be shared by more
  commands.
- **Words** that are filled in: {user}, {target}, {song}, {game}, {uptime}, {random:1-6} and more. Type { to see them all.
- **About your stream**: !clip (also to a Discord channel), !title, !game, !uptime, !followage, !accountage, !dice, !8ball, !so and !break.
- **The music**: !pause, !play and !volume, for your mods.
- **Chat**: your chat in the player and on your stream, with badges, emotes (7TV, BetterTTV and FrankerFaceZ too) and highlights.
- **For you**: messages with your name or a word you choose light up, with a sound if you like.
- **Questions**: viewers ask with !ask, and you show one large on your stream.
- **Polls and predictions** of Twitch: start, follow and end them, also from chat, and show them on your stream.
- **Quotes**: !quote, and {quote} in any text.
- **Viewers**: click a name for a note of your own, since when they follow, and what the player counted. It all stays on your computer.
- **Moderation**: rules for links, words, spam and more, with a practice mode that touches nobody. A tool Moderator has what
  AutoMod holds, what happened with Undo, and Shield for when a raid goes wrong. Commands and rewards can moderate too.
- **League of Legends**: !rank, !champion, !mastery, !kda and !today, about you or another player, and {lol.rank} and the like in your own
  texts. This needs your own (free) key from Riot; your champion and score during a match work without one.
- **From chat**: your mods can use `!addcom`, `!editcom` and `!delcom`.
- **Import** a text or CSV file with the commands of another bot.

## Install

It needs Music Player 1.21.1 or newer.

1. Press **Code › Download ZIP** on this page.
2. In the player, open **Settings › Plugins › Downloaded**, press **Add a plugin…** and choose that file.
3. Turn it on. Everything is in **Settings › Plugins › Stream helper**.

It has no login of its own: the plugin **Twitch** (it comes with the player) reads your chat and talks in it. For sounds, also add
[Sound effects](https://github.com/Zerdardian/Music-App-SoundEffects) 1.1.0 or newer; for alerts and things in OBS, turn on **OBS overlay** (for OBS, also fill in its password on its page **Scenes**).

Do you use another bot with the same commands, timers or rewards? Turn them off there, or your viewers get everything twice.

The player tells you when there's a newer version, on that same page. Your commands, timers and rewards stay.

Stream helper isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in
producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot
Games, Inc.

## Make the zip file

`python make_zip.py` makes `dist/streamhelper-<version>.zip`, with only the plugin in it. The player of
everybody who has this plugin looks at the version in `streamhelper/plugin.json` on the main branch: raise it when a new version is
ready, and write in [CHANGELOG.md](CHANGELOG.md) what's new.
