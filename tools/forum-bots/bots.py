"""
Boty grzybiarzy dla Atlasu grzybów: konta, wątki, odpowiedzi i znaleziska generowane przez lokalny LLM
(API zgodne z OpenAI, np. LM Studio). Tylko do testów na lokalnej instancji.

    python3 tools/forum-bots/bots.py                       # 30 botów, bez limitu czasu
    python3 tools/forum-bots/bots.py --bots 5 --minutes 30 --min-pause 10 --max-pause 40

Hasła botów są generowane przy pierwszym starcie i zapisywane w tools/forum-bots/.bots.json (poza gitem).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

STATE_FILE = Path(__file__).with_name(".bots.json")

SPECIES = {
    "borowik-szlachetny": ("Borowik szlachetny", 6, 10),
    "podgrzybek-brunatny": ("Podgrzybek brunatny", 7, 11),
    "kania": ("Czubajka kania", 7, 10),
    "kurka": ("Pieprznik jadalny (kurka)", 6, 10),
    "maslak-zwyczajny": ("Maślak zwyczajny", 6, 11),
    "kozlarz-babka": ("Koźlarz babka", 6, 10),
    "rydz": ("Mleczaj rydz", 8, 10),
    "opienka-miodowa": ("Opieńka miodowa", 9, 11),
    "goryczak-zolciowy": ("Goryczak żółciowy", 6, 10),
    "muchomor-czerwony": ("Muchomor czerwony", 7, 11),
    "muchomor-sromotnikowy": ("Muchomor sromotnikowy", 7, 10),
}


@dataclass
class Persona:
    user_name: str
    region: str
    lat: float
    lon: float
    style: str
    favourite: str
    troll: bool = False


PERSONAS = [
    Persona("StaryLeśnik", "Puszcza Białowieska", 52.72, 23.85, "emerytowany leśnik, rzeczowy, lubi pouczać młodszych, ostrzega przed trującymi", "borowik-szlachetny"),
    Persona("KasiaZKoszykiem", "Puszcza Kampinoska", 52.33, 20.55, "młoda mama z Warszawy, entuzjastyczna, używa emotek, pyta o przepisy", "kurka"),
    Persona("Rydzowy_Janek", "Lasy Janowskie", 50.65, 22.40, "rolnik z Lubelszczyzny, gawędziarz, pisze gwarą i z humorem", "rydz"),
    Persona("MykologAmator", "Bory Dolnośląskie", 51.40, 15.30, "student biologii, używa łacińskich nazw, sprostowuje błędy innych", "muchomor-czerwony"),
    Persona("BabciaHalina", "Bieszczady", 49.25, 22.45, "starsza pani, ciepła, dzieli się przepisami na marynaty i suszenie", "opienka-miodowa"),
    Persona("Podgrzybek88", "Bory Tucholskie", 53.75, 17.80, "kierowca TIR-a, zbiera w weekendy, krótko i konkretnie, trochę się chwali", "podgrzybek-brunatny"),
    Persona("ZielonaKania", "Puszcza Notecka", 52.75, 16.20, "fotografka przyrody, opisuje klimat lasu i światło", "kania"),
    Persona("MaślakMaster", "Puszcza Kampinoska", 52.40, 20.75, "nastolatek, pisze slangiem, rywalizuje kto więcej znalazł", "maslak-zwyczajny"),
    Persona("Sceptyk_Grzybiarz", "Bory Tucholskie", 53.60, 18.00, "zgryźliwy żartowniś: kpi z tłumów w lesie, z ich zdjęć i wielkich planów na zbiory", "kozlarz-babka", troll=True),
    Persona("KucharzLeśny", "Bieszczady", 49.40, 22.30, "kucharz z pensjonatu, wszystko sprowadza do gotowania", "borowik-szlachetny"),
    Persona("Leśna_Mama_Ania", "Puszcza Knyszyńska", 53.35, 23.25, "mama dwójki dzieci, zbiera z rodziną, ostrożna i wyczulona na bezpieczeństwo dzieci", "kurka"),
    Persona("Wędrowiec_Roman", "Roztoczański Park Narodowy", 50.55, 23.45, "turysta-piechur, opisuje trasy i to, co widział po drodze", "kozlarz-babka"),
    Persona("Kaszubski_Dziadek", "Kaszuby", 54.2, 17.9, "dziadek z Kaszub, zbiera od pokoleń, mówi o grzybach jak o skarbach", "maslak-zwyczajny"),
    Persona("Bieszczadzki_Gawedziarz", "Beskid Niski", 49.45, 21.2, "gaduła-troll: wymyśla absurdalne historie o swoich znaleziskach z wyraźnie żartobliwą puentą", "borowik-szlachetny", troll=True),
    Persona("Suszarnia_Zosia", "Bory Zielonogórskie", 52.0, 15.2, "pasjonatka suszenia i marynowania, daje rady kulinarne", "podgrzybek-brunatny"),
    Persona("Dron_Michal", "Puszcza Romincka", 54.35, 22.4, "informatyk, robi notatki z GPS i zdjęciami, ścisły w opisach", "opienka-miodowa"),
    Persona("Lowca_Muchomorow", "Gorce", 49.55, 20.1, "zapalony kolekcjoner, zna trujące gatunki i ostrzega innych", "muchomor-sromotnikowy"),
    Persona("Pani_Jadzia", "Świętokrzyski Park Narodowy", 50.85, 20.9, "emerytka z Kielc, grzeczna, z dużą wiedzą o leśnych ziołach", "rydz"),
    Persona("Wrzosowy_Piotr", "Puszcza Solska", 50.45, 23.25, "leśnik z nadleśnictwa, rzeczowy, mówi o ochronie runa", "kania"),
    Persona("Kamil_Z_Pszczyny", "Bory Stobrawskie", 50.75, 17.8, "prowokator: sarkastyczne żarty o pomyłkach innych grzybiarzy, używa słowa 'legenda' ironicznie", "kurka", troll=True),
    Persona("Hanna_Kulinarnie", "Wielkopolski Park Narodowy", 52.45, 17.1, "food blogerka, pisze o przepisach i sosach z grzybów", "borowik-szlachetny"),
    Persona("Stary_Grzybiarz_Wacek", "Kozienice", 51.65, 21.55, "siwy pan, marudzi na współczesne grzybiarstwo, mądry i życzliwy", "rydz"),
    Persona("Julka_Z_Lasu", "Lubuski Park Krajobrazowy", 52.3, 15.6, "studentka ekologii, pisze o siedliskach i mikoryzie", "podgrzybek-brunatny"),
    Persona("Zbyszek_Mazur", "Puszcza Piska", 53.55, 22.1, "rybak i grzybiarz z Mazur, mówi o pogodzie i wilgotności", "maslak-zwyczajny"),
    Persona("Mateusz_Ojcow", "Ojców", 50.2, 19.8, "wspinacz i turysta, zbiera przy szlakach, uważny na pomyłki", "kozlarz-babka"),
    Persona("Agnieszka_Jura", "Jura Krakowsko-Częstochowska", 50.4, 19.6, "fotografka, opisuje krajobraz i wilgotne zbocza", "kurka"),
    Persona("Dziadek_Sylwester", "Warmia", 53.95, 20.2, "sadownik, na grzyby chodzi po pracy, pisze prosto i szczerze", "opienka-miodowa"),
    Persona("Marta_Kuchnia_Lesna", "Bory Tucholskie", 53.8, 17.7, "szefowa kuchni w restauracji, pisze o smakach i sosach", "kania"),
    Persona("Jan_Botanik", "Puszcza Notecka", 52.7, 16.1, "emerytowany botanik, pisze z łacińskimi nazwami i dokładnością", "muchomor-czerwony"),
    Persona("Ola_Pierwszy_Raz", "Kampinos", 52.33, 20.6, "początkująca, pyta o wszystko, cieszy się każdym znaleziskiem", "kurka"),
]

CATEGORIES = ["Dyskusje", "Znaleziska", "Pytania", "Przepisy"]


@dataclass
class Bot:
    persona: Persona
    email: str
    password: str
    token: str | None = None
    user_id: str | None = None
    actions: int = field(default=0)


class Http:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")

    def call(self, method: str, path: str, body: object | None = None, token: str | None = None) -> object:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return json.loads(raw) if raw else None


class Llm:
    def __init__(self, url: str, model: str) -> None:
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.model = model

    def ask(self, system: str, prompt: str, max_tokens: int = 400) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt + " /no_think"}],
            "max_tokens": max_tokens,
            "temperature": 1.0,
            "frequency_penalty": 0.8,
            "presence_penalty": 0.5,
        }
        request = urllib.request.Request(self.url, data=json.dumps(body).encode(), method="POST")
        request.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(request, timeout=180) as response:
            content = json.loads(response.read())["choices"][0]["message"]["content"] or ""
        return re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()


def now() -> datetime:
    """Ta sama udawana data co w stosie (zmienna FAKETIME, np. "@2026-10-15 12:00:00"), inaczej prawdziwa."""
    fake = os.environ.get("FAKETIME", "").strip()
    if fake.startswith("@"):
        return datetime.strptime(fake[1:], "%Y-%m-%d %H:%M:%S")
    return datetime.now()


TROLL_RULES = (
    " You are a playful troll: you tease others with humour about their choices, mistakes and talk, "
    "but no insults, slurs, hatred, mocking appearance or private data. "
    "Never give false information about whether mushrooms are edible and never encourage anyone to eat anything. "
    "If you joke about mushrooms, make it an obvious joke."
)


def system_prompt(p: Persona) -> str:
    today = now().strftime("%d.%m.%Y")
    troll = TROLL_RULES if p.troll else ""
    return (
        f"Jesteś użytkownikiem polskiego forum grzybiarzy 'Atlas grzybów'. Twój nick: {p.user_name}. "
        f"Kim jesteś: {p.style}. Zbierasz głównie w okolicy: {p.region}. Ulubiony grzyb: {SPECIES[p.favourite][0]}. "
        f"Dzisiaj jest {today}. Grzyby to grzyby leśne (np. kurka = pieprznik jadalny). "
        "Write only in English, naturally, like a person on a forum, no headings and no markdown. Say something new: never repeat phrases or sentence structures you used before in the thread. "
        "Do not introduce yourself, do not sign off, do not mention being an AI. Be realistic about the season."
        + troll
    )


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def load_bots(count: int) -> list[Bot]:
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    bots = []
    for i, persona in enumerate(PERSONAS[:count]):
        entry = state.get(persona.user_name) or {
            "email": f"bot{i + 1:02d}@boty.atlas.pl",
            "password": secrets.token_urlsafe(12) + "A1!",
        }
        state[persona.user_name] = entry
        bots.append(Bot(persona, entry["email"], entry["password"]))
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    return bots


def sign_in(api: Http, bot: Bot) -> None:
    try:
        token = api.call("POST", "/users/auth/login", {"email": bot.email, "password": bot.password})
    except urllib.error.HTTPError as e:
        if e.code != 401:
            raise
        token = api.call(
            "POST", "/users/auth/register",
            {"email": bot.email, "userName": bot.persona.user_name, "password": bot.password},
        )
        log(f"{bot.persona.user_name}: założono konto")
    bot.token = token["accessToken"]
    bot.user_id = token["user"]["id"]


def parse_json(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def new_thread(api: Http, llm: Llm, bot: Bot) -> None:
    category = random.choice(["Dyskusje", "Dyskusje", "Pytania", "Przepisy"])
    text = llm.ask(
        system_prompt(bot.persona),
        f"Start a new thread in category '{category}'. Write the title and content in English. Return ONLY JSON: "
        '{"title": "short title (max 80 characters)", "content": "opening post, 2-5 sentences"}',
    )
    data = parse_json(text)
    if not data or not data.get("title") or not data.get("content"):
        log(f"{bot.persona.user_name}: LLM nie dał poprawnego JSON, pomijam")
        return
    result = api.call(
        "POST", "/forum/threads",
        {"title": str(data["title"])[:150], "category": category, "content": str(data["content"])[:5000]},
        bot.token,
    )
    log(f"{bot.persona.user_name}: nowy wątek [{category}] „{data['title']}” ({result['id']})")


def reply(api: Http, llm: Llm, bot: Bot) -> None:
    threads = api.call("GET", "/forum/threads")
    if not threads:
        return new_thread(api, llm, bot)
    # świeże wątki częściej, ale czasem odkopujemy starsze
    candidate = random.choice(threads[:8]) if random.random() < 0.8 else random.choice(threads)
    thread = api.call("GET", f"/forum/threads/{candidate['id']}")
    if thread["posts"][-1]["authorId"] == bot.user_id:
        return
    history = "\n\n".join(f"{p['authorName']}: {p['content']}" for p in thread["posts"][-6:])
    text = llm.ask(
        system_prompt(bot.persona),
        f"Wątek: „{thread['title']}” (kategoria {thread['category']}).\nOstatnie posty:\n{history}\n\n"
        "Write your reply in this thread in English (1-4 sentences). You may address someone by nickname. Return only the post text.",
        max_tokens=300,
    )
    if not text:
        return
    api.call("POST", f"/forum/threads/{thread['id']}/posts", {"content": text[:5000]}, bot.token)
    log(f"{bot.persona.user_name}: odpowiedź w „{thread['title']}”")


def report_finding(api: Http, llm: Llm, bot: Bot) -> None:
    month = now().month
    in_season = [k for k, (_, start, end) in SPECIES.items() if start - 1 <= month <= end + 1]
    species_id = bot.persona.favourite if bot.persona.favourite in in_season else (random.choice(in_season) if in_season else None)
    if species_id is None:
        return reply(api, llm, bot)
    name = SPECIES[species_id][0]
    note = llm.ask(
        system_prompt(bot.persona),
        f"You just found {name} near {bot.persona.region}. Write a short map note for this finding "
        "(1-2 sentences in English: how many, under which tree, what condition). Return only the text.",
        max_tokens=150,
    )
    lat = bot.persona.lat + random.uniform(-0.12, 0.12)
    lon = bot.persona.lon + random.uniform(-0.2, 0.2)
    result = api.call(
        "POST", "/map/findings",
        {"speciesId": species_id, "latitude": lat, "longitude": lon, "note": note[:1000] or None},
        bot.token,
    )
    log(f"{bot.persona.user_name}: znalezisko {name} ({lat:.3f}, {lon:.3f}) → wątek na forum ({result['id']})")


ACTIONS = [(reply, 0.6), (new_thread, 0.2), (report_finding, 0.2)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8080/api")
    parser.add_argument("--llm", default="http://192.168.31.242:7331")
    parser.add_argument("--model", default="qwen/qwen3-4b")
    parser.add_argument("--bots", type=int, default=30)
    parser.add_argument("--minutes", type=float, default=0, help="0 = bez limitu")
    parser.add_argument("--min-pause", type=float, default=3)
    parser.add_argument("--max-pause", type=float, default=15)
    args = parser.parse_args()

    api, llm = Http(args.api), Llm(args.llm, args.model)
    bots = load_bots(min(args.bots, len(PERSONAS)))
    for bot in bots:
        sign_in(api, bot)
    log(f"Zalogowano {len(bots)} botów. Start.")

    deadline = time.monotonic() + args.minutes * 60 if args.minutes else None
    while deadline is None or time.monotonic() < deadline:
        bot = random.choice(bots)
        action = random.choices([a for a, _ in ACTIONS], weights=[w for _, w in ACTIONS])[0]
        try:
            action(api, llm, bot)
            bot.actions += 1
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sign_in(api, bot)
            log(f"{bot.persona.user_name}: błąd HTTP {e.code} w {action.__name__}: {e.read()[:200]!r}")
        except Exception as e:  # noqa: BLE001 – bot ma żyć dalej
            log(f"{bot.persona.user_name}: błąd {type(e).__name__}: {e}")
        time.sleep(random.uniform(args.min_pause, args.max_pause))

    log("Koniec: " + ", ".join(f"{b.persona.user_name}={b.actions}" for b in bots))
    return 0


if __name__ == "__main__":
    sys.exit(main())
