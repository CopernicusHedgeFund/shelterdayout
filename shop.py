"""Shop page for both sites (Ward, Dec 1 2026: "add a shop menu also for both sites so we can become an
affiliate later on for income for Charity Good").

Today every link is an ordinary, unpaid link to a store search. When Charity Good is accepted into an
affiliate program, set AFFILIATE below (one place) and the disclosure line changes on its own.
"""
from html import escape
from urllib.parse import quote_plus

STORE = "Chewy"
SEARCH = "https://www.chewy.com/s?query={q}"
# After approval: a function or template that wraps a store address in the program's tracking link,
# e.g. AFFILIATE = "https://partner.example/click?u={url}". Leave as None until then.
AFFILIATE = None

SECTIONS = {
    "dayout": ("For a day out with a shelter dog", "Most shelters hand you a leash and a few basics. These make the day easier.", [
        ("Collapsible water bowl", "collapsible dog water bowl", "Dogs get thirsty fast on a walk or a car ride."),
        ("Poop bags", "dog poop bags", "Bring more than you think you need."),
        ("Soft training treats", "soft dog training treats", "Small, soft treats help a nervous dog relax. Ask the shelter about allergies first."),
        ("Car seat cover", "dog car seat cover", "Keeps hair and mud off your seats."),
        ("Car harness or seat belt", "dog car seat belt harness", "Keeps the dog secure in the back seat."),
        ("Long leash", "long dog leash 15 ft", "Room to sniff at the park without going off leash."),
        ("Dog towel", "dog drying towel", "For muddy paws before the ride back."),
    ]),
    "dog": ("Bringing home a shelter dog", "The basics for the first week. Ask the shelter what food the dog is eating now.", [
        ("Crate", "dog crate", "A safe, quiet spot while your dog settles in."),
        ("Dog bed", "dog bed", "Somewhere of their own from day one."),
        ("Collar and ID tag", "dog collar id tag", "Put a tag with your phone number on before the first walk."),
        ("Harness", "no pull dog harness", "Many shelter dogs pull at first; a harness is easier on the neck."),
        ("Leash", "dog leash 6 ft", "A plain 6-foot leash is all you need."),
        ("Food and water bowls", "dog food water bowls", "Stainless steel is easy to keep clean."),
        ("Dog food", "dog food", "Start with what the shelter fed, then switch slowly over a week."),
        ("Chew toys", "dog chew toys", "Gives a stressed dog something to do."),
        ("Enzyme cleaner", "pet enzyme cleaner", "Accidents happen in the first weeks."),
    ]),
    "cat": ("Bringing home a shelter cat", "Set up one quiet room first and let your cat explore from there.", [
        ("Cat carrier", "cat carrier", "You need one to bring your cat home."),
        ("Litter box", "cat litter box", "One per cat, plus one extra if you can."),
        ("Cat litter", "cat litter", "Ask the shelter which kind your cat is used to."),
        ("Scratching post", "cat scratching post", "Saves your couch."),
        ("Cat food", "cat food", "Start with what the shelter fed, then switch slowly."),
        ("Food and water bowls", "cat food water bowls", "Wide, shallow bowls are easiest on whiskers."),
        ("Wand toy", "cat wand toy", "The quickest way to make friends with a shy cat."),
        ("Cat bed or hideaway", "cat bed cave", "Shy cats settle faster with a place to hide."),
    ]),
}
ORDER = {"dayout": ["dayout", "dog", "cat"], "adopt": ["dog", "cat", "dayout"]}

CSS = """<style>
.shop-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin:12px 0 26px}
.shop-item{background:#fff;border:2px solid #eadfce;border-radius:16px;padding:14px}
.shop-item h3{margin:0 0 6px;font-size:1.05rem}
.shop-item p{margin:0 0 10px;color:var(--muted);font-size:.95rem}
.shop-item a{font-weight:700}
.shop-note{background:#fff;border-left:5px solid var(--accent);border-radius:10px;padding:12px 14px;margin:14px 0}
</style>"""


def link(q):
    url = SEARCH.format(q=quote_plus(q))
    if AFFILIATE:
        url = AFFILIATE.format(url=quote_plus(url))
    return url


def shop_page(site, brand):
    """site: 'dayout' or 'adopt'. Returns (title, description, body html)."""
    rel = "sponsored noopener" if AFFILIATE else "nofollow noopener"
    if AFFILIATE:
        note = (f"When you buy through these links, {STORE} pays a small commission to Charity Good, the 501(c)(3) "
                f"nonprofit that runs {escape(brand)}. It costs you nothing extra and helps keep this site free.")
    else:
        note = (f"These are ordinary links to {STORE}. We don't earn anything from them today. In the future we may "
                f"earn a small commission that supports Charity Good, the nonprofit that runs {escape(brand)}, and "
                "this note will say so when that happens.")
    parts = [CSS, '<div class="crumbs"><a href="/">Home</a> / Shop</div>', "<h1>Shop: what you need for a shelter pet</h1>",
             '<p class="lede">Short, practical lists for a day out or a new pet. Buy anywhere you like, or ask your local '
             "shelter: many sell supplies or keep a wish list, and that money goes straight to the animals.</p>",
             f'<p class="shop-note">{note}</p>']
    for key in ORDER[site]:
        head, intro, items = SECTIONS[key]
        parts.append(f"<h2>{escape(head)}</h2><p>{escape(intro)}</p><div class=\"shop-grid\">")
        for name, q, why in items:
            parts.append(f'<div class="shop-item"><h3>{escape(name)}</h3><p>{escape(why)}</p>'
                         f'<a href="{escape(link(q))}" rel="{rel}" target="_blank" data-shop="{escape(q)}">Shop {escape(name.lower())} &rarr;</a></div>')
        parts.append("</div>")
    parts.append('<h2>Give instead</h2><p>Shelters always need food, blankets, towels and cleaning supplies. '
                 'Find your local shelter and check its wish list, or <a href="/#find">search shelters near you</a>.</p>')
    if site == "dayout":
        title = "Shop: Gear for a Dog Day Out and a New Shelter Pet"
        desc = "What to bring on a day out with a shelter dog, plus the basics for bringing home a shelter dog or cat: bowls, leashes, crates, litter and more."
    else:
        title = "Shop: New Pet Supplies for a Shelter Dog or Cat"
        desc = "The basics for bringing home a shelter dog or cat: crate, bed, collar and ID tag, litter box, carrier and food, plus gear for a shelter dog day out."
    return title, desc, "\n".join(parts)
