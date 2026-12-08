# Messages from the rescue site (PetRescueNearMe)

Ward, Dec 8 2026: the contact form delivers to hello@shelterdayout.com, and "you should monitor and reply the same way you do
for the shelter sites". The form's mail has a subject starting `[PetRescueNearMe]` and a Reply-To of the sender, so it lands in
the same inbox queue as shelter mail, and the server signs the reply "PetRescueNearMe (a free directory run by Charity Good)".

How the inbox task treats a `[PetRescueNearMe]` item (same tone and privacy rules as shelter mail):
- **Fix a listing.** If the sender's address is at the rescue's own domain (the domain of the record's `url`), make the
  correction in `data/rescues/<ST>.json`, set `checked_on` to today, and reply saying what changed. If the address is not at the
  rescue's domain, check the claim against the rescue's own website first; change only what the site confirms, and say so.
- **Add a rescue.** Needs the name and an EIN or state license number. Confirm it on the IRS list or the state list; if it is
  there, add a registry row with status `todo` so the normal research writes the record (the weekly limit on new pages applies).
  If it is not on an official record, reply kindly that listings come from official records and explain how to get on one.
- **Remove a listing.** Only when asked from the rescue's own domain: set `"removed": "<date>"` on the record so it gets no page,
  and reply that it is done.
- **Anything about adopting or surrendering an animal.** Reply that the site lists rescues and does not handle animals, and
  point to the rescue pages for the sender's state.
- Never save a person's name, personal phone or home address in a record. Never rebuild the site from the inbox task; the
  upkeep build picks the change up.
- Only email Ward when something needs him (a legal threat, a press request, a donation question).
