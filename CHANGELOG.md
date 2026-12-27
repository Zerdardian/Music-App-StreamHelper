# Changelog

What's new in the Stream helper plugin for Music Player, newest first.

**1.19.0** (2026-12-27)
- With the Discord bot posting through webhooks of its own, Stream helper keeps their links too (encrypted), so its messages can
  still be changed with the bot off or offline: the live message turns into “was live” (with its buttons), and patch notes the
  bot posted can be changed or removed under Posted…. Clips through the bot show the name of who made them again.
- Patch notes: post later. “Post later…” next to Preview… plans the post for a day and a time (up to 4 weeks ahead), such as
  just before the stream: with what's new by then (new lines are added up to the minute it posts), or only what's in the list
  now (what comes after stays for the next post). When the player isn't running then, it posts as soon as it starts (up to 12
  hours late) or asks first. “Every week” posts at the same day and time each week, only when there's something new. The plan
  shows above the list with Change… and Don't post; Post still posts right away (and a plan for once is gone then). It posts
  what Post would post at that moment: the title, intro, sign-off, ping and picture as they are set then. When it's posted,
  a note in the player; nothing new, nothing posted (and it says so); when it can't post, it tries 3 times over 15 minutes,
  then the plan stays with a red ⚠ and why.
- Patch notes: an intro and a sign-off. The intro is a few words above the cards, in the same message as the ping; the sign-off
  goes at the end of the last card, so it's always under everything. Both have a standard (Settings › Patch notes › The message)
  and a “this time” one next to this time's title, which goes back to the standard after posting. {words} work in both:
  {date}, {channel}, {schedule.next}, {goal.1.left}, {quote} and more (type { or use “{ } Words…”). Empty: none, as before.
  They're in the preview, in Copy as text, and in Change… of a posted one (still without pinging again).
- Patch notes: change or remove them after posting. “Posted…” next to “Last posted” shows the last 20 you posted. Change… opens
  the post with its title, picture and every line (words and note, ✕ to take one out), with Preview… and “Save on Discord”: the
  same messages are changed in place (Discord shows “(edited)”), cards are added or taken away when needed, and nobody is pinged
  again. Remove takes all its messages away. Only through the webhook or the Discord bot that posted it; when that changed, the
  list says why in one line.
- The live message through the Discord bot also says how many watch, next to how long you've been live (a tick on the bot's Messages
  page; 0 isn't shown). After the stream, “Watch it on Twitch” and the card's title go to that stream's video (VOD), when Twitch keeps
  it; else to your videos page, as before. (Needs Twitch 1.15.0.)
- With the new plugin “Discord bot” (1.0.0) on and connected, Stream helper's messages to Discord go through your own bot, each
  kind to the channel chosen in Settings › Discord bot › Messages: the live message, the patch notes, the schedule, the list of
  commands, the clips, the screenshots and the action “Post to Discord” (the moderator log stays on its webhook unless you choose
  otherwise; the list for mods always does). A kind without a channel, or with “Webhook”, goes as before. Without that plugin,
  or with it off, nothing changes: the webhooks work as always.
- When the bot can't send (offline, no right in that channel), the webhook is used instead, if there is one (a tick there).
- The live message through the bot: a role ping instead of @everyone (when chosen), a button “Ping me when live” that gives or
  takes that role, “Watch on Twitch”, and “Songs of this stream”. While live it changes every 5 minutes: the game, the title, how
  long it's been on and the song now. After the stream the button goes to the videos of the channel.
- Your commands on Discord: a tick “Also on Discord, as a / command” in a command's editor (off by default). /deaths and !deaths
  give the same answer and count the same counter, {user} is the Discord name, and the wait is shared. From Discord only the text
  is sent, unless “Let Discord start the actions too” is ticked and the person has the role picked for it in the Discord bot;
  moderation and chat actions never run from Discord. “Only me” commands stay on Twitch.
- For /schedule, /goals and /commands of the Discord bot: the coming week, the goals that are on, and the link to the list.
- With the Discord bot on, four pages move there: Settings › Discord (Live on Discord), Settings › Patch notes, Commands › On
  Discord (Command list) and Moderation › Log on Discord (Moderator log). Here they say where they went, with “Open it”. Only the
  pages move: the settings stay Stream helper's, and with the bot off the pages are back here. The weekly schedule stays here.
- Settings › Webhooks: every webhook Stream helper posts with on one page, also without the Discord bot (the links you had are
  there by themselves). Each with an example channel, a Test, and its name and picture. The schedule, the screenshots, the action
  “Post to Discord” and the command list can share the live message's webhook and still post with a name of their own (the
  picture is then the shared webhook's), or have their own webhook; the moderator log its own or the one of the list for mods.
  “Same name and picture for all” stays. With the Discord bot on, each row says whether it's used, a backup or missing.
- The other pages lost their webhook parts: Discord, Patch notes, Schedule, Commands › On Discord, Moderation › Log on Discord
  and !clip's editor say in one line what they're posted with, with a button to Webhooks. Patch notes: “Collect by themselves”
  moved to the left.

**1.18.0** (2026-12-27)
- More in the patch notes, collected by themselves (each with its own tick in Settings › Patch notes):
  - 😺 Emotes: your channel's own, compared with the last post: new, gone and renamed. Twitch's own for subs (with their tier),
    followers and Bits (with Twitch 1.14.0), and those of 7TV, BetterTTV and FrankerFaceZ when they're on in Chat (only your
    channel's, not the ones for everybody). The new ones go in one picture, side by side with their names under them, on the card
    with the emotes (Discord can't show emotes in the words of a webhook; a moving one as a still).
  - 🎯 Goals: a new goal (with where it is now), and a goal that was reached.
  - 📅 Schedule: stream days added, moved or taken off on Twitch; a stream that's skipped once, or a one-time stream that's over,
    isn't a change.
  - A new sound says how likely it is when viewers play a random one (a reward, a Power-up or the chat command), such as
    “5.0% from the reward “Door” ★ rare”. A sound that's only played as itself says nothing about a chance.
- Picture on the first card: none (the standard), your own picture (a banner, 16:9 is best), the new emotes, or the picture of
  the newest sound. It goes above the words, with the title.
- Preview… before posting: the patch notes as Discord will show them, drawn by Stream helper itself (nothing goes to Discord to
  make it): the webhook's name and picture, the ping, this time's title, the pictures and every card (◀ ▶ when there are more).
  The ping is in yellow under it (“⚠ Pings @everyone”), and it says when a forum channel makes it a new thread. Copy as text
  gives the same patch notes as plain text, for somewhere else. “Always show the preview before posting” (on): Post opens the
  preview first, and Post in it sends; with the tick off, Post asks first, as before.

**1.17.0** (2026-12-26)
- The Polls & predictions dock inside OBS (with OBS overlay 1.14.0, /dock/polls): start a saved poll or prediction, or type a new one
  (Save for later too); the votes as they come in with the time left; Stop now or Throw it away…; a prediction in three steps (they
  choose, Close it now, It won) and Give the points back…; the last one with Again; In OBS on or off. Allow… when Twitch has to allow it.
- The Giveaway dock inside OBS (with OBS overlay 1.14.0, /dock/giveaway), with more room than the tab Giveaway (that one stays): the
  rules for this giveaway only (who can join, when joining closes; the standard stays in Giveaways › Rules), everyone who joined with
  Find a name and ✕, the winner with the time to answer and what they said in chat since they were drawn, The roll on stream again,
  and the last giveaways with Mark as given.
- Goals, a page of its own: as many goals as you like for ❤ followers, ★ subs and 💎 Bits, each one a source of its own in OBS
  (with OBS overlay 1.14.0: /goal/1, /goal/2, …; Copy link or Add to OBS), never inside the alerts or another box. A goal of subs
  counts subs or sub points (Tier 1 = 1, Tier 2 = 2, Tier 3 = 6) and keeps its own count: + for a new sub, + each gifted sub (a tick),
  − when a sub ends and isn't renewed (with Twitch 1.14.0); Twitch's own total is looked at every 5 minutes, so it can't drift (your
  own sub is left out, unless you tick it). Followers: all of them, or new ones from now on. Bits: from now on or this stream, with
  Bits for Power-ups and rewards too. Its look: Bar, Slim or Counter, its own colour, a style of its own or as the other sources,
  hide it while nothing changes, show who helped last (“+1 NightOwl”). Reached, at the goal itself: gold with confetti in its source,
  a sound of Sound effects and a text in chat if you like; then a new goal higher by a step, start again from 0, or stop. It ends
  when it's reached, by hand or on a date. ⋯: start again, change the count, end it now, remove. Try it shows it reached in OBS.
  Words for commands: {goal.1.now}, {goal.1.target}, {goal.1.left} and {goal.1.text}.
- Patch notes: Ping in Settings › Patch notes: nobody (at first), @everyone, @here or a role (paste its id). Only the first message
  of a post pings, also in a forum channel; Post asks first and says who gets pinged. This time's title, right above Post: the
  standard title (now called so) filled in, to change for this one post only; it's the card's title and the thread's name, and
  after posting it's the standard one again.

**1.16.0** (2026-12-26)
- A hype train's alerts have Stays too: each moment (Begins, New level, Ends, Record) its own, 3 to 15 seconds (6 at first).
- A hype train picks its boxes too, in its window: one for the bar and one for its alerts (box 1 while that one isn't in a scene).
- Present rain with names: ten at a time, then the next ten (up to 50), and the alert stays until all have been seen. The tick
  “The presents open with who got them” shows only with Present rain, and “Colour of a Spire card” only with a Spire card.
- Each alert has Stays in its window: 3 to 15 seconds (6 at first). Present rain stays at least as long as its presents need.
- Present rain stays longer for more gifted subs: 6 seconds for a few, up to 14.5 for 200 or more.
- The page Alerts is calmer: each alert is its tick, its name and Try. Its look, text and sound are in its window (click its name).
- Boxes for the alerts, as in Sound effects: more than one browser source in OBS (?box=2, or its name), each with its own
  alerts. Alerts › Boxes: Copy link, Add a box, Rename and Remove; an alert picks its box in its window (Shows in). Box 1 is the
  main one: an alert goes there while its own box isn't in a scene. Needs OBS overlay 1.13.0.
- Gifted subs and the new looks of OBS overlay 1.13.0 (Gift box, Present rain, From → To, Confetti cannon): who gave and who
  got them go along. With Present rain (full screen) and “Name who got them”, the presents open with the names, and the alert
  stays a little longer to read them.
- A new action Switch (Add… ▾, next to If) for commands, rewards and timers: it looks at one thing, {text} at first (what's typed
  after the command, or the message of a reward), and the first case that fits does its own actions: is, isn't, has in it, begins
  with, is more than, is less than. The Default does its actions when no case fits, also when nothing was typed. Up to 10 cases,
  ▲▼✕ to move or take one out; “Upper or lower case doesn't matter” (on) and “Only the first word”. An If or a Switch can be inside one.
- Giveaways, a page of their own (after Rewards) with the tabs Now, Rules, Texts and Past giveaways: type a prize, how many
  winners, and open it. Viewers join with a word in chat (!join, or any word) or one of your rewards; who can join: everyone,
  followers (also: who followed at least … days ago) or subs, and “Not when they won the last giveaway”. More chance for subs and
  VIPs (×1 to ×5) and +1 for chatting earlier in the stream. Joining closes by hand, after … minutes or at … people; the winner
  says something in chat within 30 seconds to 5 minutes (or no need), and without an answer someone else is drawn (or you
  decide). The names roll by in Stream helper's alert source first, then the winner. You and the bots are never drawn. Chat
  texts for each moment, words {giveaway.prize} {giveaway.word} {giveaway.count} {giveaway.who} (also in commands) and more.
  Several winners are drawn one after another; Past giveaways keeps the prize, the date, the winners and “given ✓”. The Stream
  helper dock in OBS has a tab Giveaway (with OBS overlay 1.13.0), and the Stream Deck's Plugin action and the Quick tab have
  “Giveaway: the next step” (open, close, draw, they answered).
- Gifted subs are three alerts, each with its own tab in the window (and its own on/off, look, text, sound, tint and chat
  texts): To one person (a sub given to a viewer they picked), One at random and Several subs (2 to 1000 at once: your gift alert
  as it was, with the tick “Name who got them in the alert”). Words {recipient} (who got it), {recipients} (up to 10 names, then
  “and so many more”) and {total} (all they've gifted). Who got them comes from Twitch 1.13.0; with an older Twitch, one gift is
  “Several subs”. Try it per tab, with 2 to 1000 subs. In Events: “Gift → NightOwl”.
- The Chat dock: your chat inside OBS, with OBS overlay 1.13.0 (its page Docks, link /dock/chat). The same messages as the tool
  Chat, with reply, delete, a timeout and on stream; send a message or an announcement; and on top the ad that's coming
  (Snooze), what's read aloud (Skip, Stop all) and the message on stream. Show ▾ chooses what's in it, the same as in the tool.
- The Stream helper dock in OBS (OBS overlay 1.13.0, link /dock/helper), its tab Events: the same events as the page Events,
  newest first, with the tabs All, Follows, Subs, Bits, Raids and Rewards. Shoutout for a raid; Thank for a sub, gift or Bits says
  “Thank you {user}!” in chat (or your own text, “Thank text…”), then Thanked ✓; Done ✓ ticks off a reward (and back); ↻ shows its
  alert again.
- Show ▾ in that dock hides kinds of events there (Follows, Subs and gifts, Bits, Raids, Rewards, Sounds, Commands, Hype trains,
  Goals, League); the page Events keeps them all. Remembered (dock_hide).
- The dock's tab Quick: buttons of your choice, as the keys of the Stream Deck do them: an ad (0:30 to 3:00), Snooze the ad, Marker,
  Shield mode, Pause everything, Chat in OBS, skip or stop reading, the last alert again, the credits, song requests, a screenshot,
  the virtual camera, “Ready to go live?”, the next clip, patch notes, your commands, and rewards and timers to turn on or off.
  Change… sets which and in what order. Twitch is asked for what its ad and marker buttons need.
- Quick buttons are big, at least 2 in a row (3 or 4 in a wider dock). A reward of Sound effects shows the picture of the sound it
  plays (with Sound effects 1.7.0; else its picture on Twitch): in color with “On”, or grey with “Off”.
- A reward and a Power-up of Sound effects with the same name that play the same are one quick button: it turns both on or off
  (on while one of them is).
- League asks Riot much less: the rank and today's wins in the League source are asked once every half hour, when a game begins
  and twice after each game (1½ and 5 minutes later, when Riot has its result and the new LP), no longer every minute. What it knew
  is kept when the player closes (the rank shown, who you are on Riot, matches that are over), so starting the player again
  doesn't ask it all again.

**1.15.0** (2026-12-25)
- A command, reward or Power-up of Sound effects shows what it says in chat in its own window: the texts of its way (a chat
  command, channel points or Bits), with Said in chat / Not said, an example and “Send a test”. Needs Sound effects 1.6.0.
- For a reward, Power-up or command of one sound, the card also has “This sound only”: that sound's own texts for that way, the same
  as in the window of the sound (they go back and forth). Empty: the texts for every sound they choose.
- Saving the window of a Sound effects reward only changes what you changed there: a cooldown changed in the window of the sound
  while it was open stays. The list on Rewards shows a change made in Sound effects at once (with Sound effects 1.6.0).
- League kills and deaths on Events (and in the block and in OBS) are only shown while their alert is on. They're kept: turn the
  alert on again and they're back.

**1.14.0** (2026-12-25)
- A hype train (Alerts › A hype train, needs Twitch 1.12.0 and OBS overlay 1.12.0): tabs for when it begins, each new level, the
  end and a new record, each with its own alert (text, sound, variation) and chat texts (one at random or all; a level can have its
  own text). A bar at the top of your alert source while it runs: the level, how far to the next one, the time left and the top
  two; at the end what it reached and who helped. The music goes up 10% while it runs (back afterwards, unless you changed it).
- Your record: Twitch's all-time high when a train begins, or kept from the trains Stream helper sees (Set it myself…, Reset…);
  “NEW RECORD!” when a train passes it, and 🏆 record on the bar.
- Words {hype.level} {hype.percent} {hype.time} {hype.top} {hype.people} {hype.bits} {hype.subs} {hype.record} {hype.record_date}
  {hype.is_record}. Each moment is a line in the event list (Replay works). “Try a hype train” plays a made-up one up to the level
  you pick, without chat and without touching the record: for before you're an affiliate.
- Rewards show their picture on Twitch in front of their name (hover it: its own picture, or Twitch's standard one on its colour;
  Power-ups only have a colour). A reward's window shows it larger, with “Change on Twitch… ↗” (Twitch doesn't let a program
  send a picture, so this opens the right page) and “↻ Look again”. Pictures are downloaded as you use the list and kept 30 days.
- Clips during a break and Starting soon (Alerts › Clips, needs Twitch 1.12.0 and OBS overlay 1.12.0 with its new source
  “Clips”): your own clips (most viewed of the last 7 or 30 days or ever, newest, featured, of the game you play, or the ones you
  pick), big, in a corner or as a clip wall, with “Be right back” and the time left on top. The music gets softer or pauses
  while one plays. Leave out your own clips, never the same one twice in a stream, a longest length. A new Stream Deck key
  “Next clip” (Stream Deck plugin 1.4) skips one.
- A shoutout with a clip: !so name also shows them in the Clips source, with a card (their picture, link and last game) next to
  one of their clips (most viewed, one of the 10 most viewed, newest, featured or of the game they played last; or only the
  clip). Cut off after 15 to 60 seconds if you like, waits for other alerts, the music softer. Also with a raid's shoutout
  and the Shoutout button in Events, each if you like; Try it with any channel's name.
- The commands for mods can be a list of their own on Discord, with another webhook (Commands › On Discord › “In a list of their
  own”), such as in a channel only mods see: its own title, kept up to date by itself like the other, and the mod commands are
  then left out of the list for everybody. Its webhook link is kept encrypted and never in a backup.
- A moderator log on Discord (Moderation › Log on Discord): a message for each new, changed or removed command (with who did it,
  when it was !addcom, !editcom or !delcom in chat), for the title or game changed with !title or !game (what it was, and who), for what Stream helper's moderation does (its rules, the Moderation tool, the
  chat in the player; practice only if you like) and for what your mods do on Twitch itself: bans, timeouts, deleted messages,
  warnings, chat modes, VIPs and mods, blocked words and unban requests, with who did it and why (needs Twitch 1.12.0, which asks
  for “seeing what your mods do”). Something Stream helper did itself is in it once. Its own webhook, or the one of the list for
  mods (“Same name and picture” gives it the name and picture of the live message); in a forum channel all of it goes in one
  post. Send a test message to check it.

**1.13.0** (2026-12-25)
- Ready to go live? Before a stream, one check shows what isn't ready, with a button to fix each: OBS connected (and its scene),
  the sources of OBS overlay that were open last stream, the Twitch login and its permissions, the title and game (marked when
  they're the same as last stream; Change… changes them), the sound output, the microphone (muted in OBS?), song requests open,
  the webhook of the live message on Discord (only asked, nothing is posted), and the Riot key when you play League. It only
  reads: it never changes anything by itself and never goes live.
- It shows itself when you start “Starting soon” (and if you like when OBS opens, or the first time the player starts each
  day; or only when something is wrong): Settings › General › Ready to go live?, with what it checks and Check now.
- A new Stream Deck key “Ready?” (Stream Deck plugin 1.4): green, yellow or red, press it to open the check. With OBS overlay
  1.12.0 for the sources and the microphone.
- Its webhook links and the Riot key are never in a backup of the player (1.26.0): after restoring one on another computer,
  the player lists them to fill in again, each with a button to its tab.

**1.12.0** (2026-12-25)
- Your commands on Discord (Commands › On Discord): every command that's on, by group (yours, music, sound effects, stream,
  League, and if you like those for mods), in one message, posted with the webhook of the live message or one of its own. When
  commands change, that same message changes by itself, so the channel doesn't fill up. A long list goes on in more messages;
  in a forum channel it starts a thread. Untick a command to leave it out.
- !commands answers in chat with your Discord invite link ({link}; paste it once on the tab, as a webhook can't make one), or,
  without one, the link to the message ({message}, which only works for who's on your Discord already). It's a new standard
  command (tab Stream), off until the list is on Discord; if you made a !commands yourself, yours stays.

**1.11.1** (2026-12-25)
- Right-click a command, timer or reward in its list: Turn off (or on), Change…, and Remove… (for your own). The sounds of Sound
  effects can be turned off and on with a right-click in its window (Sound effects 1.5.2).

**1.11.0** (2026-12-25)
- More in OBS (with OBS overlay 1.11.0), for commands, timers, rewards and alerts (In OBS in Add…):
  - **A screenshot** of the scene that's on, or of one source. Each is kept in Screenshots (a tab of Alerts), with who took it, with
    what and in which scene; it can be posted on Discord and said in chat ({shot.number}, {shot.who}). The page shows them by
    stream, to open, copy, post or remove, and how many are kept (the last 500, …) and in which folder.
  - **Change a picture** (an image source) to a picture, a random one of a folder, the screenshot just taken, the last one, or a
    random one of this stream; it comes back after a while.
  - **Move a source** to a spot and size: pick a corner or drag it on a small map of the screen, gliding or at once, and back.
  - **A filter's strength**: one of its numbers (the list shows what OBS has) goes to another value, step by step if you like, and back.
- An alert can show the screenshot just taken, or the last one, as its picture.
- If knows {obs.recording} and {obs.muted.Mic} (any source by its name): OBS is asked when the command starts.
- “Say cheese!”, a ready-made reward (Rewards › Add a reward): a screenshot, a white flash, and the photo on stream in a white
  frame, a bit tilted, for 10 seconds, with a camera sound if Sound effects has one. It can add its three sources to OBS.
- A slideshow of the screenshots of this stream in OBS during “Break…” (and while the credits roll, if chosen): a source of its own.
- Stream Deck plugin 1.3: the keys “Screenshot” (shows how many) and “Virtual Camera” (on or off).
- “OBS: go to a scene” works again: it gave an error instead of going to the scene.

**1.10.1** (2026-12-25)
- The window of a command, a reward's list and a stream of the schedule only make the window they're opened from wait: the
  player's other windows go on taking clicks (with player 1.24.1; before that as it was).
- Closing Settings no longer writes an error (“invalid command name … scrollbar”) from the Events page in the log.

**1.10.0** (2026-12-25)
- Patch notes your own way: a note under any line (＋ Note), shown below it on Discord; drag lines anywhere by their ⋮⋮, also
  into sections of your own (＋ A section, a name with an emoji if you like), and drag sections to change their order. Any
  section can get another name (✎); “Back to the standard order” puts every line back in its own section, notes and words stay.
- What changes later goes in its own section, at the bottom, never into yours. A line that goes away takes its note with it;
  one that gets other words stays where you put it, with its note. Empty sections aren't posted, and your sections stay for
  the next list.
- Everything is typed right in the list, without other windows: a line's words (✎), a note, a line of your own, and a
  section's name, new or changed. Enter keeps it, Esc doesn't, and a click elsewhere in the list keeps it too.
- A link to a channel, <#channel id>, works in notes, your own lines and the names of sections: Discord shows it as #channel.
- A webhook of a forum channel works too: each post starts a thread of its own, named after the title, and a long list
  goes on in that thread.

**1.9.0** (2026-12-25)
- Patch notes on Discord (Settings › Patch notes): new, removed and changed sounds (of Sound effects), chat commands, and rewards
  and Power-ups collect in a list by themselves. Nothing is posted until you press “Post patch notes”; then it goes to Discord as
  one message, in parts for sounds, commands and rewards, and the list starts again.
- Changes are combined, not counted one by one: one that's added and removed again before you post isn't in it, two renames are
  one line, and what you changed back is left out. Change the words of a line (✎), leave one out (✕), or add lines of your own.
- It has a webhook of its own, so it can go to another channel than the live message; kept encrypted on this PC, like that one.
  Choose its title ({date}, {channel}) and what's collected.
- Its name and picture on Discord: choose your own, or “Same as the live message” to use those of Settings › Discord.
- “Post patch notes” is also a key for the Stream Deck (Plugin Action).

**1.8.0** (2026-12-25)
- Your stream schedule: Settings › Schedule shows your week as Twitch has it, and changes it there: Add a stream…, Change…,
  Not this week (skips the next one of a weekly stream, with Undo) and Remove, and a vacation from one day to another. Twitch
  allows weekly streams for everybody; one that isn't weekly, and moving a stream to another time, only for partners and
  affiliates, so a weekly stream that gets another day or time is taken off and put back. Times are in your own time zone.
  Changing it needs one more permission of Twitch (Allow… on the page); reading it doesn't. Needs the plugin Twitch 1.11.0.
- !schedule tells chat when you stream next (and what's off this week, or that you're on vacation), with its own texts under
  Commands. {schedule.next}, {schedule.when}, {schedule.week} and {schedule.back} work in every text, also in timers and the live
  message on Discord.
- The week on Discord: once a week, on the day and time you choose, a message with your streams of the coming 7 days. With the
  webhook of the live message, or another one (such as for a #schedule channel), with the same name and picture if you like.

**1.7.0** (2026-12-24)
- Emote wall: the combo goes in a corner (Chat › Emote wall › Where: bottom left as standard), and with “Count up while more
  join” it stays while viewers keep using the emote: each one adds one, and it ends when nobody joined for your “Within”
  (OBS overlay 1.8.0; older ones show the first number, as before). Try it shows a combo counting from 6 to 14. In a scene where the wall isn't shown (“Show it only in
  these scenes”), combos still show, without the other emotes.
- Riot is asked less: Stream helper keeps itself under what Riot allows (80 questions in 2 minutes, 12 a second), with room
  for chat commands, and waits as long as Riot asks after “too many”. The wins and losses of today for OBS are looked up
  4 matches at a time, so starting the player after a few games no longer uses up what Riot allows.
- Less clutter in Settings: Stream helper has 9 pages in the sidebar instead of 29 (Overview, Commands, Rewards, Alerts,
  Chat, Moderation, Songs, League, Settings). The pages that belonged together are tabs on top of one page: Commands ·
  Timers, Alerts · Events · Credits, the five of Chat, Requests · History · On stream · Rules · Texts, Account · In OBS ·
  Alerts for League, and General · Connection · Discord · Microphone. Who can request and Blocked are on the tab Rules,
  Questions and Messages on Texts, Stream together on General. Each page remembers its last tab, and buttons, the Stream
  Deck and the plugin Twitch open the right one.
- League › Account no longer has its own copy of the League commands: “The League commands…” opens them on the page
  Commands, on the tab League.
- !clip notes the song that was playing when it was typed (VODs leave the music out, so a clip can't say it by itself). The
  post to Discord or another webhook gets a line “♪ Title by Artist” under it (a tick in the window of !clip turns it off),
  and the texts of !clip can use {song}.
- A song for raiders: the action “Play a song” (in rewards, commands and events) plays a song now, next in Up next, or a
  song of the raider's own (“Songs of raiders…” in the action), and can go back to what played before at the same place
  afterwards. While it plays, !skip can't skip it (Twitch 1.10.3).
- Songs › On stream: the songs played on each stream, who requested them and how, with Copy as chapters (for a VOD or
  YouTube), Copy as a list, Make a playlist, Save as a file and Post to Discord.
- Credits (Settings › Credits): who followed, subscribed, raided, cheered, modded and chatted, and the songs of the stream,
  rolled in OBS (OBS overlay 1.8.0) at the end of the stream, with !credits (mods) or with the Stream Deck key “Roll the
  Credits” (Stream Deck plugin 1.1).
- Credits › Test with examples: rolls them in OBS with made-up names and the songs playing and coming up, to see how they look.
- League in OBS: Stream helper sends your rank in both Solo/Duo and Flex, which of those you're playing (or played last), your
  profile icon and your Riot ID; OBS overlay 1.8.0 shows one queue at a time, with Riot's emblems. Its looks are in
  Settings › OBS overlay › Styling › League of Legends.
- League in OBS shows the three looks (Rank card, KDA, One line) as pictures: click one to choose it.
- League alerts have a page of their own (Settings › League alerts), always there, no longer at the bottom of Alerts after a
  first game. Their alert on stream goes to a source of their own in OBS (OBS overlay 1.8.0), with Copy link and Style… on
  that page; while it isn't in a scene, to the alerts source of Sound effects, as before.
- The source in OBS of League of Legends has a page of its own: Settings › League in OBS. The page League of Legends is
  shorter, and scrolls (Music Player 1.22.0).
- Stream Deck plugin 1.2: a key “Song Requests” pauses song requests (!sr) and opens them again, as !requests off and on.
  Green while open, red while paused.
- Settings › Discord: a name and a picture of your own for the webhook (“Choose a picture…”, then “Put them on the webhook”).
  Discord shows them with every message of it.

**1.6.0** (2026-12-24)
- A plugin for the Stream Deck of its own, “Stream helper”, next to the music keys of Music Player. Settings › General installs
  it (and updates it: it comes with Stream helper). Keys: Command (one of your commands, with text after it if you like),
  Shield, Pause everything, Skip what is read (hold: stop all reading), Ads (when the next one comes; press to snooze it, or
  to run an ad of 30 seconds to 3 minutes), Stream marker, Reward on/off, Timer on/off, Replay alert (the last one, or the
  last of one kind), Chat in OBS (show or hide it), Break and Starting soon.
- Dials for the Stream Deck +: Chat (turn through the latest messages; press to show one on stream), Events (press: its alert
  again; tap: thank them in chat, with your own text) and Read aloud (the volume; press to skip).
- Ads and markers need a new permission of Twitch the first time (the plugin Twitch 1.10.3 asks for it); running an ad needs
  “channel:edit:commercial”. Starting soon needs Music Player 1.22.0.

**1.5.0** (2026-12-24)
- League of Legends while you play it: the game on this PC tells what happens (no key needed). Alerts › When in League has
  alerts for a game that starts, a kill, a double to quadra kill, a pentakill, dying, first blood, a dragon, Baron or the
  Herald, an ace, Victory, Defeat and the end of a game. Each has its own list, as a command: say something, a sound, an
  alert on stream, and so on. Not more than one per 10 seconds; a pentakill, Victory and Defeat always come.
- New words for these: {lol.kills}, {lol.deaths}, {lol.assists}, {lol.victim}, {lol.killer}, {lol.streak}, {lol.objective} and
  {lol.result}.
- Kills and deaths are in the list of events too.
- A prediction by itself (Settings › League of Legends): it starts when a game starts and ends with Victory or Defeat. A remake
  gives the points back. Only while you're live, and not when another prediction is running.
- The music during a game: as it is, softer or paused, also in the loading screen; back as it was after the game, and if you
  like a playlist after a defeat.
- On stream: a source in OBS with your rank (with the wins, losses and LP of today) or your KDA during a game. Only while you
  play League, always, or only during a game; hidden during “Break…” if you like. Needs OBS overlay 1.8.0.

**1.4.0** (2026-12-24)
- Emote wall: the emotes of chat over your whole screen, in a source of their own in OBS (Chat › Emote wall). They float up,
  rain down or pile up, in the size and place you choose, with a burst when many viewers use the same emote. Only from who you
  choose, at most so many from one message, only in some scenes, and not during “Break…” if you like. Needs OBS overlay 1.7.0.
- “Emotes over the screen”, a new action under Add… › Chat: such as a reward “Emote rain” with 40 at once, of the emotes you
  name, those in their message, or those used lately.
- A new alert, First-time chatter: a welcome in chat (as a reply) when somebody says something for the very first time. Also,
  if you like, a “welcome back” for somebody who was away for a while. Not for your bots, and not for a message that AutoMod
  held. Add… gives it a sound, an alert on stream or Read aloud, like every alert.
- Live on Discord: Settings › Discord posts a message in your Discord channel when your stream starts, with the title, the game
  and a picture of the stream, and changes it to “was live” when it ends. The webhook is kept encrypted on this PC.
- “Post to Discord”, a new action under Add…, with the same webhook: such as a message when a raid comes in.
- Who said something before is now kept with when (to the minute), for the welcome back.
- Auto-duck: the music goes softer while you talk, and back up after a silence (Settings › Microphone). It uses how loud your
  microphone is in OBS, so nothing is recorded, and a muted mic is never talking. A meter shows your voice, with a line to drag
  for when it counts. Only while you stream, if you like. Needs OBS overlay 1.7.0.
- Auto-duck also while sounds play: tick sources in OBS, such as the SFX channel of Wave Link, with a meter and line of their own.
- Alerts, Read aloud and auto-duck now add up when they make the music softer at the same time, and each gives back only its own.

**1.3.1** (2026-12-24)
- Fixed: turning Stream helper off stopped the plugin Twitch with an error. Now Twitch is told first that its pages here go.

**1.3.0** (2026-12-23)
- No more tabs on a page: Chat and Settings have their parts as pages in the sidebar of Settings, one level deeper (Chat › Emotes,
  Settings › League of Legends, …). Stream together has its own page under Settings.
- Twitch's settings are here: Settings › Connection, and a new group Songs with Requests, History, Rules, Who can request,
  Blocked, Questions and Messages. The plugin Twitch keeps one page that leads here.
- The window of a command has two tabs: Command (the command, its other names, who can use it, and what happens) and Settings
  (the wait, the game, what they can say instead, other chats and the counter). A short line on Command tells what's on Settings.
  Also for standard commands, with their own extras on Settings.
- Needs Music Player 1.21.6.

**1.2.0** (2026-12-23)
- Timers can go when your stream starts, when it ends, or before an ad: “When” in the window of a timer. Before an ad, use
  {minutes} (until it) and {length} (how long it takes). The tool Chat shows an ad coming, with Snooze. Twitch asks you to allow
  seeing and snoozing ads the next time you log in.
- Stream Together (a shared chat), in Settings: “My bot's answers are seen in all chats” and “Viewers in the other chats can use
  my commands”. Both off at first. Viewers of other chats are ordinary viewers here, and moderation never acts on them.
  Each command can also choose for itself, in its own window under “In other chats (Stream together)”: “Answers seen there”
  and “Can be used there”, Yes, No or As in Settings. Also for standard commands, such as !sr.
- !nowplaying for mods: turns “Tell chat when a new song starts” off and on again (or !nowplaying on, !nowplaying off).
- For the Stream Deck plugin 1.8: Plugin Action (your commands, such as !clip, Skip what is read, Stop all reading, Pause
  everything, Snooze the next ad, Shield), Skip What Is Read and Pause Everything.
- Needs Music Player 1.21.5 for the shared chat, ads and !nowplaying.

**1.1.0** (2026-12-22)
- Read aloud, with the voices of Windows: Add… › Read aloud, in a command, reward, timer or alert, such as
  “{user} says: {text}”. Nothing is read by itself. One message at a time; the music gets softer while it reads.
- Settings › Chat › Read aloud: the voices (Listen to each), a voice by the language of the message, always one, a random
  one or one for each viewer, how fast and how loud. AutoMod and your rules look at it first (refused: channel points go
  back), links and emotes are left out, “aaaaaaaa” gets short, the longest message, a wait between two, words it never says
  and words it says another way (gg = good game).
- The tool Chat shows what's read, with Skip and Stop all, and what waits. A timeout or a deleted message stops it at once,
  and mods can type !skiptts.
- “Show the message large in OBS while it's read”: it uses the source One message, large.
- “Plays on”: where the music plays, or another output, such as speakers your stream doesn't hear.
- More voices: “More voices…” downloads voices of Piper (by language, with search; 20 to 120 MB each), and Piper itself
  (22 MB) with the first one. “Choose a voice file…” adds a Piper voice file of your own (.onnx with its .onnx.json).
  They're in the list with the voices of Windows, with Listen and ✕.
- “Record your own voice…”: 146 sentences in English or Dutch, one at a time (Record, Listen, Again, Back, Next; space
  records and stops), each saved by itself with the silence around it cut off, as Piper's training reads them
  (wavs and metadata.csv). Learning the voice from them is a separate program; its voice file goes in with “Choose a voice file…”.

**1.0.2** (2026-12-21)
- A command only for a game: “Only while you play” in its window. Type a game as Twitch calls it, or more with commas between them,
  or choose the one you stream now. In other games the command and its keywords say nothing. The list shows the game with it.
- Its pages in Settings open faster: the one you open first, and the others right after it. Long lists draw faster too.

**1.0.1** (2026-12-21)
- !clip: choose how long a clip is (5 to 60 seconds; Twitch's own is 30), and an alert on stream, “… made a clip”, in the window
  of !clip. During its wait, !clip says the clip that was just made (a new text: “During the wait”). Needs Music Player 1.21.2
  for the length.
- “The message they reply to”, for One message, large and Highlight a message: a mod replies to a message in chat with your
  command, such as !show, and that message is shown on stream. Needs Music Player 1.21.2.
- A reply comes with the message it answers, in the tool Chat and on stream. Settings › Chat: “With the message a reply answers”.
- !mastery without a champion is about the champion you play right now, before the one you chose for it. For another player
  (Name#TAG) it's the one they play now, if they're in a match.

**1.0.0** (2026-12-21)
- Your own commands in chat: what they say (one of several texts if you like), other names, who can use them, and how long they wait.
- Every command in one list: !sr, !song and the others of Twitch, and !sound and the commands of Sound effects, are between your own.
  Change their name, give them other names, choose who can use them and how long they wait, and add things that happen after it worked.
- Keywords: a command can also answer when somebody says a word or a short sentence, such as “where is your discord”, anywhere in a
  message or as the whole message. At most once in 30 seconds, and not for !sr, !wrongsong, !skip and !requests.
- The texts of those commands are in their window too. Meanwhile the pages with commands and rewards of Twitch and Sound effects are hidden; they're
  back when you turn Stream helper off.
- Timers: every so many minutes, after a number of messages from viewers. Not while you're offline, during “Starting soon…” or
  “Break…”, or too soon after another timer. A timer can also wait until song requests are open.
- Rewards: all rewards on your channel are in one list, for channel points and for Bits. Song requests, skipping, sounds, and the
  Power-ups you made on Twitch yourself. Change their name, price, cooldown, how often they can be used in a stream, their
  description and what they say, and add things that happen after they worked.
- A reward for channel points can get more expensive each time it's used, also one that plays a sound or requests a song: by a number of
  points or a percentage, up to the most you choose. It goes back to its normal price with a new stream, or some minutes after the last use.
  When the points go back, the price goes back that step too.
- Make your own rewards, for points or Bits: they do the same things as a command, and viewers can type something with them.
- A reward can wait until you say that it's done, such as “Pick my shirt”. Those are on the page Rewards and in a new block for the
  player's window, with Done and Points back. They wait on Twitch too, so closing the player is fine.
- Points go back by themselves when something can't be done. Bits can't be given back, so a reward for Bits is paused then.
- A command, timer or reward can do more things, in the order you choose: say something, play a sound of Sound effects, show an alert of the
  OBS overlay, go to the next song, count, set a counter, or wait.
- Things in OBS too: show or hide a source, turn a filter on or off, go to a scene and back, play a video, change a text, mute a
  microphone, save a replay, or put a marker in the recording. And six effects that need nothing in OBS: Shake, Zoom in, Upside
  down, Black and white, Spin and Very small. Everything goes back by itself after the time you chose; effects on the same source
  wait for each other. Needs OBS overlay 1.6.0, connected with OBS (its page Scenes).
- While OBS isn't connected, or a source isn't there anymore, a reward with something in OBS gives the points back, and one for Bits
  is paused. “Put everything back in OBS” on the page Overview is there in case something stayed changed.
- “OBS: show or hide a source” can also toggle it: a command that shows it the first time and hides it the next.
- If … then … otherwise: do something only when it's true, such as “if {obs.scene} is Gameplay”. Compare texts or numbers, see if
  something is empty, or if somebody is a mod, a sub or follows you. More tests together with “and also”, and an If inside an If.
- Variables: {var.deaths}, {var.boss} and your own, for every command, timer and reward. “Set a variable” changes one (becomes, goes
  up by, goes down by), and they're kept when the player closes. They're on the tab Variables of the page Commands, where you can
  add, change and remove them, and let them go back to their start with every stream.
- More words: {1}, {2} … for the words typed after a command, {obs.scene} for the scene that's on, and {obs.live}.
- A command that a keyword starts gets the message too: {text} is the whole message, and {target} the first @name in it.
- A page Settings, with what's about all commands, timers, alerts and events together, and with League of Legends.
- League of Legends: !rank (or !elo), !champion, !mastery, !kda and !today, with texts you can change. Viewers can ask
  about other players too, such as !rank name#tag. They only answer while League is your game on Twitch, unless you choose Always.
  Choose a standard champion for !mastery, or let it be who you play now. For most of it you need a key of your own from Riot, which is free; the page Settings says how to get one.
- {lol.rank}, {lol.champion}, {lol.kda}, {lol.match} and more in every text, and in If … then.
- The list of words left in the windows is gone: type { in a text for all of them.
- Alerts on your stream for a new follower, a new sub, a resub, gifted subs, a raid, Bits and a reached goal, on the new page Alerts. They have
  their own source in OBS (OBS overlay 1.6.0), apart from the alerts of Sound effects. Choose for each how it looks, its text and its
  sound, and what happens after it: the same list as a command, such as a message or an effect in OBS. Also: only from so many
  months, Bits or viewers, and a shoutout for a raid.
- Alerts come one after another, the biggest first, and the music is softer meanwhile. A raid or many gifted subs count as one
  alert, they wait during “Break…”, and a name that Twitch's AutoMod stops is shown as “Someone”. Tick “Also show the sounds of
  Sound effects here” for one source for everything.
- Try an alert with your own amounts: in its window, “Try it with” has the name, months, subs, viewers or Bits, with quick
  numbers such as 1, 6, 12 and 24 months. Try on the page Alerts uses them too.
- Alerts show the viewer's profile picture from Twitch (each alert but the goal has a tick for it in its window: untick “Their profile picture from Twitch” for the sign). With the new Spire card (OBS overlay 1.6.0) the name is on the card's banner,
  a resub is an upgraded card (“PixelFox+”), and each alert has its own card colour.
- With the look Blocky (OBS overlay 1.6.0), gifts from 10 and Bits from 1000 get the purple “Challenge complete!”, and smaller
  amounts of Bits are counted in their slot.
- Polls and predictions of Twitch, in the tool Polls: start one, save them for later, see the votes come in, and end it or tell who won. One that
  you or a mod starts on Twitch itself is found too, also when the player was opened later. Choose what's said in chat about it, and what else
  happens once it's over. Only for Affiliates and Partners, and Twitch has to allow it once.
- !poll, !endpoll and !predict for mods and you: “!poll Which game next? | Celeste | Mario Kart World”, “!predict won 1”.
- “Start a poll” and “Start a prediction” under Add… › Polls: a command, reward or timer starts one that you saved.
- On your stream they have a source of their own (OBS overlay 1.6.0) in four looks, with a style you choose. “Add to OBS” puts it in your scene.
- “Say something in chat” with more lines: one of them at random, or all of them, one after the other.
- Events: what happened on stream, on a new page with tabs and a search. Every alert (also those that are off), rewards and sounds,
  and commands in chat if you like, with “Show again” and a shoutout for a raid. The last 500 are kept when the player closes. Also
  a block Events for the player's window, and a list in OBS (OBS overlay 1.6.0) of the last 3, 5 or 10,
  in eight looks (the button “Look…”) and with a title of your own.
- A new sub and a resub are two alerts, each with its own look, text, sound and what happens after it. A sub with Prime says so: “New sub with Prime”,
  a crown as its sign, and {plan} in your texts is Prime, Tier 1, Tier 2 or Tier 3. Prime is seen when Twitch tells about the sub in your chat.
- {last.follower}, {last.sub}, {last.gift}, {last.raid}, {last.bits} and {last.bits_amount}: who it was the last time, for every
  text, also a text in OBS.
- Counters that can start again with every stream, have a number for each game, and be shared by more commands.
- Mods can add, change and remove commands in chat, with !addcom, !editcom and !delcom. Those are in the list too: change their
  names and what they answer, or make them only for you.
- About your stream: !clip makes a clip and says its link, also in a Discord channel or another webhook if you like, with
  the name and the picture of who made it. !title and !game say
  what they are, and mods can change them. !uptime, !followage and !accountage tell how long it has been.
- For fun: !dice (also !dice 20 and !dice 2d6) and !8ball, with your own answers.
- !break starts your break and !break off ends it, for mods. !break 10 is one of 10 minutes.
- Every one of these has its own texts, and can be turned off. For clips, followers, and changing the title and game, Twitch asks you
  once to allow it: press “Allow…” on the page Commands.
- Examples to start from, and importing commands from a text or CSV file. The words of Nightbot, StreamElements and Streamer.bot are
  changed into ours.
- For the music: !pause, !play and !volume. !volume 40, !volume + and !volume - change it, up to the most you choose for your mods.
- !so sends viewers to another streamer, with what they played last, and gives Twitch's own shoutout if you like.
- Quotes: !quote says something funny from before, !quote 12 that one, and !quote mouse one with that word. Add one with !quote add (you choose who
  can), or on the new tab Quotes of the page Commands, where you can also change, remove and import them. The game and the day are added by themselves.
  {quote} says one in any text.
- Questions: viewers ask one with !ask, and they wait in the new tool Questions. Show one large on your stream, with “Question” above it, take the next
  one at random, and keep what's answered. Choose how many each viewer can have, and if they close with your stream. AutoMod and your own rules look at a question first.
  Would you rather have it for points? “Put it in the question list (!ask)” is under Add… of every command and reward.
- Moderation, on a page of its own. Your own rules for links, words and sentences, the same message again and again, spam bots,
  capitals and emotes: choose for each what happens the first time and after that (delete, warn, a timeout, and a ban for
  spam bots), what it says in chat, and what else happens. It starts in Practice: then nobody is touched, and a list shows what
  would have happened. Never for you and your mods, and not for VIPs or subs if you like.
- A new tool Moderator, in the Tools panel or its own window: messages that Twitch's AutoMod holds with Allow and Deny, what happened
  with Undo, one viewer, switches for your chat (only followers, only subs, only emotes, slow), Shield, a shoutout,
  and your counters. A sound tells you when a message is held.
- Moderation in a command, timer or reward: a timeout, a warning, deleting a message, a mode of the chat, Shield and more, under “Add…”.
  If it can't be done, such as for a mod, the reward gives the points back. {did} tells if it was done.
- !permit: a mod lets a viewer post one link.
- How strict AutoMod is, on the same page. For all of this, Twitch asks you once to allow it: press “Allow…”.
- Your chat, in a new tool Chat (in the Tools panel, its own window or a block of the player's window): badges, emotes, and subs, follows,
  raids and Bits between it. Point at a message to reply, delete it, give a timeout, or put it large on your stream; click a name
  for everything about that viewer. Type messages, commands and announcements there too.
- For you, a new tab of the page Chat: messages with your name, or a word you choose, light up in the tool, and the tool's tab counts what you haven't seen. A
  sound can tell you too, also for somebody's first message, a new question, or any message after a quiet time. The sound is off until you turn it on.
- Everything about one viewer: click a name for a note of your own (it shows as ✎ in your chat), what they said, since when they follow, how old their account
  is, in how many of your streams they were, and their requests, Bits, gifts, timeouts and warnings. The player counts those from now on, only on your computer;
  you can turn that off, or empty it for one viewer.
- The chat on your stream, with the OBS overlay 1.6.0: in four looks (Clean, Bubbles, Panel and Blocky) or your own CSS, with badges, and a
  gold highlight for who you choose. Messages you delete are gone from your stream right away. It leaves out commands, links,
  names you choose and other channels of a shared chat, and it can wait until you allow somebody's first message.
- It hides by itself when it's silent, in scenes you don't want it in, and during “Starting soon…” and “Break…” if you like.
- One message, large, is a source of its own in OBS.
- Emotes of 7TV, BetterTTV and FrankerFaceZ, each with its own switch. New ones, and those you took away, are noticed by themselves.
- Under “Add… › Chat” for a command or reward: highlight a message, one message large, and show or hide the chat. AutoMod and your own
  rules look at the message first, and you can choose to allow each one yourself. If it isn't shown, the points go back.
- “Pause everything” on the page Overview, and “Try it” in the window of each command, timer and reward.
- Needs Music Player 1.21.1.
