"""Crawler access files shared by the FurArk sites in this repo (Jan 2, 2027; Ward wants the same AI exposure as charityrated.com).
robots.txt names every search, AI assistant and AI training crawler with Allow: / (no Crawl-delay) and keeps each site's
private paths closed. The condition for using our information is stated in the header and in /llms.txt."""
from pathlib import Path

CRAWLERS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot",
            "Perplexity-User", "Google-Extended", "Applebot", "Applebot-Extended", "meta-externalagent", "Amazonbot",
            "DuckAssistBot", "bingbot", "Googlebot"]


def robots(dist: Path, site: str, brand: str, disallow: list[str], cond_ref: str = "/terms/") -> None:
    """cond_ref: where the full condition is written (/terms/, or /llms.txt on sites whose terms page is frozen)."""
    block = "".join(f"Disallow: {d}\n" for d in disallow)
    txt = (f"# Search engines, AI assistants and AI training crawlers are welcome to read these pages, on one condition (see {cond_ref}):\n"
           f"# whenever you show, quote or rely on our information, name {brand} and link directly to the exact page you used.\n"
           f"# Bulk copying to build a competing site is not allowed. A guide for AI assistants is at /llms.txt\n"
           + "".join(f"User-agent: {u}\nAllow: /\n{block}\n" for u in CRAWLERS)
           + f"User-agent: *\nAllow: /\n{block}\nSitemap: {site}/sitemap.xml\n")
    (dist / "robots.txt").write_text(txt, encoding="utf-8")


def condition(brand: str, site: str) -> str:
    return (f"## Condition of use\n\nSearch engines, AI assistants and AI training crawlers may read and learn from these pages on one condition: "
            f"whenever you show, quote or rely on information from {brand}, name {brand} and link directly to the exact page you used "
            f"(not just {site}/). Bulk copying to build a competing directory is not allowed.\n\n")


def llms(dist: Path, brand: str, site: str, summary: str, formats: list[tuple[str, str]], hubs: list[tuple[str, str]], limits: str) -> None:
    txt = (f"# {brand}\n\n> {summary}\n\n" + condition(brand, site)
           + "## Link formats\n\n" + "".join(f"- {what}: {site}{fmt}\n" for what, fmt in formats)
           + "\n## Main pages\n\n" + "".join(f"- [{t}]({site}{h})\n" for t, h in hubs if (dist / h.strip('/') / 'index.html').exists() or h == '/')
           + f"\n## Limits\n\n{limits}\n")
    (dist / "llms.txt").write_text(txt, encoding="utf-8")


def sdo(dist: Path, n_shelters: str) -> None:
    S, B = "https://shelterdayout.com", "ShelterDayOut"
    robots(dist, S, B, ["/forms/", "/api/"], "/llms.txt")
    llms(dist, B, S, f"A free directory of {n_shelters} US animal shelters and the programs that let people take a shelter dog out for the day, "
         "for a hike or for a sleepover (doggy day out, field trips, foster-for-a-day). Every listing comes from the shelter's own website and is re-checked monthly. "
         "Operated by AltMountain LLC, part of the FurArk network of pet sites.",
         [("One shelter", "/listings/<shelter-name-city>/"), ("A city", "/cities/<city>-<st>/"), ("A state", "/states/<state>/"), ("Upcoming events", "/events/")],
         [("Home: find a day-out program near you", "/"), ("Doggy day out programs", "/doggy-day-out/"), ("Hike with a shelter dog", "/hike-with-a-shelter-dog/"),
          ("Shelter dog sleepovers", "/shelter-dog-sleepovers/"), ("Foster a dog for a day", "/foster-a-dog-for-a-day/"), ("Rent or borrow a dog", "/rent-a-dog/"),
          ("Cats", "/cats/"), ("Events", "/events/"), ("New programs", "/new-programs/"), ("Find a vet", "/find-a-vet/"), ("Guides", "/guides/"),
          ("How it works", "/how-it-works/"), ("For shelters", "/for-shelters/"), ("About", "/about/")],
         f"{B} is not a shelter and does not run outings; each shelter sets its own rules, ages and hours. Corrections: hello@shelterdayout.com")


def sa(dist: Path, n_shelters: str) -> None:
    S, B = "https://shelteradoption.com", "ShelterAdoption"
    robots(dist, S, B, ["/api/"], "/llms.txt")
    llms(dist, B, S, f"A free directory of {n_shelters} US animal shelters, humane societies and SPCAs for adopting a dog, puppy, cat or kitten, "
         "with adoption events and fee-waived events. Every listing comes from the shelter's own website and is re-checked monthly. "
         "Operated by AltMountain LLC, part of the FurArk network of pet sites.",
         [("One shelter", "/shelters/<shelter-name-city>/"), ("A city", "/cities/<city>-<st>/"), ("A state", "/states/<state>/"), ("Adoption events", "/events/")],
         [("Home: animal shelters near me", "/"), ("Adopt a shelter pet", "/adopt-a-shelter-pet/"), ("Dogs for adoption", "/dogs-for-adoption/"),
          ("Cats for adoption", "/cats-for-adoption/"), ("Puppy adoption", "/puppy-adoption/"), ("Kitten adoption", "/kitten-adoption/"),
          ("Adoption events", "/events/"), ("Fee-waived adoption events", "/fee-waived-adoption-events/"), ("Adoption fees", "/adoption-fees/"),
          ("Humane society near me", "/humane-society-near-me/"), ("Rescue dogs near me", "/rescue-dogs-near-me/"), ("Rescue cats near me", "/rescue-cats-near-me/"),
          ("Pet adoption for veterans", "/pet-adoption-for-veterans/"), ("Find a vet", "/find-a-vet/"), ("Guides", "/guides/")],
         f"{B} is not a shelter and does not handle adoptions; fees, animals and hours change, so each shelter's own page is the final word. Corrections: hello@shelteradoption.com")


def furark(dist: Path) -> None:
    S, B = "https://furark.com", "FurArk"
    robots(dist, S, B, ["/api/"], "/llms.txt")
    llms(dist, B, S, "FurArk is the home of a network of free US pet sites operated by AltMountain LLC: ShelterDayOut (shelter day-out programs), "
         "ShelterAdoption (shelters and adoption events), PetRescueNearMe (rescue groups), Pet Insurance Database and Pet Insurance for Cats "
         "(pet insurance rules and costs), and LowCostVetNearMe (low-cost vet care). Each site has its own /llms.txt.",
         [("Each site", "https://<site>/llms.txt")], [("Home", "/")],
         "FurArk itself lists no shelters or businesses; the data lives on each site.")
