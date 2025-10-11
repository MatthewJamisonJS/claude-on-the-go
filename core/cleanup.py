"""
Orphaned Session Cleanup - Utilities for cleaning up dead sessions

Detects and marks sessions as dead if their PTY process no longer exists.
"""

import os


def is_process_alive(pid: int) -> bool:
    """
    Check if a process with given PID is alive.

    Args:
        pid: Process ID to check

    Returns:
        True if process is running, False otherwise
    """
    if pid is None or pid <= 0:
        return False

    try:
        # Send signal 0 to check if process exists
        # This doesn't actually send a signal, just checks permissions
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:
        return False


async def cleanup_orphaned_sessions(session_store: "SessionStore") -> int:
    """
    Mark sessions as dead if their PTY process no longer exists.

    Args:
        session_store: SessionStore instance to clean up

    Returns:
        Number of orphaned sessions found and marked as dead
    """
    orphaned_count = 0
    sessions = await session_store.list_sessions()

    for session in sessions:
        # Only check sessions that are marked as alive with a PID
        if session.alive and session.pid:
            if not is_process_alive(session.pid):
                # Mark as dead
                session.alive = False

                # Persist to database
                if session_store.db_path != ":memory:":
                    await session_store._save_to_db(session)

                orphaned_count += 1
                print(f"[CLEANUP] Marked session {session.id} as dead (PID {session.pid} not found)")

    if orphaned_count > 0:
        print(f"[CLEANUP] Found and marked {orphaned_count} orphaned session(s)")

    return orphaned_count
