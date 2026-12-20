# Changelog

What's new in the Stream helper plugin for Music Player, newest first.

**1.0.0** (2026-12-20)
- Your own commands in chat: what they say (one of several texts if you like), other names, who can use them, and how long they wait.
- Every command in one list: !sr, !song and the others of Twitch, and !sound and the commands of Sound effects, are between your own.
  Change their name, give them other names, choose who can use them and how long they wait, and add things that happen after it worked.
- Keywords: a command can also answer when somebody says a word or a short sentence, such as “where is your discord”, anywhere in a
  message or as the whole message. At most once in 30 seconds, and not for !sr, !wrongsong, !skip and !requests.
- The texts of those commands are in their window too. Meanwhile the pages with commands of Twitch and Sound effects are hidden; they're
  back when you turn Stream helper off.
- Timers: every so many minutes, after a number of messages from viewers. Not while you're offline, during “Starting soon…” or
  “Break…”, or too soon after another timer. A timer can also wait until song requests are open.
- A command or timer can do more things, in the order you choose: say something, play a sound of Sound effects, show an alert of the
  OBS overlay, go to the next song, count, set a counter, or wait.
- Counters that can start again with every stream, have a number for each game, and be shared by more commands.
- Mods can add, change and remove commands in chat, with !addcom, !editcom and !delcom.
- Examples to start from, and importing commands from a text or CSV file. The words of Nightbot, StreamElements and Streamer.bot are
  changed into ours.
- “Pause everything” on the page Overview, and “Try it” in the window of each command and timer.
- Needs Music Player 1.21.0.
