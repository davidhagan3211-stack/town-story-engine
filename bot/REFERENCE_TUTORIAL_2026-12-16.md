# Owner's Roblox production tutorial (2026-12-16): what it does vs our engine

Observed from frames only (9 min, 768x432; the narration could not be transcribed here). Techniques only: never its
characters, scripts or assets.

| tutorial | ours | verdict |
|---|---|---|
| Claude Code writes everything; Blender builds characters + assets | same (Blender EEVEE, `bounce/`, 20 runners) | keep |
| Three.js animates moves, camera, light | Blender animates + renders everything | keep Blender (works, look approved) |
| Remotion: one-word pop captions | `post.build_captions`: 2-4 word phrases, spoken word yellow (owner 2026-12-08) | keep owner's style |
| BIG 3D pop-up shout words / signs in the scene ("TAXI!", "ACHOO!", "YOU GET ONE.", "I DON'T NEED A NEW COAT!") | none (signs exist on sets, no shout callouts) | ADOPT: proposed visual change 1 |
| huge face close-ups with open-mouth shock/joy for every reaction | faces + close-ups exist (variety_check >= 20 % close-ups) | ADOPT: bigger, more frequent reaction close-ups (change 2) |
| dense, colourful themed sets (music day, mayor's podium with balloons, school) | setlib sets + `life` extras | push detail per beat (change 3) |
| voice: AI narrator pitched/sped up with FFmpeg ("classic Roblox voice") | narrator used exactly as returned | owner: natural delivery first; no pitch/speed change unless asked |
| SFX + music composed in code; 3-4 renders in parallel; iterate against references | 141 CC0 SFX, ducked bed, 20-runner render, check + critic | keep |

Proposed visual changes need the owner's approval of a private comparison (existing vs proposed, new narrator)
before they are deployed.
