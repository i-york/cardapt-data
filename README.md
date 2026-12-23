# cardapt-data

Public data for the CardApt iPhone app.

- `rotating.json` — quarterly rotating bonus categories (e.g. Chase Freedom Flex, Discover it Cash Back), with
  activation deadlines and the issuer page each was checked against. The app reads this file around the start of a
  new quarter, only while it doesn't have that quarter's categories yet. The app sends nothing about its user.
- `rates.json` — card earn rates, caps, annual fees and first-year bonuses, each with the bank page it was checked against and
  the date. The app looks at this file about once a week and layers it over the rates it came with; a card that doesn't pass
  the app's checks keeps its built-in rates. `rates-reference.json` lists the card, category and store ids the file may use.
  Check a change with `python3 scripts/check_rates.py rates.json --previous <old file>` before pushing.
- `shortcuts/<name>/` — tiny pages the app's "Add to Shortcuts" buttons open (via GitHub Pages). Each shows an "Add to
  Shortcuts" button linking to the current iCloud link of a ready-made shortcut (iOS opens Shortcuts only from a
  tap, not from an automatic redirect). To replace a shortcut, share the new one from
  Shortcuts (Share → Copy iCloud Link) and change the link in that page. No app update needed.

Format: `cards.<catalog card id>.quarters[]` with `quarter` ("YYYY-Qn"), `categories` (app category ids),
`activateBy` ("YYYY-MM-DD") and `note`.
