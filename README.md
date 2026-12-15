# cardapt-data

Public data for the CardApt iPhone app.

- `rotating.json` — quarterly rotating bonus categories (e.g. Chase Freedom Flex, Discover it Cash Back), with
  activation deadlines and the issuer page each was checked against. The app reads this file around the start of a
  new quarter, only while it doesn't have that quarter's categories yet. The app sends nothing about its user.

Format: `cards.<catalog card id>.quarters[]` with `quarter` ("YYYY-Qn"), `categories` (app category ids),
`activateBy` ("YYYY-MM-DD") and `note`.
