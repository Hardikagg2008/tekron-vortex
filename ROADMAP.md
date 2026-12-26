# TEKRON × VORTEX priorities

## 1. Airdrop realism · implemented

- Detail the transport aircraft, weather the crate and add woven material to the cover and straps.
- Keep all three parachutes visible after impact. Let them roll onto their sides in overlapping semicircular folds on the ground behind the crate, to the player's right.
- Add depth to the red marker smoke. Keep the short sprint, continuous shot, full-screen reveal and lighter fallback for browsers without WebGL.
- Review the flight, landing and lid on both portrait and landscape screens.

## 2. Camera and sound design · implemented

The 14-second intro uses a continuous camera move, recoil, focus changes, impact shake and a short sprint. Browser-generated stereo effects follow the shot. Automatic playback starts muted. Play intro enables sound unless the viewer muted it. Skip ends the scene and the audio together.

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
