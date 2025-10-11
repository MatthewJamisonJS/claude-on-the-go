"""
Performance Benchmarks for Session Persistence

Measures key performance metrics:
- Session creation time
- Output persistence overhead
- Replay latency for various buffer sizes
- SQLite query performance
- Memory usage under load
"""

import asyncio
import time
import tracemalloc
from pathlib import Path

try:
    import pytest
except ImportError:
    # pytest is optional for standalone benchmarks
    class pytest:
        class mark:
            @staticmethod
            def asyncio(func):
                return func

from core.session_store import SessionStore


class PerformanceBenchmark:
    """Performance benchmarking utility."""

    def __init__(self):
        self.results = {}

    def measure(self, name: str, target_ms: float):
        """Decorator to measure execution time."""

        def decorator(func):
            async def wrapper(*args, **kwargs):
                start = time.perf_counter()
                result = await func(*args, **kwargs)
                elapsed_ms = (time.perf_counter() - start) * 1000

                status = "✅" if elapsed_ms < target_ms else "❌"
                self.results[name] = {"elapsed_ms": elapsed_ms, "target_ms": target_ms, "status": status}

                print(f"{status} {name}: {elapsed_ms:.2f}ms (target: <{target_ms}ms)")
                return result

            return wrapper

        return decorator

    def print_report(self):
        """Print formatted benchmark report."""
        print("\n" + "=" * 70)
        print("Session Persistence Performance Report")
        print("=" * 70)

        for name, data in self.results.items():
            elapsed = data["elapsed_ms"]
            target = data["target_ms"]
            status = data["status"]
            print(f"{status} {name}: {elapsed:.2f}ms (target: <{target}ms)")

        print("=" * 70)

        # Overall pass/fail
        all_passed = all(r["status"] == "✅" for r in self.results.values())
        print(f"\nOverall: {'✅ PASS' if all_passed else '❌ FAIL'}")
        print()


@pytest.mark.asyncio
async def test_session_creation_performance():
    """Benchmark session creation time."""
    benchmark = PerformanceBenchmark()

    # Use in-memory database for consistent results
    store = SessionStore(db_path=":memory:")

    @benchmark.measure("Session Creation", target_ms=100.0)
    async def create_session():
        session = await store.create_session()
        return session

    # Run benchmark
    await create_session()

    # Cleanup
    store.close()

    benchmark.print_report()


@pytest.mark.asyncio
async def test_output_persistence_overhead():
    """Benchmark output persistence overhead."""
    benchmark = PerformanceBenchmark()

    store = SessionStore(db_path=":memory:")
    session = await store.create_session()

    # Test data
    test_output = b"x" * 4096  # 4KB typical terminal output

    @benchmark.measure("Output Persistence (in-memory)", target_ms=10.0)
    async def persist_output():
        await store.save_output(session.id, test_output)

    # Run benchmark
    await persist_output()

    # Cleanup
    store.close()

    benchmark.print_report()


@pytest.mark.asyncio
async def test_replay_latency():
    """Benchmark history replay latency for various buffer sizes."""
    benchmark = PerformanceBenchmark()

    buffer_sizes = [
        (1_000_000, 500),  # 1MB
        (5_000_000, 1500),  # 5MB
        (10_000_000, 2000),  # 10MB
    ]

    for size_bytes, target_ms in buffer_sizes:
        store = SessionStore(db_path=":memory:", auto_compress=False)
        session = await store.create_session()

        # Fill session with data
        chunk_size = 4096
        chunks = size_bytes // chunk_size
        for _ in range(chunks):
            await store.save_output(session.id, b"x" * chunk_size)

        size_mb = size_bytes / 1_000_000

        @benchmark.measure(f"Replay Latency ({size_mb}MB buffer)", target_ms=target_ms)
        async def replay_history():
            history = await store.get_history(session.id)
            return history

        # Run benchmark
        await replay_history()

        # Cleanup
        store.close()

    benchmark.print_report()


@pytest.mark.asyncio
async def test_sqlite_query_performance():
    """Benchmark SQLite query performance."""
    benchmark = PerformanceBenchmark()

    # Use file-based database for realistic testing
    db_path = "/tmp/benchmark_sessions.db"
    Path(db_path).unlink(missing_ok=True)

    store = SessionStore(db_path=db_path)

    # Create test sessions
    session_ids = []
    for i in range(10):
        session = await store.create_session()
        session_ids.append(session.id)

        # Add some history
        await store.save_output(session.id, b"test data " * 100)

    @benchmark.measure("SQLite Write (batched)", target_ms=10.0)
    async def write_batch():
        # Simulate batched write
        for session_id in session_ids[:5]:
            await store.save_output(session_id, b"new data")

    @benchmark.measure("SQLite Read", target_ms=5.0)
    async def read_session():
        session = await store.get_session(session_ids[0])
        return session

    @benchmark.measure("SQLite List All Sessions", target_ms=10.0)
    async def list_sessions():
        sessions = await store.list_sessions()
        return sessions

    # Run benchmarks
    await write_batch()
    await read_session()
    await list_sessions()

    # Cleanup
    store.close()
    Path(db_path).unlink(missing_ok=True)

    benchmark.print_report()


@pytest.mark.asyncio
async def test_memory_usage_under_load():
    """Benchmark memory usage with concurrent sessions."""
    benchmark = PerformanceBenchmark()

    tracemalloc.start()

    store = SessionStore(db_path=":memory:", auto_compress=True)

    # Create 100 sessions
    session_count = 100
    session_ids = []

    for i in range(session_count):
        session = await store.create_session()
        session_ids.append(session.id)

        # Add realistic history (10KB per session = 1MB total)
        await store.save_output(session.id, b"x" * 10_000)

    # Measure memory usage
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    memory_mb = peak / 1_000_000
    target_mb = 20.0  # Target: <20MB for 100 sessions

    status = "✅" if memory_mb < target_mb else "❌"
    benchmark.results["Memory Usage (100 sessions)"] = {
        "elapsed_ms": memory_mb,
        "target_ms": target_mb,
        "status": status,
    }

    print(f"{status} Memory Usage: {memory_mb:.2f}MB/100 sessions (target: <{target_mb}MB)")

    # Cleanup
    store.close()

    benchmark.print_report()


@pytest.mark.asyncio
async def test_compression_performance():
    """Benchmark session history compression."""
    benchmark = PerformanceBenchmark()

    store = SessionStore(db_path=":memory:", auto_compress=True, compression_threshold=50_000)

    session = await store.create_session()

    # Add data until compression triggers
    data_chunk = b"Lorem ipsum dolor sit amet " * 100  # ~2.7KB
    chunks_needed = 50_000 // len(data_chunk) + 1

    @benchmark.measure("Compression (50KB threshold)", target_ms=100.0)
    async def trigger_compression():
        for _ in range(chunks_needed):
            await store.save_output(session.id, data_chunk)

    # Run benchmark
    await trigger_compression()

    # Verify compression occurred
    session_obj = await store.get_session(session.id)
    assert session_obj.compressed, "Compression did not trigger"

    # Measure decompression
    @benchmark.measure("Decompression", target_ms=50.0)
    async def decompress_history():
        history = await store.get_history(session.id)
        return history

    await decompress_history()

    # Cleanup
    store.close()

    benchmark.print_report()


@pytest.mark.asyncio
async def test_concurrent_operations():
    """Benchmark concurrent session operations."""
    benchmark = PerformanceBenchmark()

    store = SessionStore(db_path=":memory:")

    # Create multiple sessions
    sessions = []
    for _ in range(10):
        session = await store.create_session()
        sessions.append(session)

    @benchmark.measure("Concurrent Writes (10 sessions)", target_ms=50.0)
    async def concurrent_writes():
        tasks = []
        for session in sessions:
            task = store.save_output(session.id, b"concurrent data" * 100)
            tasks.append(task)

        await asyncio.gather(*tasks)

    @benchmark.measure("Concurrent Reads (10 sessions)", target_ms=30.0)
    async def concurrent_reads():
        tasks = []
        for session in sessions:
            task = store.get_history(session.id)
            tasks.append(task)

        await asyncio.gather(*tasks)

    # Run benchmarks
    await concurrent_writes()
    await concurrent_reads()

    # Cleanup
    store.close()

    benchmark.print_report()


async def run_all_benchmarks():
    """Run all benchmarks and generate comprehensive report."""
    print("\n" + "=" * 70)
    print("Running Session Persistence Performance Benchmarks")
    print("=" * 70 + "\n")

    await test_session_creation_performance()
    await test_output_persistence_overhead()
    await test_replay_latency()
    await test_sqlite_query_performance()
    await test_memory_usage_under_load()
    await test_compression_performance()
    await test_concurrent_operations()

    print("\n" + "=" * 70)
    print("All Benchmarks Complete")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    # Run all benchmarks
    asyncio.run(run_all_benchmarks())
