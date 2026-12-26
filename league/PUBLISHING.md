# Tournament publishing

Edit league/public_content.json with approved, public data. Empty lists hide their sections. Use the numeric tournament ID from its detail URL as the key under tournaments. Keep match passwords and player contact details in the private organizer console. External links must use HTTPS.

Example structure for one event (replace the example before use)

```json
{
  "community": [{"name":"Discord","url":"https://example.org/invite"}],
  "sponsors": [{"name":"Example partner","url":"https://example.org/"}],
  "highlights": [{"name":"Previous finals","url":"https://example.org/highlights"}],
  "tournaments": {
    "1": {
      "awards":[{"label":"First place","value":"TBA"},{"label":"MVP","value":"TBA"}],
      "matches":[{"name":"Round 1","rows":[{"team":"Example team","kills":4,"points":10}]}]
    }
  }
}
```

Enter official total points for each team per match, including placement, kills and penalties. Use consistent unique team names. Standings sum official points and kills independently. Equal points share rank. Event rules and prizes are edited in the organizer console. Confirmation messages use the existing mail worker and SMTP settings.

## Season gallery and partner wall

Place approved images in `league/static/league/media/`. Use plain filenames with a .jpg, .jpeg, .webp, .avif, .png or .svg extension. Use only trusted SVG artwork. The gallery accepts photos, HTTPS links to clips, or a photo and a link together. Add a winner only after verifying the result. Clicking a photo opens the viewer. Clicking the title follows the link. Partners require an HTTPS destination and can use a transparent logo on a dark background. Missing logos fall back to the partner name.

Illustrative entries for the existing arrays in `public_content.json` follow. Replace the examples with approved materials before publishing.

```json
{
  "highlights": [
    {"name":"Final round","image":"finals.webp","alt":"Teams on stage","url":"https://example.org/replay","winner":"Verified squad name"}
  ],
  "sponsors": [
    {"name":"Example partner","url":"https://example.org","logo":"partner.svg","role":"Event partner"}
  ]
}
```

## Festival timeline

In the organizer console, edit the tournament's public fixtures. Use one line per confirmed match in the form `Round | Match or lobby | YYYY-MM-DD HH:MM-HH:MM`. Enter 24-hour IST times on 29, 30 or 31 January 2027. The end must be later on the same day.

Each dated line appears on the festival timeline and in Match Centre. The calendar link opens a Google Calendar draft for that match. Replacing the time range with a score removes that calendar entry from the website. Use the standings field for rankings. Plain match notes, results and undated times stay in Match Centre. Keep room codes and passwords in private match info.

## Teammate invitations

Configure PUBLIC_URL to the public website origin before sharing links. A captain opens My roster on a confirmed or approved squad, enters the teammate’s account email for an existing non-captain slot and shares the generated link privately. No email is sent automatically. Each link expires after 48 hours or at the event end, whichever comes first. The recipient signs in with the verified account and enters the original game UID. The invitation connects an account to a roster slot without changing roster names, capacity or payment status. A captain can revoke an unused link from the same panel.
