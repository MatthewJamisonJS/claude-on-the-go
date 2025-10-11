"""
Performance tests for scrollback history replay.

Benchmarks:
- Replay latency for 1MB buffer
- Replay latency for 10MB buffer
- Memory usage during replay
- Target: < 2s for 10MB
"""

import asyncio
import json
import sys
import time
from typing import Optional

import psutil
import websockets
from websockets.client import WebSocketClientProtocol


class ReplayPerformanceTest:
    """Performance testing for history replay."""

    def __init__(self, backend_url: str = "ws://localhost:8000/ws"):
        self.backend_url = backend_url
        self.ws: Optional[WebSocketClientProtocol] = None
        self.session_id: Optional[str] = None

    async def connect(self, session_id: Optional[str] = None):
        """Connect to WebSocket server."""
        url = self.backend_url
        if session_id:
            url = f"{url}?session_id={session_id}"

        self.ws = await websockets.connect(url)

    async def disconnect(self):
        """Disconnect from WebSocket server."""
        if self.ws:
            await self.ws.close()
            self.ws = None

    async def send_message(self, msg_type: str, **kwargs):
        """Send a message to the server."""
        message = {"type": msg_type, **kwargs}
        msg_json = json.dumps(message)
        await self.ws.send(msg_json.encode("utf-8"))

    async def receive_message(self, timeout: float = 30.0):
        """Receive a message from the server."""
        data = await asyncio.wait_for(self.ws.recv(), timeout=timeout)

        if isinstance(data, bytes):
            data = data.decode("utf-8")

        return json.loads(data)

    async def wait_for_message_type(
        self, msg_type: str, timeout: float = 30.0
    ) -> Optional[dict]:
        """Wait for a message of a specific type."""
        start = time.time()

        while time.time() - start < timeout:
            try:
                msg = await self.receive_message(
                    timeout=timeout - (time.time() - start)
                )
                if msg.get("type") == msg_type:
                    return msg
            except asyncio.TimeoutError:
                return None

        return None

    async def generate_history(self, target_size_mb: float):
        """Generate history by sending commands that produce output."""
        print(f"[PERF] Generating ~{target_size_mb}MB of history...")

        # Connect and get session ID
        await self.connect()

        # Skip theme
        await self.wait_for_message_type("theme", timeout=5.0)

        # Get session ID
        session_msg = await self.wait_for_message_type("session", timeout=5.0)
        self.session_id = session_msg["session_id"]

        # Generate output by running commands
        # Each command produces roughly 1-2KB of output
        target_bytes = int(target_size_mb * 1024 * 1024)
        bytes_generated = 0
        command_count = 0

        # Use a command that generates substantial output
        # Example: echo a long string, or use 'yes' command with head
        while bytes_generated < target_bytes:
            # Generate ~10KB per command
            cmd = f"printf '%0.s=' {{1..10000}}\r"
            await self.send_message("input", text=cmd)
            command_count += 1

            # Estimate bytes generated (rough)
            bytes_generated += 10000

            # Brief pause to let server process
            if command_count % 10 == 0:
                await asyncio.sleep(0.1)
                print(
                    f"[PERF] Generated ~{bytes_generated / 1024 / 1024:.2f}MB "
                    f"({command_count} commands)"
                )

        # Wait for all output to be processed
        print("[PERF] Waiting for output to be processed...")
        await asyncio.sleep(2)

        print(f"[PERF] History generation complete: {command_count} commands")
        return self.session_id


async def test_replay_1mb():
    """Benchmark replay latency for 1MB buffer."""
    print("\n" + "=" * 60)
    print("TEST: 1MB History Replay Performance")
    print("=" * 60)

    test = ReplayPerformanceTest()
    process = psutil.Process()

    try:
        # Step 1: Generate 1MB of history
        session_id = await test.generate_history(target_size_mb=1.0)

        # Step 2: Disconnect
        print("[PERF] Disconnecting...")
        await test.disconnect()
        await asyncio.sleep(0.5)

        # Step 3: Measure memory before replay
        mem_before = process.memory_info().rss / 1024 / 1024  # MB

        # Step 4: Reconnect and measure replay time
        print("[PERF] Reconnecting and measuring replay time...")
        start_time = time.time()

        await test.connect(session_id=session_id)

        # Wait for session message
        await test.wait_for_message_type("session", timeout=30.0)

        # Wait for history replay
        history_msg = await test.wait_for_message_type("output", timeout=30.0)

        end_time = time.time()
        replay_latency = end_time - start_time

        # Measure memory after replay
        mem_after = process.memory_info().rss / 1024 / 1024  # MB
        mem_delta = mem_after - mem_before

        # Results
        history_size = len(history_msg.get("text", "")) if history_msg else 0
        history_mb = history_size / 1024 / 1024

        print()
        print("RESULTS:")
        print("-" * 60)
        print(f"History Size:     {history_mb:.2f} MB ({history_size:,} chars)")
        print(f"Replay Latency:   {replay_latency:.3f}s")
        print(f"Throughput:       {history_mb / replay_latency:.2f} MB/s")
        print(f"Memory Delta:     {mem_delta:+.2f} MB")
        print()

        # Pass/Fail
        passed = replay_latency < 5.0  # 1MB should replay in < 5s
        if passed:
            print(f"✓ PASS: Replay latency {replay_latency:.3f}s < 5.0s")
        else:
            print(f"✗ FAIL: Replay latency {replay_latency:.3f}s >= 5.0s")

        return {
            "size_mb": history_mb,
            "latency_s": replay_latency,
            "throughput_mbps": history_mb / replay_latency,
            "memory_delta_mb": mem_delta,
            "passed": passed,
        }

    finally:
        await test.disconnect()


async def test_replay_10mb():
    """Benchmark replay latency for 10MB buffer."""
    print("\n" + "=" * 60)
    print("TEST: 10MB History Replay Performance")
    print("=" * 60)

    test = ReplayPerformanceTest()
    process = psutil.Process()

    try:
        # Step 1: Generate 10MB of history
        session_id = await test.generate_history(target_size_mb=10.0)

        # Step 2: Disconnect
        print("[PERF] Disconnecting...")
        await test.disconnect()
        await asyncio.sleep(0.5)

        # Step 3: Measure memory before replay
        mem_before = process.memory_info().rss / 1024 / 1024  # MB

        # Step 4: Reconnect and measure replay time
        print("[PERF] Reconnecting and measuring replay time...")
        start_time = time.time()

        await test.connect(session_id=session_id)

        # Wait for session message
        await test.wait_for_message_type("session", timeout=30.0)

        # Wait for history replay
        history_msg = await test.wait_for_message_type("output", timeout=30.0)

        end_time = time.time()
        replay_latency = end_time - start_time

        # Measure memory after replay
        mem_after = process.memory_info().rss / 1024 / 1024  # MB
        mem_delta = mem_after - mem_before

        # Results
        history_size = len(history_msg.get("text", "")) if history_msg else 0
        history_mb = history_size / 1024 / 1024

        print()
        print("RESULTS:")
        print("-" * 60)
        print(f"History Size:     {history_mb:.2f} MB ({history_size:,} chars)")
        print(f"Replay Latency:   {replay_latency:.3f}s")
        print(f"Throughput:       {history_mb / replay_latency:.2f} MB/s")
        print(f"Memory Delta:     {mem_delta:+.2f} MB")
        print()

        # Pass/Fail (target: < 2s for 10MB)
        passed = replay_latency < 2.0
        if passed:
            print(f"✓ PASS: Replay latency {replay_latency:.3f}s < 2.0s")
        else:
            print(f"✗ FAIL: Replay latency {replay_latency:.3f}s >= 2.0s")

        return {
            "size_mb": history_mb,
            "latency_s": replay_latency,
            "throughput_mbps": history_mb / replay_latency,
            "memory_delta_mb": mem_delta,
            "passed": passed,
        }

    finally:
        await test.disconnect()


async def test_compressed_replay():
    """Test replay performance with compression enabled."""
    print("\n" + "=" * 60)
    print("TEST: Compressed History Replay")
    print("=" * 60)

    test = ReplayPerformanceTest()

    try:
        # Generate history (compression should kick in automatically)
        session_id = await test.generate_history(target_size_mb=5.0)

        print("[PERF] Disconnecting to allow compression...")
        await test.disconnect()

        # Wait longer to allow compression to happen
        await asyncio.sleep(2)

        # Reconnect and measure
        print("[PERF] Reconnecting to compressed session...")
        start_time = time.time()

        await test.connect(session_id=session_id)
        await test.wait_for_message_type("session", timeout=30.0)
        history_msg = await test.wait_for_message_type("output", timeout=30.0)

        end_time = time.time()
        replay_latency = end_time - start_time

        history_size = len(history_msg.get("text", "")) if history_msg else 0
        history_mb = history_size / 1024 / 1024

        print()
        print("RESULTS:")
        print("-" * 60)
        print(f"History Size:     {history_mb:.2f} MB")
        print(f"Replay Latency:   {replay_latency:.3f}s")
        print(f"Throughput:       {history_mb / replay_latency:.2f} MB/s")
        print()

        # Compressed replay should be similar speed (decompression is fast)
        passed = replay_latency < 3.0
        if passed:
            print(f"✓ PASS: Compressed replay latency {replay_latency:.3f}s < 3.0s")
        else:
            print(f"✗ FAIL: Compressed replay latency {replay_latency:.3f}s >= 3.0s")

        return {
            "size_mb": history_mb,
            "latency_s": replay_latency,
            "throughput_mbps": history_mb / replay_latency,
            "passed": passed,
        }

    finally:
        await test.disconnect()


async def run_all_tests():
    """Run all performance tests."""
    print("\n" + "=" * 60)
    print("WEBSOCKET RECONNECTION PERFORMANCE TESTS")
    print("=" * 60)
    print("Make sure the backend is running on port 8000")
    print()

    results = {}

    # Run tests
    try:
        results["1mb"] = await test_replay_1mb()
    except Exception as e:
        print(f"✗ 1MB test failed: {e}")
        results["1mb"] = {"passed": False, "error": str(e)}

    try:
        results["10mb"] = await test_replay_10mb()
    except Exception as e:
        print(f"✗ 10MB test failed: {e}")
        results["10mb"] = {"passed": False, "error": str(e)}

    try:
        results["compressed"] = await test_compressed_replay()
    except Exception as e:
        print(f"✗ Compressed test failed: {e}")
        results["compressed"] = {"passed": False, "error": str(e)}

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)

    for test_name, result in results.items():
        if result.get("passed"):
            print(f"✓ {test_name.upper()}: PASS")
            if "latency_s" in result:
                print(f"  Latency: {result['latency_s']:.3f}s")
                print(f"  Throughput: {result['throughput_mbps']:.2f} MB/s")
        else:
            print(f"✗ {test_name.upper()}: FAIL")
            if "error" in result:
                print(f"  Error: {result['error']}")

    print()

    # Overall pass/fail
    all_passed = all(r.get("passed", False) for r in results.values())
    if all_passed:
        print("🎉 ALL PERFORMANCE TESTS PASSED")
    else:
        print("❌ SOME PERFORMANCE TESTS FAILED")

    return results


if __name__ == "__main__":
    try:
        results = asyncio.run(run_all_tests())
        sys.exit(0 if all(r.get("passed", False) for r in results.values()) else 1)
    except KeyboardInterrupt:
        print("\n\nTests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nTests failed with error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
