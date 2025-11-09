"""Worker process for executing jobs."""

import subprocess
import time
import signal
import os
import sys
from typing import Optional, Tuple
from .storage import JobStorage


class Worker:
    """Worker that processes jobs from the queue."""
    
    def __init__(self, storage: JobStorage, worker_id: Optional[str] = None):
        self.storage = storage
        self.worker_id = worker_id or f"worker-{os.getpid()}"
        self.running = True
        self.current_job: Optional[str] = None
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            self.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def _execute_command(self, command: str, timeout: int = 3600) -> Tuple[int, Optional[str], Optional[str], Optional[str]]:
        """Execute a shell command and return exit code, stdout, stderr, and error message.
        
        Args:
            command: Command to execute
            timeout: Timeout in seconds (default: 3600 = 1 hour)
        
        Returns:
            Tuple of (exit_code, stdout, stderr, error_message)
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            stdout = result.stdout or ""
            stderr = result.stderr or ""
            
            if result.returncode != 0:
                error_msg = stderr or f"Command failed with exit code {result.returncode}"
                return result.returncode, stdout, stderr, error_msg
            return 0, stdout, stderr, None
        except subprocess.TimeoutExpired as e:
            error_msg = f"Command execution timed out after {timeout} seconds"
            stdout = getattr(e, 'stdout', '') or ""
            stderr = getattr(e, 'stderr', '') or ""
            return 1, stdout, stderr, error_msg
        except Exception as e:
            error_msg = f"Error executing command: {str(e)}"
            return 1, "", "", error_msg
    
    def process_job(self, job: dict) -> bool:
        """Process a single job."""
        job_id = job['id']
        command = job['command']
        timeout = job.get('timeout', 3600)  # Get timeout from job, default 3600 seconds
        self.current_job = job_id
        
        started_at = time.time()
        
        try:
            exit_code, stdout, stderr, error_message = self._execute_command(command, timeout=timeout)
            completed_at = time.time()
            execution_time = completed_at - started_at
            
            # Limit output size (store last 10KB of each)
            max_output_size = 10240
            if stdout and len(stdout) > max_output_size:
                stdout = "... (truncated) ...\n" + stdout[-max_output_size:]
            if stderr and len(stderr) > max_output_size:
                stderr = "... (truncated) ...\n" + stderr[-max_output_size:]
            
            if exit_code == 0:
                self.storage.mark_job_completed(
                    job_id, 
                    execution_time=execution_time,
                    stdout=stdout,
                    stderr=stderr,
                    started_at=started_at
                )
                return True
            else:
                self.storage.mark_job_failed(
                    job_id, 
                    error_message=error_message,
                    execution_time=execution_time,
                    stdout=stdout,
                    stderr=stderr,
                    started_at=started_at
                )
                return False
        except Exception as e:
            completed_at = time.time()
            execution_time = completed_at - started_at
            self.storage.mark_job_failed(
                job_id, 
                error_message=f"Unexpected error: {str(e)}",
                execution_time=execution_time,
                started_at=started_at
            )
            return False
        finally:
            self.current_job = None
    
    def run(self, poll_interval: float = 1.0):
        """Main worker loop."""
        while self.running:
            try:
                # Reset failed jobs that are ready for retry
                self.storage.reset_failed_jobs()
                
                # Get next pending job
                job = self.storage.get_next_pending_job()
                
                if job:
                    self.process_job(job)
                else:
                    # No jobs available, wait before checking again
                    time.sleep(poll_interval)
            
            except KeyboardInterrupt:
                self.running = False
                break
            except Exception as e:
                # Log error but continue running
                print(f"Worker {self.worker_id} error: {e}", file=sys.stderr)
                time.sleep(poll_interval)
        
        # Finish current job if any
        if self.current_job:
            print(f"Worker {self.worker_id} finishing current job: {self.current_job}")
            # The job will remain in 'processing' state if worker is killed
            # This is acceptable as it can be manually reset if needed

