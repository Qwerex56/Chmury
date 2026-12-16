"""
Zdarzenia znalezisk z serwisu Mapa (RabbitMQ, MassTransit): FindingReported i FindingRemoved.

Mapy nie reagują na każde znalezisko z osobna: pierwsze zdarzenie otwiera okno DEBOUNCE_SECONDS (1 h),
wszystkie kolejne w tym oknie dołączają do tej samej paczki, a po jego końcu stan znalezisk jest
odświeżany raz i przeliczane są tylko zapisane mapy, które ta paczka faktycznie zmienia.
(Czysty debounce "godzina ciszy" przy ciągłym ruchu nie wykonałby się nigdy, dlatego okno liczy się
od pierwszego zdarzenia.)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable

log = logging.getLogger(__name__)

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://atlas:atlas@localhost:5672/")
DEBOUNCE_SECONDS = float(os.getenv("FINDING_EVENTS_DEBOUNCE_SECONDS", "3600"))
QUEUE = "prediction-finding-events"
# MassTransit publikuje każdy typ wiadomości na wymianę fanout nazwaną "<przestrzeń nazw>:<typ>".
EXCHANGES = ("Atlas.Contracts.Map:FindingReported", "Atlas.Contracts.Map:FindingRemoved")


class Debouncer:
    """Zbiera zdarzenia w paczki: jedno wywołanie `apply` najpóźniej `delay` sekund po pierwszym zdarzeniu."""

    def __init__(self, apply: Callable[[], Awaitable[object]], delay: float = DEBOUNCE_SECONDS) -> None:
        self.apply = apply
        self.delay = delay
        self.pending = 0
        self.window_opened: float | None = None
        self.applied_batches = 0
        self._task: asyncio.Task | None = None

    def note(self, kind: str) -> None:
        self.pending += 1
        if self._task is None:
            self.window_opened = time.time()
            log.info("Zdarzenie %s: zmiany w mapach za %.0f s (zbieram kolejne)", kind, self.delay)
            self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        await asyncio.sleep(self.delay)
        batch, self.pending, self.window_opened, self._task = self.pending, 0, None, None
        try:
            await self.apply()
            self.applied_batches += 1
            log.info("Zastosowano paczkę %d zdarzeń znalezisk", batch)
        except Exception:  # noqa: BLE001 – kolejne zdarzenie otworzy nowe okno; okresowe odświeżanie też to nadrobi
            log.exception("Nie udało się zastosować paczki %d zdarzeń znalezisk", batch)

    def status(self) -> dict:
        due = self.window_opened + self.delay if self.window_opened else None
        return {
            "pending_events": self.pending,
            "applies_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(due)) if due else None,
            "applied_batches": self.applied_batches,
        }


class FindingEvents:
    def __init__(self, debouncer: Debouncer) -> None:
        self.debouncer = debouncer
        self.connected = False

    async def run(self) -> None:
        """Nasłuch z automatycznym ponawianiem połączenia (RabbitMQ może wstać później niż ten serwis)."""
        import aio_pika

        while True:
            try:
                connection = await aio_pika.connect_robust(RABBITMQ_URL)
                async with connection:
                    channel = await connection.channel()
                    queue = await channel.declare_queue(QUEUE, durable=True)
                    for name in EXCHANGES:
                        exchange = await channel.declare_exchange(name, aio_pika.ExchangeType.FANOUT, durable=True)
                        await queue.bind(exchange)
                    self.connected = True
                    log.info("Nasłuchuję zdarzeń znalezisk (%s)", ", ".join(EXCHANGES))
                    async with queue.iterator() as messages:
                        async for message in messages:
                            async with message.process():
                                self.debouncer.note(_kind(message.body, message.exchange))
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("RabbitMQ niedostępny (%s), ponawiam za 10 s", exc)
            self.connected = False
            await asyncio.sleep(10)


def _kind(body: bytes, exchange: str | None) -> str:
    """Nazwa zdarzenia z koperty MassTransit (do logów); treść nie jest potrzebna, bo paczka odświeża całość."""
    try:
        types = json.loads(body).get("messageType") or []
        return types[0].rsplit(":", 1)[-1] if types else (exchange or "?")
    except (ValueError, AttributeError):
        return exchange or "?"
