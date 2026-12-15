# Messages from the rescue site (PetRescueNearMe)

Ward, Dec 8 2026: "you should monitor and reply the same way you do for the shelter sites". Dec 15 2026: the rescue site has
its own address, hello@petrescuenearme.com ("the email should be monitored and autorespond to fixes, sign ups etc like the
shelter sites"). The contact form, the address printed on the site's pages, and replies to the "you're listed" emails all
arrive there. It is piped into the same inbox queue as shelter mail; the server tags these items PetRescueNearMe and sends the
answer from hello@petrescuenearme.com, signed "PetRescueNearMe (a free directory run by Charity Good)". Form mail has a subject
starting `[PetRescueNearMe]` and a Reply-To of the sender.

How the inbox task treats a PetRescueNearMe item (form mail, direct mail to the address, or a reply to a "you're listed" email; same tone and privacy rules as shelter mail):
- **Fix a listing.** If the sender's address is at the rescue's own domain (the domain of the record's `url`), make the
  correction in `data/rescues/<ST>.json`, set `checked_on` to today, and reply saying what changed. If the address is not at the
  rescue's domain, check the claim against the rescue's own website first; change only what the site confirms, and say so.
- **Add a rescue.** Needs the name and an EIN or state license number. Confirm it on the IRS list or the state list; if it is
  there, add a registry row with status `todo` so the normal research writes the record (the weekly limit on new pages applies).
  If it is not on an official record, reply kindly that listings come from official records and explain how to get on one.
- **Remove a listing.** Only when asked from the rescue's own domain: set `"removed": "<date>"` on the record so it gets no page,
  and reply that it is done.
- **A rescue answering the "you're listed" email.** A thank-you needs a short warm reply. Corrections follow "Fix a listing".
  "Take us off" follows "Remove a listing" (the reply comes from the address we wrote to, so it counts as the rescue's own).
  If they say they added our link, thank them.
- **Anything about adopting or surrendering an animal.** Reply that the site lists rescues and does not handle animals, and
  point to the rescue pages for the sender's state.
- Never save a person's name, personal phone or home address in a record. Never rebuild the site from the inbox task; the
  upkeep build picks the change up.
- Only email Ward when something needs him (a legal threat, a press request, a donation question).
