"""CLI interface for queuectl."""

import json
import sys
from datetime import datetime
from typing import Optional

import click

from .storage import JobStorage
from .worker import Worker
from .worker_manager import WorkerManager
from .config import ConfigManager

try:
    from .dashboard import run_dashboard
except ImportError:
    run_dashboard = None


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """queuectl - A CLI-based background job queue system."""
    pass


@cli.command()
@click.argument('job_json', type=str)
def enqueue(job_json: str):
    """Enqueue a new job.
    
    JOB_JSON: JSON string with job data (must include 'id' and 'command')
    
    Optional fields:
    - priority: Job priority (higher number = higher priority, default: 0)
    - timeout: Job timeout in seconds (default: 3600)
    - run_at: Scheduled time (ISO format or timestamp, default: now)
    - max_retries: Maximum retry attempts (default: 3)
    
    Examples:
        queuectl enqueue '{"id":"job1","command":"echo hello"}'
        queuectl enqueue '{"id":"job2","command":"sleep 5","priority":10,"timeout":10}'
        queuectl enqueue '{"id":"job3","command":"echo delayed","run_at":"2025-11-10T10:00:00Z"}'
    """
    storage = JobStorage()
    
    try:
        job_data = json.loads(job_json)
    except json.JSONDecodeError as e:
        click.echo(f"Error: Invalid JSON - {e}", err=True)
        sys.exit(1)
    
    try:
        success = storage.enqueue_job(job_data)
        if success:
            job_id = job_data['id']
            priority = job_data.get('priority', 0)
            timeout = job_data.get('timeout', 3600)
            run_at = job_data.get('run_at')
            
            msg = f"Enqueued job {job_id}"
            if priority != 0:
                msg += f" (priority: {priority})"
            if timeout != 3600:
                msg += f" (timeout: {timeout}s)"
            if run_at:
                msg += f" (scheduled: {run_at})"
            click.echo(msg)
        else:
            click.echo(f"Error: Job with id '{job_data['id']}' already exists", err=True)
            sys.exit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.group()
def worker():
    """Manage worker processes."""
    pass


@worker.command('start')
@click.option('--count', default=1, type=int, help='Number of workers to start')
def worker_start(count: int):
    """Start worker processes.
    
    Example:
        queuectl worker start --count 3
    """
    if count < 1:
        click.echo("Error: Count must be >= 1", err=True)
        sys.exit(1)
    
    manager = WorkerManager()
    manager.start_workers(count)


@worker.command('stop')
def worker_stop():
    """Stop all worker processes gracefully.
    
    Example:
        queuectl worker stop
    """
    manager = WorkerManager()
    manager.stop_workers()


@worker.command('run')
def worker_run():
    """Run a single worker (internal command, used by worker manager)."""
    import signal
    import time
    from pathlib import Path
    
    storage = JobStorage()
    manager = WorkerManager()
    worker = Worker(storage)
    stop_file = Path(manager.stop_file)
    
    def signal_handler(signum, frame):
        worker.running = False
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    # Main worker loop with stop file checking
    while worker.running:
        # Check for stop signal
        if stop_file.exists():
            worker.running = False
            break
        
        try:
            # Reset failed jobs that are ready for retry
            storage.reset_failed_jobs()
            
            # Get next pending job
            job = storage.get_next_pending_job()
            
            if job:
                worker.process_job(job)
            else:
                # No jobs available, wait before checking again
                time.sleep(1.0)
        except KeyboardInterrupt:
            worker.running = False
            break
        except Exception as e:
            # Log error but continue running
            print(f"Worker {worker.worker_id} error: {e}", file=sys.stderr)
            time.sleep(1.0)
    
    # Finish current job if any
    if worker.current_job:
        print(f"Worker {worker.worker_id} finishing current job: {worker.current_job}")


@cli.command()
def status():
    """Show queue status summary.
    
    Example:
        queuectl status
    """
    storage = JobStorage()
    manager = WorkerManager()
    
    # Get job counts by state
    summary = storage.get_job_status_summary()
    
    states = ['pending', 'processing', 'completed', 'failed', 'dead']
    for state in states:
        count = summary.get(state, 0)
        click.echo(f"{state}: {count}")
    
    # Get active worker count
    active_workers = manager.get_active_worker_count()
    click.echo(f"active_workers: {active_workers}")
    
    # Get execution stats
    try:
        stats = storage.get_execution_stats()
        if stats.get('execution_time'):
            et = stats['execution_time']
            click.echo(f"avg_execution_time: {et.get('average', 0):.2f}s")
        if stats.get('success_rate'):
            sr = stats['success_rate']
            click.echo(f"success_rate: {sr.get('rate', 0):.2f}%")
    except Exception:
        pass  # Ignore stats errors


@cli.command('list')
@click.option('--state', type=str, help='Filter jobs by state')
def list_jobs(state: Optional[str]):
    """List jobs, optionally filtered by state.
    
    Example:
        queuectl list --state pending
        queuectl list --state dead
    """
    storage = JobStorage()
    jobs = storage.list_jobs(state)
    
    for job in jobs:
        job_dict = {
            'id': job['id'],
            'command': job['command'],
            'state': job['state'],
            'attempts': job['attempts'],
            'max_retries': job['max_retries'],
            'created_at': datetime.fromtimestamp(job['created_at']).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'updated_at': datetime.fromtimestamp(job['updated_at']).strftime('%Y-%m-%dT%H:%M:%SZ')
        }
        
        # Add optional fields if present and non-default
        if 'priority' in job and job.get('priority', 0) != 0:
            job_dict['priority'] = job['priority']
        if 'timeout' in job and job.get('timeout', 3600) != 3600:
            job_dict['timeout'] = job['timeout']
        if 'run_at' in job and job.get('run_at') is not None:
            try:
                job_dict['run_at'] = datetime.fromtimestamp(job['run_at']).strftime('%Y-%m-%dT%H:%M:%SZ')
            except:
                pass
        if job.get('execution_time') is not None:
            job_dict['execution_time'] = job['execution_time']
        if job.get('error_message'):
            job_dict['error_message'] = job['error_message']
        
        click.echo(json.dumps(job_dict))


@cli.group()
def dlq():
    """Manage Dead Letter Queue."""
    pass


@dlq.command('list')
def dlq_list():
    """List all jobs in the Dead Letter Queue.
    
    Example:
        queuectl dlq list
    """
    storage = JobStorage()
    jobs = storage.list_jobs('dead')
    
    if not jobs:
        click.echo("No jobs in Dead Letter Queue")
        return
    
    for job in jobs:
        job_dict = {
            'id': job['id'],
            'command': job['command'],
            'state': job['state'],
            'attempts': job['attempts'],
            'max_retries': job['max_retries'],
            'created_at': datetime.fromtimestamp(job['created_at']).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'updated_at': datetime.fromtimestamp(job['updated_at']).strftime('%Y-%m-%dT%H:%M:%SZ')
        }
        
        # Add optional fields if present and non-default
        if 'priority' in job and job.get('priority', 0) != 0:
            job_dict['priority'] = job['priority']
        if 'timeout' in job and job.get('timeout', 3600) != 3600:
            job_dict['timeout'] = job['timeout']
        if 'run_at' in job and job.get('run_at') is not None:
            try:
                job_dict['run_at'] = datetime.fromtimestamp(job['run_at']).strftime('%Y-%m-%dT%H:%M:%SZ')
            except:
                pass
        if job.get('execution_time') is not None:
            job_dict['execution_time'] = job['execution_time']
        if job.get('error_message'):
            job_dict['error_message'] = job['error_message']
        
        click.echo(json.dumps(job_dict))


@dlq.command('retry')
@click.argument('job_id', type=str)
def dlq_retry(job_id: str):
    """Retry a job from the Dead Letter Queue.
    
    JOB_ID: The ID of the job to retry
    
    Example:
        queuectl dlq retry job1
    """
    storage = JobStorage()
    
    success = storage.retry_dlq_job(job_id)
    if success:
        click.echo(f"Retried job {job_id}")
    else:
        click.echo(f"Error: No dead job with id '{job_id}'", err=True)
        sys.exit(1)


@cli.group()
def config():
    """Manage configuration."""
    pass


@config.command('set')
@click.argument('key', type=str)
@click.argument('value', type=str)
def config_set(key: str, value: str):
    """Set a configuration value.
    
    KEY: Configuration key (max-retries, backoff-base)
    VALUE: Configuration value
    
    Example:
        queuectl config set max-retries 5
        queuectl config set backoff-base 3
    """
    storage = JobStorage()
    config_manager = ConfigManager(storage)
    
    try:
        config_manager.set(key, value)
        click.echo(f"Set {key} = {value}")
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@config.command('get')
@click.argument('key', type=str)
def config_get(key: str):
    """Get a configuration value.
    
    KEY: Configuration key (max-retries, backoff-base)
    
    Example:
        queuectl config get max-retries
    """
    storage = JobStorage()
    config_manager = ConfigManager(storage)
    
    # Normalize key
    key_map = {
        'max-retries': 'max_retries',
        'backoff-base': 'backoff_base',
        'base': 'backoff_base'
    }
    normalized_key = key_map.get(key, key)
    
    value = config_manager.get(normalized_key)
    if value is None:
        click.echo(f"Error: Configuration key '{key}' not found", err=True)
        sys.exit(1)
    else:
        click.echo(f"{key} = {value}")


@cli.command('stats')
def stats():
    """Show execution statistics and metrics.
    
    Example:
        queuectl stats
    """
    storage = JobStorage()
    
    try:
        stats_data = storage.get_execution_stats()
        
        click.echo("Execution Statistics:")
        click.echo("=" * 50)
        
        # Jobs by state
        if stats_data.get('jobs_by_state'):
            click.echo("\nJobs by State:")
            for state, count in stats_data['jobs_by_state'].items():
                click.echo(f"  {state}: {count}")
        
        # Execution time
        if stats_data.get('execution_time'):
            et = stats_data['execution_time']
            click.echo(f"\nExecution Time:")
            click.echo(f"  Average: {et.get('average', 0):.2f}s")
            click.echo(f"  Min: {et.get('min', 0):.2f}s")
            click.echo(f"  Max: {et.get('max', 0):.2f}s")
            click.echo(f"  Count: {et.get('count', 0)}")
        
        # Success rate
        if stats_data.get('success_rate'):
            sr = stats_data['success_rate']
            click.echo(f"\nSuccess Rate:")
            click.echo(f"  Completed: {sr.get('completed', 0)}")
            click.echo(f"  Failed: {sr.get('failed', 0)}")
            click.echo(f"  Total: {sr.get('total', 0)}")
            click.echo(f"  Rate: {sr.get('rate', 0):.2f}%")
        
        # Recent metrics
        if stats_data.get('recent_metrics'):
            click.echo(f"\nRecent Metrics (last hour):")
            for metric_name, metric_data in stats_data['recent_metrics'].items():
                click.echo(f"  {metric_name}: {metric_data.get('total', 0)} (count: {metric_data.get('count', 0)})")
    
    except Exception as e:
        click.echo(f"Error getting stats: {e}", err=True)
        sys.exit(1)


@cli.command('output')
@click.argument('job_id', type=str)
def job_output(job_id: str):
    """Show job output (stdout and stderr).
    
    JOB_ID: The ID of the job
    
    Example:
        queuectl output job1
    """
    storage = JobStorage()
    
    jobs = storage.list_jobs(None)
    job = next((j for j in jobs if j['id'] == job_id), None)
    
    if not job:
        click.echo(f"Error: Job '{job_id}' not found", err=True)
        sys.exit(1)
    
    click.echo(f"Job: {job_id}")
    click.echo(f"State: {job.get('state', 'unknown')}")
    click.echo("=" * 50)
    
    if job.get('stdout'):
        click.echo("\nSTDOUT:")
        click.echo("-" * 50)
        click.echo(job['stdout'])
    
    if job.get('stderr'):
        click.echo("\nSTDERR:")
        click.echo("-" * 50)
        click.echo(job['stderr'])
    
    if job.get('execution_time'):
        click.echo(f"\nExecution Time: {job['execution_time']:.2f}s")
    
    if not job.get('stdout') and not job.get('stderr'):
        click.echo("No output available for this job")


@cli.command('dashboard')
@click.option('--host', default='localhost', help='Host to bind to')
@click.option('--port', default=5000, type=int, help='Port to bind to')
@click.option('--debug', is_flag=True, help='Enable debug mode')
def dashboard(host: str, port: int, debug: bool):
    """Start web dashboard for monitoring.
    
    Example:
        queuectl dashboard
        queuectl dashboard --port 8080
        queuectl dashboard --host 0.0.0.0 --port 5000
    """
    if run_dashboard is None:
        click.echo("Error: Flask is not installed. Please install it with: pip install flask", err=True)
        sys.exit(1)
    run_dashboard(host=host, port=port, debug=debug)


if __name__ == '__main__':
    cli()

