# TEKRON × VORTEX priorities

## UI upgrade order

Keep the black and gold palette, the Three.js introduction and continuous eight-second game rotation. This sequence sets the order for UI work. The tournament and deployment checklists below still apply.

1. [x] Cinematic game selection redesign — portrait artwork, responsive selection, perspective and game-specific effects.
2. [x] Interactive 3D prize pool — rotating gold trophy, ₹80,000 highlight, scroll and pointer controls.
3. [x] Hero transitions and dynamic lighting — layered transitions, pointer depth and scene-specific lighting.
4. [x] Typography and spacing overhaul — consistent display type, readable body text, numeric labels and spacing.
5. [x] Scroll animations and micro-interactions — purposeful reveals, control feedback and reduced-motion alternatives.
6. [x] Interactive festival timeline — selectable games, 29–31 January, round status and calendar links for confirmed times.
7. [x] Previous edition gallery — photo viewer, replay links, team count and champion credits. Awaiting approved media and results before publication.
8. [x] Gaming-style player dashboard — profiles, team identity, progress, invites, passes and notices.
9. [x] Cinematic page transitions — consistent transitions across tournament, account and registration screens.
10. [ ] Mobile performance and final polish — lazy portrait loading, lighter effects, touch controls and phone-width checks implemented. Physical low-end device profiling remains open.

## 1. Airdrop realism · implemented

- Detail the transport aircraft, weather the crate and add woven material to the cover and straps.
- Keep all three parachutes visible after impact. Let them roll onto their sides in overlapping semicircular folds on the ground behind the crate, to the player's right.
- Add depth to the red marker smoke. Keep the short sprint, continuous shot, full-screen reveal and lighter fallback for browsers without WebGL.
- Review the flight, landing and lid on both portrait and landscape screens.

## 2. Camera and sound design · implemented

The intro replays on every homepage reload. The 14-second intro uses a continuous camera move, recoil, focus changes, impact shake and a short sprint. Browser-generated stereo effects follow the shot. The intro requests sound by default and remembers an explicit mute. When autoplay is blocked, the top-right speaker enables synchronized audio. Skip intro is at the bottom right. Skip ends the scene and the audio together.

| Seconds | Action |
| --- | --- |
| 0–2 | Aim and fire the flare |
| 2–5 | Transport flyover and release |
| 5–8 | Parachute descent |
| 8–9.5 | Impact, sideways canopy roll and sprint |
| 9.5–11 | Lift the lid |
| 11–14 | Smoke and title reveal |

## 3. Game lobby · implemented

TEKRON 3.0 runs 29–31 January 2027 in Pune. BGMI and Free Fire each use four-player squads. KRAFTON sponsors the event. The ₹80,000 total is shared across BGMI, Free Fire and Real Cricket. Real Cricket registration stays closed pending format confirmation. Per-place awards and rankings are omitted.

## Launch checklist

Run the Django migrations. The festival migrations create three closed events and keeps legacy records outside the festival listing. Confirm fees, squad limits and registration cutoffs for each game before opening registration in the organizer console. The start field controls the registration cutoff and defaults to midnight IST on 29 January. The homepage counts down to the festival date. BGMI and Free Fire share the same three stages. Confirm round times and Free Fire maps separately. Use seed_demo only on a local SQLite test database.

## 4. TEKRON visual upgrades

Keep charcoal, ivory and gold as the base palette. Reserve character portraits for game selection, landscapes for event pages and esports photography for player access. Preserve the intro, organizer controls and registration states.

### First release

- [x] Hero — add drifting embers and changing light to the existing mist. Pause effects outside the viewport and during the intro.
- [x] Typography — draw a TEKRON 3.0 wordmark and tighten the heading hierarchy.
- [x] Game picker — expand the chosen game, add pointer depth and support touch, keyboard and reduced motion.

### Second release

- [x] Reveal confirmed prize pools with a 3D trophy and animated amounts. Keep a static fallback and leave unknown awards unpriced.
- [x] Add short page transitions that preserve browser history, focus and form submissions.
- [x] Show progress through qualifiers, semi-finals and finals using organizer-confirmed stages and dates for each game.

### Third release

- [x] Season gallery with keyboard navigation, optional replay links and verified winner captions.
- [x] Player dashboard with a squad pass per registration, private roster and match details. Approved or confirmed teams can copy their team name, event and status.
- [x] Opt-in menu effects for game selection, expandable sections and other controls.
- [x] Responsive partner wall with optional roles, logo animation and reduced-motion support.

### Content still needed

- [ ] Add approved TEKRON photos, replay URLs and verified results to the gallery.
- [ ] Add confirmed partners, approved logos and destinations.

The gallery stays hidden until configured. The partner section currently credits KRAFTON in text. See league/PUBLISHING.md for the media folder and entry format.

Check mobile and desktop layouts, keyboard navigation, reduced motion, closed and open events, and the Django suite before release.

## Phase 4 — Festival identity

- [x] Rotate between the BGMI airdrop, Free Fire island and Real Cricket stadium after the opening cinematic. Rotate continuously every eight seconds, including after manual selection. Remove the pause button and respect reduced motion for fades.
- [x] Carry amber, orange and blue accents through the corresponding game controls and tournament pages.
- [x] Refine the crosshair on pointer devices while keeping ordinary text and link cursors.
- [x] Float the navigation above the scene and compact it on scroll.
- [x] Use a shared footer with the festival wordmark, organizer, event links and configured community channels.
- [ ] Use the approved KRAFTON logo once supplied. Keep the confirmed sponsor credit and link in text until then.

## Phase 5 — Tournament experience

Match centre at /matches refreshes published fixtures, results, notices and manually ranked standings every 30 seconds. Organizers can publish from /admin/tournaments. Enter times in IST. Registration defaults to closing at the event start unless an earlier deadline is set. Keep private room credentials in match info. Automatic brackets and scoring await confirmed game formats and rules.

- [ ] Build brackets from the approved competition format for each game.
- [ ] Publish live standings with organizer-approved scoring, penalties and tie rules per game.
- [x] Add game-specific registration deadlines, countdowns and remaining slots.
- [x] Let captains invite teammates with expiring links. Check roster membership before accepting.
- [ ] Extend the existing squad pass with a downloadable version and QR verification that keeps private player data off the pass.
- [x] Collect match updates, results and organizer notices in an announcement centre.

## Phase 6 — Production readiness

- [ ] Add Google sign-in alongside existing account access.
- [ ] Verify the current payment, receipt and email flows with production settings.
- [ ] Add registration and payment analytics to the organizer console.
- [ ] Test existing duplicate-entry and capacity protections under concurrent PostgreSQL requests.
- [ ] Measure and optimize mobile performance, especially intro loading and hero images.
- [ ] Add search metadata and social sharing previews.
- [ ] Rehearse production deployment, migrations, database backups and rollback.
