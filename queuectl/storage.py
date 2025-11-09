"""Job storage and database operations."""

import sqlite3
import json
import time
import threading
from typing import Optional, Dict, List, Any
from contextlib import contextmanager


class JobStorage:
    """Manages job persistence using SQLite with proper locking."""
    
    def __init__(self, db_path: str = "queue.db"):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_database()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Create a new database connection with proper settings."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode for better concurrency
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn
    
    def _init_database(self):
        """Initialize database schema."""
        with self._lock:
            conn = self._get_connection()
            try:
                # Jobs table
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY,
                        command TEXT NOT NULL,
                        state TEXT NOT NULL,
                        attempts INTEGER DEFAULT 0,
                        max_retries INTEGER DEFAULT 3,
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL,
                        next_run REAL,
                        run_at REAL,
                        priority INTEGER DEFAULT 0,
                        timeout INTEGER DEFAULT 3600,
                        error_message TEXT,
                        stdout TEXT,
                        stderr TEXT,
                        execution_time REAL,
                        started_at REAL,
                        completed_at REAL
                    )
                """)
                
                # Config table
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS config (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                """)
                
                # Indexes for performance
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_state_next_run 
                    ON jobs(state, next_run)
                """)
                
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_state_created 
                    ON jobs(state, created_at)
                """)
                
                # Migrate existing database to add new columns if they don't exist
                # Check if columns exist by trying to select them
                cursor = conn.execute("PRAGMA table_info(jobs)")
                columns = [row[1] for row in cursor.fetchall()]
                
                if 'run_at' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN run_at REAL")
                    except sqlite3.OperationalError:
                        pass
                
                if 'priority' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN priority INTEGER DEFAULT 0")
                    except sqlite3.OperationalError:
                        pass
                
                if 'timeout' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN timeout INTEGER DEFAULT 3600")
                    except sqlite3.OperationalError:
                        pass
                
                # Add output logging columns
                if 'stdout' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN stdout TEXT")
                    except sqlite3.OperationalError:
                        pass
                
                if 'stderr' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN stderr TEXT")
                    except sqlite3.OperationalError:
                        pass
                
                # Add execution stats columns
                if 'execution_time' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN execution_time REAL")
                    except sqlite3.OperationalError:
                        pass
                
                if 'started_at' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN started_at REAL")
                    except sqlite3.OperationalError:
                        pass
                
                if 'completed_at' not in columns:
                    try:
                        conn.execute("ALTER TABLE jobs ADD COLUMN completed_at REAL")
                    except sqlite3.OperationalError:
                        pass
                
                # Create metrics table
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        metric_name TEXT NOT NULL,
                        metric_value REAL NOT NULL,
                        timestamp REAL NOT NULL,
                        job_id TEXT,
                        UNIQUE(metric_name, timestamp, job_id)
                    )
                """)
                
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_metrics_name_timestamp 
                    ON metrics(metric_name, timestamp)
                """)
                
                # Create indexes after migration
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_state_priority_run_at 
                    ON jobs(state, priority DESC, run_at)
                """)
                
                # Initialize default config
                defaults = {
                    'max_retries': '3',
                    'backoff_base': '2'
                }
                for key, value in defaults.items():
                    conn.execute("""
                        INSERT OR IGNORE INTO config(key, value) 
                        VALUES (?, ?)
                    """, (key, value))
                
                conn.commit()
            finally:
                conn.close()
    
    @contextmanager
    def _transaction(self):
        """Context manager for database transactions with locking."""
        with self._lock:
            conn = self._get_connection()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
    
    def enqueue_job(self, job_data: Dict[str, Any]) -> bool:
        """Add a new job to the queue."""
        job_id = job_data.get('id')
        command = job_data.get('command')
        
        if not job_id or not command:
            raise ValueError("Job must include 'id' and 'command'")
        
        now = time.time()
        max_retries = job_data.get('max_retries')
        if max_retries is None:
            max_retries = self.get_config_int('max_retries', 3)
        
        # Priority: higher number = higher priority (default: 0)
        priority = job_data.get('priority', 0)
        
        # Timeout in seconds (default: 3600 = 1 hour)
        timeout = job_data.get('timeout', 3600)
        
        # run_at: scheduled time (default: now = run immediately)
        run_at = job_data.get('run_at')
        if run_at:
            # Convert ISO format or timestamp to float
            if isinstance(run_at, str):
                try:
                    from datetime import datetime
                    run_at_dt = datetime.fromisoformat(run_at.replace('Z', '+00:00'))
                    run_at = run_at_dt.timestamp()
                except:
                    try:
                        run_at = float(run_at)
                    except:
                        run_at = now
            else:
                run_at = float(run_at)
        else:
            run_at = now
        
        # next_run is the earlier of run_at and when retry is scheduled
        next_run = run_at
        
        with self._transaction() as conn:
            try:
                conn.execute("""
                    INSERT INTO jobs (
                        id, command, state, attempts, max_retries,
                        created_at, updated_at, next_run, run_at,
                        priority, timeout
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    job_id, command, 'pending', 0, max_retries,
                    now, now, next_run, run_at, priority, timeout
                ))
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_next_pending_job(self) -> Optional[Dict[str, Any]]:
        """Get the next pending job that's ready to run (with atomic locking).
        
        Jobs are selected by:
        1. State = 'pending'
        2. next_run <= now (ready to run)
        3. run_at <= now (scheduled time has passed)
        4. Priority (higher priority first)
        5. run_at (earlier scheduled time first)
        6. created_at (FIFO for same priority)
        """
        now = time.time()
        
        # Use atomic UPDATE with WHERE clause to prevent race conditions
        # This ensures only one worker can claim a job, even across processes
        # SQLite's transaction isolation with WAL mode ensures atomicity
        # We use a retry loop to handle the case where multiple workers compete
        max_retries = 3
        for attempt in range(max_retries):
            with self._transaction() as conn:
                # Find the highest priority job that's ready to run
                # Priority: higher number = higher priority
                # Order: priority DESC, run_at ASC, created_at ASC
                cursor = conn.execute("""
                    SELECT id FROM jobs 
                    WHERE state = 'pending' 
                    AND (next_run IS NULL OR next_run <= ?)
                    AND (run_at IS NULL OR run_at <= ?)
                    ORDER BY priority DESC, run_at ASC, created_at ASC
                    LIMIT 1
                """, (now, now))
                
                row = cursor.fetchone()
                if not row:
                    # No jobs available
                    return None
                
                job_id = row[0]
                
                # Atomically update the job to processing state
                # The WHERE clause with state='pending' ensures only one worker succeeds
                cursor = conn.execute("""
                    UPDATE jobs 
                    SET state = 'processing', 
                        attempts = attempts + 1,
                        updated_at = ?
                    WHERE id = ? AND state = 'pending'
                """, (now, job_id))
                
                # Check if we successfully claimed the job
                if cursor.rowcount == 0:
                    # Another worker claimed it first, retry
                    if attempt < max_retries - 1:
                        time.sleep(0.01)  # Brief delay before retry
                        continue
                    return None
                
                # Successfully claimed the job, get full data
                cursor = conn.execute("""
                    SELECT * FROM jobs WHERE id = ?
                """, (job_id,))
                
                row = cursor.fetchone()
                if row:
                    return dict(row)
        
        return None
    
    def mark_job_completed(self, job_id: str, execution_time: Optional[float] = None,
                          stdout: Optional[str] = None, stderr: Optional[str] = None,
                          started_at: Optional[float] = None):
        """Mark a job as completed with execution stats."""
        now = time.time()
        with self._transaction() as conn:
            # Update job with completion info
            if execution_time is not None and started_at is not None:
                conn.execute("""
                    UPDATE jobs 
                    SET state = 'completed', 
                        updated_at = ?,
                        completed_at = ?,
                        execution_time = ?,
                        started_at = ?,
                        stdout = ?,
                        stderr = ?
                    WHERE id = ?
                """, (now, now, execution_time, started_at, stdout, stderr, job_id))
                
                # Record metrics
                self._record_metric(conn, 'job_completed', 1, now, job_id)
                self._record_metric(conn, 'execution_time', execution_time, now, job_id)
            else:
                conn.execute("""
                    UPDATE jobs 
                    SET state = 'completed', updated_at = ?
                    WHERE id = ?
                """, (now, job_id))
    
    def mark_job_failed(self, job_id: str, error_message: Optional[str] = None,
                       execution_time: Optional[float] = None,
                       stdout: Optional[str] = None, stderr: Optional[str] = None,
                       started_at: Optional[float] = None):
        """Mark a job as failed and schedule retry if attempts remain."""
        now = time.time()
        with self._transaction() as conn:
            # Get current job state
            cursor = conn.execute("""
                SELECT attempts, max_retries FROM jobs WHERE id = ?
            """, (job_id,))
            row = cursor.fetchone()
            
            if not row:
                return
            
            attempts = row['attempts']
            max_retries = row['max_retries']
            
            # Prepare update values
            update_fields = ["updated_at = ?", "error_message = ?"]
            update_values = [now, error_message]
            
            if execution_time is not None and started_at is not None:
                update_fields.extend(["execution_time = ?", "started_at = ?", "stdout = ?", "stderr = ?"])
                update_values.extend([execution_time, started_at, stdout, stderr])
            
            if attempts >= max_retries:
                # Move to DLQ
                update_fields.append("state = 'dead'")
                update_fields.append("completed_at = ?")
                update_values.append(now)
                update_values.append(job_id)
                
                conn.execute(f"""
                    UPDATE jobs 
                    SET {', '.join(update_fields)}
                    WHERE id = ?
                """, update_values)
                
                # Record metrics
                self._record_metric(conn, 'job_failed', 1, now, job_id)
                self._record_metric(conn, 'job_dlq', 1, now, job_id)
            else:
                # Schedule retry with exponential backoff
                backoff_base = self.get_config_int('backoff_base', 2)
                delay = backoff_base ** attempts
                retry_time = now + delay
                
                # Get original run_at to preserve scheduling
                cursor = conn.execute("SELECT run_at FROM jobs WHERE id = ?", (job_id,))
                row = cursor.fetchone()
                original_run_at = row['run_at'] if row and row['run_at'] else now
                
                # next_run is the later of retry time and original run_at
                next_run = max(retry_time, original_run_at)
                
                update_fields.append("state = 'failed'")
                update_fields.append("next_run = ?")
                update_values.append(next_run)
                update_values.append(job_id)
                
                conn.execute(f"""
                    UPDATE jobs 
                    SET {', '.join(update_fields)}
                    WHERE id = ?
                """, update_values)
                
                # Record metrics
                self._record_metric(conn, 'job_retry', 1, now, job_id)
    
    def reset_failed_jobs(self):
        """Reset failed jobs that are ready for retry to pending state."""
        now = time.time()
        with self._transaction() as conn:
            conn.execute("""
                UPDATE jobs 
                SET state = 'pending', updated_at = ?
                WHERE state = 'failed' AND next_run <= ?
            """, (now, now))
    
    def list_jobs(self, state: Optional[str] = None) -> List[Dict[str, Any]]:
        """List jobs, optionally filtered by state."""
        with self._transaction() as conn:
            if state:
                cursor = conn.execute("""
                    SELECT * FROM jobs 
                    WHERE state = ?
                    ORDER BY created_at DESC
                """, (state,))
            else:
                cursor = conn.execute("""
                    SELECT * FROM jobs 
                    ORDER BY created_at DESC
                """)
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_job_status_summary(self) -> Dict[str, int]:
        """Get count of jobs by state."""
        with self._transaction() as conn:
            cursor = conn.execute("""
                SELECT state, COUNT(*) as count 
                FROM jobs 
                GROUP BY state
            """)
            return {row['state']: row['count'] for row in cursor.fetchall()}
    
    def retry_dlq_job(self, job_id: str) -> bool:
        """Move a job from DLQ back to pending state."""
        now = time.time()
        with self._transaction() as conn:
            cursor = conn.execute("""
                UPDATE jobs 
                SET state = 'pending', 
                    attempts = 0,
                    updated_at = ?,
                    next_run = ?,
                    error_message = NULL
                WHERE id = ? AND state = 'dead'
            """, (now, now, job_id))
            
            return cursor.rowcount > 0
    
    def get_config(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get configuration value."""
        with self._transaction() as conn:
            cursor = conn.execute("""
                SELECT value FROM config WHERE key = ?
            """, (key,))
            row = cursor.fetchone()
            return row['value'] if row else default
    
    def get_config_int(self, key: str, default: int = 0) -> int:
        """Get configuration value as integer."""
        value = self.get_config(key)
        return int(value) if value else default
    
    def set_config(self, key: str, value: str):
        """Set configuration value."""
        with self._transaction() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO config(key, value) 
                VALUES (?, ?)
            """, (key, value))
    
    def _record_metric(self, conn: sqlite3.Connection, metric_name: str, 
                      metric_value: float, timestamp: float, job_id: Optional[str] = None):
        """Record a metric (internal method, assumes transaction)."""
        try:
            conn.execute("""
                INSERT OR IGNORE INTO metrics(metric_name, metric_value, timestamp, job_id)
                VALUES (?, ?, ?, ?)
            """, (metric_name, metric_value, timestamp, job_id))
        except Exception:
            pass  # Ignore errors in metrics recording
    
    def get_metrics(self, metric_name: Optional[str] = None, 
                   start_time: Optional[float] = None,
                   end_time: Optional[float] = None) -> List[Dict[str, Any]]:
        """Get metrics."""
        with self._transaction() as conn:
            query = "SELECT * FROM metrics WHERE 1=1"
            params = []
            
            if metric_name:
                query += " AND metric_name = ?"
                params.append(metric_name)
            
            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time)
            
            if end_time:
                query += " AND timestamp <= ?"
                params.append(end_time)
            
            query += " ORDER BY timestamp DESC LIMIT 1000"
            
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        with self._transaction() as conn:
            stats = {}
            
            # Total jobs by state
            cursor = conn.execute("""
                SELECT state, COUNT(*) as count FROM jobs GROUP BY state
            """)
            stats['jobs_by_state'] = {row['state']: row['count'] for row in cursor.fetchall()}
            
            # Average execution time for completed jobs
            cursor = conn.execute("""
                SELECT AVG(execution_time) as avg_time, 
                       MIN(execution_time) as min_time,
                       MAX(execution_time) as max_time,
                       COUNT(*) as count
                FROM jobs 
                WHERE state = 'completed' AND execution_time IS NOT NULL
            """)
            row = cursor.fetchone()
            if row and row['count'] > 0:
                stats['execution_time'] = {
                    'average': row['avg_time'],
                    'min': row['min_time'],
                    'max': row['max_time'],
                    'count': row['count']
                }
            
            # Success rate
            cursor = conn.execute("""
                SELECT 
                    COUNT(CASE WHEN state = 'completed' THEN 1 END) as completed,
                    COUNT(CASE WHEN state = 'dead' THEN 1 END) as failed,
                    COUNT(*) as total
                FROM jobs
            """)
            row = cursor.fetchone()
            if row and row['total'] > 0:
                stats['success_rate'] = {
                    'completed': row['completed'],
                    'failed': row['failed'],
                    'total': row['total'],
                    'rate': (row['completed'] / row['total']) * 100 if row['total'] > 0 else 0
                }
            
            # Recent metrics
            cursor = conn.execute("""
                SELECT metric_name, SUM(metric_value) as total, COUNT(*) as count
                FROM metrics
                WHERE timestamp >= ?
                GROUP BY metric_name
            """, (time.time() - 3600,))  # Last hour
            stats['recent_metrics'] = {
                row['metric_name']: {'total': row['total'], 'count': row['count']}
                for row in cursor.fetchall()
            }
            
            return stats


