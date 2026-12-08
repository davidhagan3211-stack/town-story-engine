# What our real YouTube numbers say (2026-12-08)

Made by bot/retention.py; read by pick.py, write_prompt.md and critic.md.
> Retention curves need the YouTube Analytics permission (yt-analytics.readonly), which this login doesn't have: ranked by views until it is added.

## Lessons for the next stories

- **No retention curve exists yet, so I can't say where the biggest drop is.** `bot/retention.json` has `"analytics": false`, so there is no per-second data. `bot/lessons.md` doesn't exist. Two other limits apply:
  - Views depend partly on age. The three "worst" were posted 6–8 Dec and the best are older (`promise_door_doctor` was posted today).
  - Likes per 1k points a different way. `promise_door_doctor` has 22 likes per 1k, above most of the channel, while `hug_heavy_maze` has only 6 despite 1,733 views.
  - Treat everything below as a hypothesis from 3 vs 3 videos. Get the YouTube analytics permission before trusting any of it.

- **Change the set whenever the story changes place.** The three best use 4–6 sets each.
  - `fall_clock` uses playground, school_front, school_hall and cafeteria.
  - `promise_gold` uses school_front, dining_room, bedroom, driveway and school_hall.
  - `hug_heavy_maze` uses park and maze_gate/maze_hall.
  - `complain_cloud_snow` is all 26 beats in `north_pole`. `promise_door_doctor` is 2 sets, with 12 of its 23 beats in one maze_hall. Keep any one set to about half the beats at most.

- **Pick a rule that people already break every day, and that fires on a visible action.** The best rules are laughing at a fall, hugging, and breaking a promise. They need no setup and the first beat can show them. The worst need a world or a condition first.
  - "Complaining at Santa's workshop" is tied to a place.
  - "Staying up past bedtime" produces a teacher.
  - "Saying I promise" opens a door.
  - Make the first line about an everyday act the viewer has done, not a place or a time.

- **Open on the rule happening to a bystander, in one clear physical gag.** `fall_clock` beat 1 is a stranger (ben) running and falling at the "fall" word, with two kids laughing (joy faces) and a whoosh. It's a low wide follow shot, and the whole joke reads with the sound off. The weaker openings are calmer:
  - `complain_cloud_snow` opens with an extra (kai) in a wide north_pole shot and no sound effect.
  - `bedtime_teacher` opens on a medium shot of a teacher and Red standing.
  - Caveat: `promise_gold` has no sound effect in beat 1 and still did well, and `hug_heavy_maze` has only a late boing at word 8. The hook evidence is therefore weak.

- **Keep one rule and one fix, and explain it in one line.** `bedtime_teacher` (279 words) stacks too much:
  - a teacher appears for each minute awake;
  - each teacher deletes a room;
  - a doctor explains the cure;
  - "teach a teacher" is the fix, which turns out to be a lullaby.
  - `promise_door_doctor` (267 words) explains its rule mid-story ("a door only shuts for good when you keep the promise it came from"), then needs 7 more fixes.
  - `promise_gold` is the shortest at 164 words. Its rule and fix are one idea, "a promise kept late still counts", and it scored the best likes per 1k at 26.
  - Aim for 160–260 words with a single fix stated once.

- **End by turning the rule into the hero's habit or something the whole town does, not by giving it up.** The best three end on:
  - "I catch it" (`fall_clock`, after Nora trips on the stairs);
  - "So we all hug" (`hug_heavy_maze`);
  - "Even the late ones" (`promise_gold`).
  - The worst three end on abstaining: "I never complain… go home", "So I go to bed", "The doors stay shut". An ending that does something beats one that stops doing something.

- **Put a bystander, a crowd or a villain in the way of the fix, so it takes action rather than a quiet gesture.**
  - `fall_clock` has fifty kids slipping on marbles, and Red helps every one.
  - `hug_heavy_maze` has the mayor blocking the only exit, and the whole town hugs him.
  - `complain_cloud_snow` is solved by saying thank-yous down a row.
  - `bedtime_teacher` is solved by singing, and the teachers just fall asleep.
  - The pattern is thin evidence and `complain_cloud_snow` partly breaks it, so treat it as a lean, not a rule.

- **Don't spend effort on the cover or the camera yet.** The data doesn't separate the two groups:
  - The cover template is the same in both (Red with hands on head, plus an antagonist, plus 😱). `fall_clock` and `promise_gold` have no `cover` block and are still among the best.
  - Shot counts per beat are about 2–3 in all six.

## The numbers (best first)

| video | views | likes | comments | likes per 1k views |
|---|---|---|---|---|
| In this town, laughing at a fall costs one second | 2338 | 38 | 1 | 16 |
| Heavy Hugs | 1733 | 11 | 0 | 6 |
| Gold Teeth | 1644 | 43 | 1 | 26 |
| The Door Nobody Sees | 1335 | 25 | 0 | 19 |
| Stuck Feet | 1332 | 28 | 0 | 21 |
| Picked Last | 1302 | 21 | 0 | 16 |
| Don't Whisper | 1232 | 20 | 0 | 16 |
| Fading Out | 1191 | 18 | 1 | 15 |
| The Tattle Count | 1050 | 17 | 0 | 16 |
| Complaint Elves | 1047 | 13 | 0 | 12 |
| Lights Out | 905 | 11 | 2 | 12 |
| The Promise Door | 733 | 16 | 0 | 22 |
| The Last Slice | 0 | 0 | 0 | 0 |
| Winning Ages You | 0 | 0 | 0 | 0 |
| Five More Minutes | 0 | 0 | 0 | 0 |
| Brick Secrets | 0 | 0 | 0 | 0 |
| Shadow Walks Away | 0 | 0 | 0 | 0 |
