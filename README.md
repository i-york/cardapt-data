# cardapt-data

Public data for the CardApt iPhone app.

- `rotating.json` — quarterly rotating bonus categories (e.g. Chase Freedom Flex, Discover it Cash Back), with
  activation deadlines and the issuer page each was checked against. The app reads this file around the start of a
  new quarter, only while it doesn't have that quarter's categories yet. The app sends nothing about its user.
- `shortcuts/<name>/` — tiny pages the app's "Add to Shortcuts" buttons open (via GitHub Pages). Each shows an "Add to
  Shortcuts" button linking to the current iCloud link of a ready-made shortcut (iOS opens Shortcuts only from a
  tap, not from an automatic redirect). To replace a shortcut, share the new one from
  Shortcuts (Share → Copy iCloud Link) and change the link in that page. No app update needed.

Format: `cards.<catalog card id>.quarters[]` with `quarter` ("YYYY-Qn"), `categories` (app category ids),
`activateBy` ("YYYY-MM-DD") and `note`.
