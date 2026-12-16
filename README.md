# Atlas grzybów

Aplikacja dla grzybiarzy: mapa znalezisk, przewidywanie gdzie i jakich grzybów można się spodziewać
oraz forum do dyskusji i dzielenia się znaleziskami.

Projekt na przedmiot *Projektowanie usług dziedzinowych w Infrastrukturze Chmurowej*.
**Etap 2: aplikacja prawie skończona.** Działają wszystkie główne funkcje: konta i logowanie, mapa znalezisk,
atlas gatunków, predykcja z historią znalezisk i prognozą na 7 dni, forum z moderacją.

## Funkcje

- **Konta:** rejestracja, logowanie (JWT), profil z moimi znaleziskami i wątkami, zmiana hasła, rola moderatora.
- **Mapa:** znaleziska na mapie (filtr gatunku, okresu, „tylko moje”), dodawanie kliknięciem, usuwanie
  (autor lub moderator), link ze znaleziska do dyskusji na forum i z forum do punktu na mapie.
- **Atlas gatunków:** opis, jadalność, kalendarz sezonu i aktywność znalezisk dla każdego gatunku.
- **Predykcja:** siatka ~5 km nad całą Polską (~12,5 tys. komórek) na mapie z suwakiem dni (odtwarzanie, ← →):
  „Ostatnie dni” (30 dni wstecz + 7 dni prognozy, liczone w tle co 15 min, więc przewijanie nie czeka)
  i „Sezon” (każdy dzień ostatniego sezonu jako pliki statyczne). Reguła bazowa: sezon gatunku, temperatura
  z 7 dni i opady z 14 dni z Open-Meteo (prognoza albo archiwum, ~55 km, interpolowane do komórek), silnie
  poprawiana znaleziskami (jądro Gaussa σ 5 km, zasięg 15 km, waga maleje o połowę co tydzień od dnia znalezienia, po ~10 tygodniach znalezisko przestaje się liczyć). Mapa na dzień
  z przeszłości uwzględnia tylko wcześniejsze znaleziska. Prognoza dla klikniętego punktu z 7 dniami do przodu.
- **Forum:** wygląd klasycznego forum (tabele, awatary, podpisy, cytowanie [quote], szybka odpowiedź), kategorie, wyszukiwarka, „moje wątki”, edycja i usuwanie postów oraz wątków (autor lub moderator),
  automatyczne wątki z nowych znalezisk.

## Architektura

```
                    Cloudflare Tunnel (atlas.home-apps.dev)
                                   │
                         ┌─────────▼─────────┐
                         │  Bramka (YARP)    │  :8080
                         └─┬───┬───┬───┬───┬─┘
       /api/users  ────────┘   │   │   │   └──────── /  → frontend (Vue 3 + Leaflet, nginx)
       /api/forum  ────────────┘   │   └──────────── /api/prediction → Predykcja (Python/FastAPI)
       /api/map    ────────────────┘
   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
   │ Użytkownicy  │   │    Forum     │   │     Mapa     │   .NET 10, Clean Architecture
   │ JWT, konta   │   │ wątki, posty │   │ PostGIS      │
   └──────┬───────┘   └──────▲───────┘   └──────┬───────┘
          │ UserRegistered   │ FindingReported  │
          └──────────────► RabbitMQ (MassTransit 8) ◄────┘
                PostgreSQL 17 + PostGIS: osobna baza na serwis
```

| Serwis | Technologia | Odpowiada za | Endpointy (przez bramkę) |
|---|---|---|---|
| Użytkownicy | .NET 10, EF Core, JWT | rejestracja, logowanie, wydawanie tokenów, hasło | `POST /api/users/auth/register`, `POST /api/users/auth/login`, `GET /api/users/me`, `PUT /api/users/me/password` |
| Forum | .NET 10, EF Core, MassTransit | wątki, posty, moderacja, wątki z nowych znalezisk | `GET /api/forum/threads?category&q&mine`, `POST /api/forum/threads`, `GET/DELETE /api/forum/threads/{id}`, `GET /api/forum/threads/by-finding/{findingId}`, `POST /api/forum/threads/{id}/posts`, `PUT/DELETE /api/forum/threads/{id}/posts/{postId}` |
| Mapa | .NET 10, EF Core + NetTopologySuite, PostGIS | znaleziska, atlas gatunków | `GET /api/map/findings?south&west&north&east&species&days&mine&limit`, `POST /api/map/findings`, `GET/DELETE /api/map/findings/{id}`, `GET /api/map/species` |
| Predykcja | Python 3.13, FastAPI | prognoza dla punktu (z outlookiem 7 dni), warstwa szans na mapie | `GET /api/prediction/forecast?lat&lon`, `GET /api/prediction/grid?day`, `GET /api/prediction/grid/days` |
| Bramka | YARP | routing `/api/*` i frontendu | `GET /health` |

Każdy serwis ma `GET /health`. Tokeny JWT wydaje serwis Użytkownicy, a każdy serwis .NET weryfikuje je sam
(wspólny klucz `Jwt:SigningKey`).

**Przepływ zdarzeń (RabbitMQ):**

- dodanie znaleziska → Mapa publikuje `FindingReported` → Forum zakłada wątek w kategorii *Znaleziska*,
- usunięcie znaleziska → Mapa publikuje `FindingRemoved` → Forum odłącza wątek od mapy i dopisuje adnotację.

Predykcja odpytuje Mapę bezpośrednio (`MAP_API_URL`, w Dockerze `http://map-api:8080`) o znaleziska z ostatnich 2 lat.
Gdy Mapa albo Open-Meteo są niedostępne, liczy prognozę bez historii albo z klimatologii.

**Uprawnienia:** autor może edytować i usuwać swoje posty, wątki i znaleziska; moderator (rola w tokenie) wszystkie.
Konto demo jest moderatorem.

## Struktura repozytorium

```
src/
  BuildingBlocks/         wspólne klocki dla serwisów .NET
    Atlas.Kit.Domain          AppError, ErrorKind (FluentResults)
    Atlas.Kit.Application     MediatR + walidacja FluentValidation, port IIntegrationEventPublisher
    Atlas.Kit.Infrastructure  MassTransit/RabbitMQ, migracje i seedery, JwtOptions
    Atlas.Kit.Api             JWT, IEndpoint (Minimal API), ProblemDetails, OpenAPI, /health
    Atlas.Contracts           zdarzenia integracyjne (jedna wiadomość na plik)
  Services/
    Users/  Forum/  Map/  każdy: Domain → Application → Infrastructure → Api + Dockerfile
    Prediction/           FastAPI (app/), testy (tests/), Dockerfile
  Gateway/Atlas.Gateway   YARP
frontend/                 Vue 3 + Vite + TypeScript + Leaflet
tests/                    testy domeny i integracyjne API serwisów .NET, Atlas.Kit.Testing
docker/postgres/init.sql  tworzy bazy atlas_users, atlas_forum, atlas_map
```

Konwencje .NET: jeden typ na plik, warstwy Clean Architecture, jeden folder na komendę/zapytanie
(`Threads/CreateThread/CreateThreadCommand.cs`, `...Validator.cs`, `...Handler.cs`).

## Uruchomienie (wszystko w Dockerze)

```bash
cp .env.example .env        # opcjonalnie: zmień hasła i klucz JWT
docker compose up -d --build
```

- aplikacja: http://localhost:8080
- panel RabbitMQ: http://localhost:15672 (atlas / atlas)
- PostgreSQL: localhost:5432 (atlas / atlas)

Konto demo: **demo@atlas.pl / Grzybek123!** Bazy wypełniają się przykładowymi danymi przy pierwszym starcie
(11 gatunków z opisami, ~60 świeżych znalezisk i ~300 historycznych z dwóch poprzednich sezonów w polskich lasach,
kilka wątków na forum, część od konta demo). Konto demo ma stałe Id (`Atlas.Contracts.Users.DemoAccount`),
więc wpisy z seederów Forum i Mapy należą do niego. Bazę od zera odtworzysz przez `docker compose down -v`. Poza sezonem (zima) szanse na żywo są bliskie zeru, dlatego mapa otwiera się wtedy na zeszłym sezonie.

### Cache map (najpierw cache)

Wszystko, co dotyczy mapy, czyta najpierw cache na wolumenie `prediction-cache` (`/data/cache` w kontenerze),
który przeżywa restarty i przebudowy:

- `weather/<dzień>.json`: pogoda w 240 węzłach. Dni starsze niż 5 dni są ostateczne i nigdy nie są pobierane
  ponownie; świeższe i prognoza są ważne godzinę. Brakujące dni idą z Open-Meteo całymi blokami po 14 dni
  (tyle kosztuje jedno "wywołanie"), z dławieniem pod limit 600/min.
- `grids/<dzień>.json`: gotowa mapa z odciskiem znalezisk, z których powstała. Model liczy mapę **tylko przy
  chybieniu**: brak pliku, nowe/usunięte znalezisko sprzed tego dnia albo nieostateczna pogoda starsza niż godzina.
  Nie ma liczenia "na zapas" w tle.
- Znaleziska: serwis słucha zdarzeń `FindingReported`/`FindingRemoved` z RabbitMQ (kolejka
  `prediction-finding-events`). Pierwsze zdarzenie otwiera okno 1 h (`FINDING_EVENTS_DEBOUNCE_SECONDS`),
  kolejne dołączają do paczki; po oknie stan znalezisk odświeża się raz i przeliczane są tylko zapisane mapy,
  które się zmieniły. Między paczkami mapy liczą się ze stałego stanu (awaryjnie odświeżanego co 6 h).
  `/health` pokazuje oczekujące zdarzenia i godzinę zastosowania.
- HTTP: dni z ostateczną pogodą `max-age=3600`, reszta `max-age=300`, zawsze z `ETag` (odpowiedź 304).
- Gdy Open-Meteo chwilowo odmawia (limit), `/grid` odpowiada 503 z `Retry-After`, a mapa sama ponawia.

Dostępne dni: bieżący (przed czerwcem zeszłoroczny) sezon od 1.06 oraz 30 dni wstecz i 7 do przodu.
Zimny start (pusty wolumen) jest wolniejszy przy pierwszym otwarciu dnia. Opcjonalnie można zasilić cache z góry:

```bash
docker compose run --rm prediction-api python -m app.prefill                       # cały sezon (~kilka min)
docker compose run --rm prediction-api python -m app.prefill --from 2026-09-01 --to 2026-09-30
```

Kafelki mapy (OpenStreetMap) idą przez cache nginx we frontendzie (`/tiles/z/x/y.png`, wolumen `tile-cache`,
do 2 GB): każdy kafelek pobierany z OSM raz, potem z dysku; po 30 dniach odświeżany w tle, a przy awarii OSM
serwowany z kopii. Nagłówek `X-Tile-Cache` pokazuje HIT/MISS.

Wyczyszczenie cache: `docker volume rm chmury_prediction-cache chmury_tile-cache` (przy zatrzymanym stosie).

## Praca lokalna (Rider / VS Code)

1. Infrastruktura w Dockerze: `docker compose up -d postgres rabbitmq`
2. Serwisy .NET z Ridera (profile w `launchSettings.json`) albo z terminala:

   | Projekt | Port |
   |---|---|
   | `Atlas.Users.Api` | 5101 |
   | `Atlas.Forum.Api` | 5102 |
   | `Atlas.Map.Api` | 5103 |
   | `Atlas.Gateway` | 8080 |

   W trybie Development dokumentacja API jest pod `/scalar` każdego serwisu (np. http://localhost:5103/scalar).
3. Predykcja:
   ```bash
   cd src/Services/Prediction
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements-dev.txt
   uvicorn app.main:app --reload --port 5104
   ```
4. Frontend: `cd frontend && npm install && npm run dev` → http://localhost:5173 (proxy `/api` → bramka :8080)

### Testy

- `dotnet test AtlasGrzybow.slnx`: testy domeny oraz testy integracyjne API (`tests/Atlas.*.Api.Tests`).
  Integracyjne uruchamiają serwis przez `WebApplicationFactory` na prawdziwej bazie PostGIS z Testcontainers
  (wymagają działającego Dockera), a RabbitMQ zastępuje MassTransit test harness w pamięci.
  Wspólne klocki (kontener, fabryka, tokeny JWT) są w `tests/Atlas.Kit.Testing`.
- `python -m pytest` w `src/Services/Prediction`: model oraz endpointy (pogoda i historia podmienione, bez sieci).
- `npm run build` we `frontend`: kontrola typów (vue-tsc) i build.

### Migracje EF Core

Migracje stosują się same przy starcie serwisu. Nowa migracja (przykład dla Mapy):

```bash
dotnet tool restore
dotnet ef migrations add NazwaMigracji \
  --project src/Services/Map/Atlas.Map.Infrastructure \
  --startup-project src/Services/Map/Atlas.Map.Api \
  --output-dir Persistence/Migrations
```

## Boty grzybiarzy (test obciążenia i „życia” forum)

`tools/forum-bots/bots.py` uruchamia 30 botów z osobowościami (leśnik, babcia od marynat, student mykologii…),
które zakładają konta, piszą wątki, odpowiadają sobie nawzajem i dodają znaleziska na mapie. Treść generuje lokalny
LLM przez API zgodne z OpenAI (domyślnie LM Studio pod `http://192.168.31.242:7331`, model `qwen/qwen3-4b`).

```bash
python3 tools/forum-bots/bots.py                          # 30 botów, bez limitu, przerwa 3–15 s między akcjami
python3 tools/forum-bots/bots.py --bots 5 --minutes 30 --llm http://localhost:1234
```

Hasła botów powstają przy pierwszym starcie i leżą w `tools/forum-bots/.bots.json` (poza gitem). Tylko do lokalnych testów.

## Publikacja przez Cloudflare Tunnel

1. W Cloudflare Zero Trust → *Networks → Tunnels* utwórz tunel i skopiuj token.
2. Dodaj public hostname `atlas.home-apps.dev` → `http://gateway:8080`.
3. Wpisz token do `.env` (`CLOUDFLARE_TUNNEL_TOKEN=...`), zmień `JWT_SIGNING_KEY` i hasła.
4. `docker compose --profile tunnel up -d`

## Podział pracy (4 osoby)

Każdy serwis jest niezależny (własna baza, własny Dockerfile, własne testy), więc każda osoba może rozwijać
swój serwis bez konfliktów: **Użytkownicy**, **Forum**, **Mapa**, **Predykcja**. Wspólne rzeczy
(`BuildingBlocks`, `Contracts`, `docker-compose.yml`, frontend) zmieniamy przez PR z review.

## Co dalej

- Zdjęcia znalezisk i klastrowanie markerów przy dużej liczbie punktów.
- Predykcja: mapa lasów (np. Corine Land Cover) zamiast stałego siedliska bazowego tam, gdzie brak obserwacji; dane GBIF.
- Użytkownicy: refresh tokeny, zmiana nazwy (propagacja zdarzeniem do Forum i Mapy), panel nadawania roli moderatora.
- Forum: stronicowanie, powiadomienia o odpowiedziach.
- OpenTelemetry i health checki baz w `/health/ready`.
