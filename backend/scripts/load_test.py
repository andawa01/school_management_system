"""Small HTTP load test for staging or local smoke checks.

Example:
    python scripts/load_test.py --base-url http://127.0.0.1:8000 \
        --path /api/v1/health --requests 200 --concurrency 20
"""

import argparse
import asyncio
import statistics
import time

import httpx


async def run_load(
    *,
    base_url: str,
    path: str,
    requests: int,
    concurrency: int,
) -> None:
    url = base_url.rstrip("/") + path
    limits = httpx.Limits(
        max_connections=concurrency,
        max_keepalive_connections=concurrency,
    )
    latencies: list[float] = []
    errors = 0
    lock = asyncio.Lock()
    next_index = 0

    async with httpx.AsyncClient(limits=limits, timeout=15.0) as client:

        async def worker() -> None:
            nonlocal errors, next_index

            while True:
                async with lock:
                    if next_index >= requests:
                        return
                    next_index += 1

                started = time.perf_counter()
                try:
                    response = await client.get(url)
                    if response.status_code >= 400:
                        async with lock:
                            errors += 1
                    else:
                        latency = (time.perf_counter() - started) * 1000
                        async with lock:
                            latencies.append(latency)
                except httpx.HTTPError:
                    async with lock:
                        errors += 1

        started_all = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(concurrency)))
        elapsed = time.perf_counter() - started_all

    latencies.sort()
    count = len(latencies)

    def percentile(percent: float) -> float:
        if not latencies:
            return 0.0
        index = min(count - 1, int((percent / 100) * count))
        return latencies[index]

    print(f"url={url}")
    print(f"requests={requests} concurrency={concurrency} errors={errors}")
    print(f"duration_seconds={elapsed:.2f} rps={requests / elapsed:.1f}")
    mean_latency = statistics.fmean(latencies) if latencies else 0.0
    print(
        f"latency_ms p50={percentile(50):.1f} p95={percentile(95):.1f} "
        f"p99={percentile(99):.1f} mean={mean_latency:.1f}"
    )

    if errors:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a simple HTTP load test.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--path", default="/api/v1/health")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()

    asyncio.run(
        run_load(
            base_url=args.base_url,
            path=args.path,
            requests=args.requests,
            concurrency=args.concurrency,
        )
    )


if __name__ == "__main__":
    main()
