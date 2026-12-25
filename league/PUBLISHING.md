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
