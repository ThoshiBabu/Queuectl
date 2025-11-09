"""Manager for multiple worker processes."""

import os
import sys
import subprocess
import signal
import time
import json
from pathlib import Path
from typing import List, Optional


class WorkerManager:
    """Manages multiple worker processes."""
    
    def __init__(self, pid_file: str = "workers.pid", stop_file: str = "workers.stop"):
        self.pid_file = Path(pid_file)
        self.stop_file = Path(stop_file)
    
    def _get_script_path(self) -> list:
        """Get the command to run a worker."""
        # Try to use the queuectl command if available
        try:
            # Check if queuectl is available as a command
            subprocess.run(['queuectl', '--version'], 
                         capture_output=True, 
                         timeout=2,
                         check=True)
            return ['queuectl', 'worker', 'run']
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
            # Fall back to module invocation
            python_exe = sys.executable
            return [python_exe, '-m', 'queuectl', 'worker', 'run']
    
    def start_workers(self, count: int):
        """Start multiple worker processes."""
        if self.stop_file.exists():
            self.stop_file.unlink()
        
        script_cmd = self._get_script_path()
        pids = []
        for i in range(count):
            try:
                # Start worker as a background process
                proc = subprocess.Popen(
                    script_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True
                )
                pids.append(proc.pid)
            except Exception as e:
                print(f"Failed to start worker {i+1}: {e}", file=sys.stderr)
        
        # Save PIDs
        if pids:
            self._save_pids(pids)
            print(f"Started {len(pids)} worker(s)")
        else:
            print("Failed to start any workers", file=sys.stderr)
    
    def _save_pids(self, pids: List[int]):
        """Save worker PIDs to file."""
        with open(self.pid_file, 'w') as f:
            json.dump(pids, f)
    
    def _load_pids(self) -> List[int]:
        """Load worker PIDs from file."""
        if not self.pid_file.exists():
            return []
        
        try:
            with open(self.pid_file, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    
    def stop_workers(self):
        """Stop all worker processes gracefully."""
        # Create stop file to signal workers to stop
        self.stop_file.touch()
        
        pids = self._load_pids()
        if not pids:
            print("No workers to stop")
            return
        
        # Send termination signal to all workers
        for pid in pids:
            try:
                if sys.platform == 'win32':
                    # On Windows, create stop file is enough, but we can also try taskkill
                    # The stop file signal should be sufficient
                    pass
                else:
                    os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                # Process already dead
                pass
            except Exception as e:
                print(f"Error stopping worker {pid}: {e}", file=sys.stderr)
        
        # Wait for workers to finish (graceful shutdown)
        max_wait = 30  # seconds
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            remaining = []
            for pid in pids:
                if self._is_process_alive(pid):
                    remaining.append(pid)
            
            if not remaining:
                break
            
            time.sleep(0.5)
        
        # Force kill if still running
        for pid in pids:
            if self._is_process_alive(pid):
                try:
                    if sys.platform == 'win32':
                        # On Windows, use taskkill
                        subprocess.run(['taskkill', '/F', '/PID', str(pid)], 
                                     capture_output=True, timeout=5)
                    else:
                        os.kill(pid, signal.SIGKILL)
                except Exception:
                    pass
        
        # Cleanup
        if self.pid_file.exists():
            self.pid_file.unlink()
        if self.stop_file.exists():
            self.stop_file.unlink()
        
        print("Stopped all workers")
    
    def get_active_worker_count(self) -> int:
        """Get count of currently active workers."""
        pids = self._load_pids()
        active = 0
        
        for pid in pids:
            if self._is_process_alive(pid):
                active += 1
        
        return active
    
    def _is_process_alive(self, pid: int) -> bool:
        """Check if a process is alive (cross-platform)."""
        try:
            if sys.platform == 'win32':
                # On Windows, use tasklist or try to open process handle
                import ctypes
                PROCESS_QUERY_INFORMATION = 0x0400
                handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
                if handle:
                    ctypes.windll.kernel32.CloseHandle(handle)
                    return True
                return False
            else:
                # On Unix, use kill with signal 0
                os.kill(pid, 0)
                return True
        except (ProcessLookupError, OSError, AttributeError):
            return False
    
    def check_stop_signal(self) -> bool:
        """Check if workers should stop."""
        return self.stop_file.exists()

