# TEKRON × VORTEX priorities

## 1. Airdrop realism · implemented

- Detail the transport aircraft, weather the crate and add woven material to the cover and straps.
- Keep all three parachutes visible after impact. Let them roll onto their sides in overlapping semicircular folds on the ground behind the crate, to the player's right.
- Add depth to the red marker smoke. Keep the short sprint, continuous shot, full-screen reveal and lighter fallback for browsers without WebGL.
- Review the flight, landing and lid on both portrait and landscape screens.

## 2. Camera and sound design · implemented

The 14-second intro uses a continuous camera move, recoil, focus changes, impact shake and a short sprint. Browser-generated stereo effects follow the shot. The intro requests sound by default and remembers an explicit mute. When autoplay is blocked, the top-right speaker enables synchronized audio. Skip intro is at the bottom right. Skip ends the scene and the audio together.

| Seconds | Action |
| --- | --- |
| 0–2 | Aim and fire the flare |
| 2–5 | Transport flyover and release |
| 5–8 | Parachute descent |
| 8–9.5 | Impact, sideways canopy roll and sprint |
| 9.5–11 | Lift the lid |
| 11–14 | Smoke and title reveal |

## 3. Game lobby · implemented

TEKRON 3.0 runs 30–31 January 2027 in Pune. BGMI and Free Fire each use four-player squads. The brochure lists ₹1,00,000 for BGMI. Per-place awards and rankings are omitted.

## Launch checklist

Run the Django migrations. The festival migration creates two closed events and keeps legacy records outside the festival listing. Confirm fees, squad limits and registration cutoffs for each game before opening either event in the organizer console. The start field controls the registration cutoff and defaults to midnight IST on 30 January. The homepage counts down to the festival date. Confirm Free Fire details and match times separately. Use seed_demo only on a local SQLite test database.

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

Both sections stay hidden until configured. See league/PUBLISHING.md for the media folder and entry format.

Check mobile and desktop layouts, keyboard navigation, reduced motion, closed and open events, and the Django suite before release.
