import argparse
import concurrent.futures
import time
import urllib.error
import urllib.request


def main():
    parser = argparse.ArgumentParser(
        description="Small, unauthenticated local HTTP smoke/load probe."
    )
    parser.add_argument("--url", default="http://localhost:8000/api/schema/")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    if args.requests < 1 or args.workers < 1:
        parser.error("--requests and --workers must be positive.")

    def request_once(_):
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(args.url, timeout=15) as response:
                status = response.status
                response.read(1024)
        except (urllib.error.URLError, TimeoutError) as error:
            return time.perf_counter() - started, None, type(error).__name__
        return time.perf_counter() - started, status, ""

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(request_once, range(args.requests)))
    elapsed = [duration for duration, _, _ in results]
    successes = sum(1 for _, status, _ in results if status is not None and 200 <= status < 400)
    errors = args.requests - successes

    def percentile(values, percentile):
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * percentile))]

    print(f"requests={args.requests} workers={args.workers} url={args.url}")
    print(f"successful={successes} errors={errors} p50_ms={percentile(elapsed, 0.50) * 1000:.1f}")
    print(
        f"p95_ms={percentile(elapsed, 0.95) * 1000:.1f} "
        f"p99_ms={percentile(elapsed, 0.99) * 1000:.1f}"
    )
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
