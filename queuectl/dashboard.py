"""Web dashboard for monitoring queuectl."""

import json
import time
from datetime import datetime
from flask import Flask, jsonify, render_template_string
from .storage import JobStorage
from .worker_manager import WorkerManager


# HTML template for the dashboard
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>queuectl Dashboard</title>
    <meta http-equiv="refresh" content="5">
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        h1 {
            color: #333;
            border-bottom: 3px solid #4CAF50;
            padding-bottom: 10px;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }
        .stat-card {
            background: #f9f9f9;
            padding: 15px;
            border-radius: 5px;
            border-left: 4px solid #4CAF50;
        }
        .stat-card h3 {
            margin: 0 0 10px 0;
            color: #666;
            font-size: 14px;
        }
        .stat-card .value {
            font-size: 32px;
            font-weight: bold;
            color: #333;
        }
        .jobs-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }
        .jobs-table th,
        .jobs-table td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        .jobs-table th {
            background-color: #4CAF50;
            color: white;
        }
        .jobs-table tr:hover {
            background-color: #f5f5f5;
        }
        .state-badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: bold;
        }
        .state-pending { background-color: #ffc107; color: #000; }
        .state-processing { background-color: #2196F3; color: white; }
        .state-completed { background-color: #4CAF50; color: white; }
        .state-failed { background-color: #ff9800; color: white; }
        .state-dead { background-color: #f44336; color: white; }
        .refresh-info {
            text-align: right;
            color: #666;
            font-size: 12px;
            margin-top: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>queuectl Dashboard</h1>
        
        <div class="stats-grid">
            <div class="stat-card">
                <h3>Pending Jobs</h3>
                <div class="value">{{ stats.pending }}</div>
            </div>
            <div class="stat-card">
                <h3>Processing</h3>
                <div class="value">{{ stats.processing }}</div>
            </div>
            <div class="stat-card">
                <h3>Completed</h3>
                <div class="value">{{ stats.completed }}</div>
            </div>
            <div class="stat-card">
                <h3>Failed</h3>
                <div class="value">{{ stats.failed }}</div>
            </div>
            <div class="stat-card">
                <h3>Dead (DLQ)</h3>
                <div class="value">{{ stats.dead }}</div>
            </div>
            <div class="stat-card">
                <h3>Active Workers</h3>
                <div class="value">{{ stats.active_workers }}</div>
            </div>
            <div class="stat-card">
                <h3>Success Rate</h3>
                <div class="value">{{ stats.success_rate }}%</div>
            </div>
            <div class="stat-card">
                <h3>Avg Execution Time</h3>
                <div class="value">{{ stats.avg_time }}s</div>
            </div>
        </div>
        
        <h2>Recent Jobs</h2>
        <table class="jobs-table">
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Command</th>
                    <th>State</th>
                    <th>Priority</th>
                    <th>Attempts</th>
                    <th>Execution Time</th>
                    <th>Created At</th>
                </tr>
            </thead>
            <tbody>
                {% for job in jobs %}
                <tr>
                    <td>{{ job.id }}</td>
                    <td><code>{{ job.command[:50] }}{% if job.command|length > 50 %}...{% endif %}</code></td>
                    <td><span class="state-badge state-{{ job.state }}">{{ job.state }}</span></td>
                    <td>{{ job.priority }}</td>
                    <td>{{ job.attempts }}/{{ job.max_retries }}</td>
                    <td>{% if job.execution_time %}{{ "%.2f"|format(job.execution_time) }}s{% else %}-{% endif %}</td>
                    <td>{{ job.created_at }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        
        <div class="refresh-info">
            Last updated: {{ current_time }} | Auto-refresh every 5 seconds
        </div>
    </div>
</body>
</html>
"""


def create_app():
    """Create Flask application for dashboard."""
    app = Flask(__name__)
    storage = JobStorage()
    manager = WorkerManager()
    
    @app.route('/')
    def dashboard():
        """Main dashboard page."""
        # Get job status summary
        summary = storage.get_job_status_summary()
        stats_data = storage.get_execution_stats()
        
        # Prepare stats for template
        stats = {
            'pending': summary.get('pending', 0),
            'processing': summary.get('processing', 0),
            'completed': summary.get('completed', 0),
            'failed': summary.get('failed', 0),
            'dead': summary.get('dead', 0),
            'active_workers': manager.get_active_worker_count(),
            'success_rate': f"{stats_data.get('success_rate', {}).get('rate', 0):.1f}",
            'avg_time': f"{stats_data.get('execution_time', {}).get('average', 0):.2f}"
        }
        
        # Get recent jobs (last 50)
        all_jobs = storage.list_jobs(None)
        recent_jobs = sorted(all_jobs, key=lambda x: x.get('created_at', 0), reverse=True)[:50]
        
        # Format job data for template
        jobs = []
        for job in recent_jobs:
            jobs.append({
                'id': job['id'],
                'command': job['command'],
                'state': job['state'],
                'priority': job.get('priority', 0),
                'attempts': job.get('attempts', 0),
                'max_retries': job.get('max_retries', 3),
                'execution_time': job.get('execution_time'),
                'created_at': datetime.fromtimestamp(job['created_at']).strftime('%Y-%m-%d %H:%M:%S')
            })
        
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return render_template_string(DASHBOARD_HTML, 
                                     stats=stats, 
                                     jobs=jobs, 
                                     current_time=current_time)
    
    @app.route('/api/status')
    def api_status():
        """API endpoint for queue status."""
        summary = storage.get_job_status_summary()
        stats_data = storage.get_execution_stats()
        active_workers = manager.get_active_worker_count()
        
        return jsonify({
            'jobs_by_state': summary,
            'active_workers': active_workers,
            'stats': stats_data
        })
    
    @app.route('/api/jobs')
    @app.route('/api/jobs/<state>')
    def api_jobs(state=None):
        """API endpoint for jobs list."""
        jobs = storage.list_jobs(state)
        
        # Format jobs for JSON
        jobs_data = []
        for job in jobs:
            job_data = {
                'id': job['id'],
                'command': job['command'],
                'state': job['state'],
                'attempts': job.get('attempts', 0),
                'max_retries': job.get('max_retries', 3),
                'priority': job.get('priority', 0),
                'timeout': job.get('timeout', 3600),
                'execution_time': job.get('execution_time'),
                'created_at': datetime.fromtimestamp(job['created_at']).isoformat(),
                'updated_at': datetime.fromtimestamp(job['updated_at']).isoformat(),
            }
            
            if job.get('run_at'):
                job_data['run_at'] = datetime.fromtimestamp(job['run_at']).isoformat()
            if job.get('error_message'):
                job_data['error_message'] = job['error_message']
            if job.get('stdout'):
                job_data['stdout'] = job['stdout']
            if job.get('stderr'):
                job_data['stderr'] = job['stderr']
            
            jobs_data.append(job_data)
        
        return jsonify({'jobs': jobs_data, 'count': len(jobs_data)})
    
    @app.route('/api/jobs/<job_id>')
    def api_job_detail(job_id):
        """API endpoint for job details."""
        jobs = storage.list_jobs(None)
        job = next((j for j in jobs if j['id'] == job_id), None)
        
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        job_data = {
            'id': job['id'],
            'command': job['command'],
            'state': job['state'],
            'attempts': job.get('attempts', 0),
            'max_retries': job.get('max_retries', 3),
            'priority': job.get('priority', 0),
            'timeout': job.get('timeout', 3600),
            'execution_time': job.get('execution_time'),
            'created_at': datetime.fromtimestamp(job['created_at']).isoformat(),
            'updated_at': datetime.fromtimestamp(job['updated_at']).isoformat(),
        }
        
        if job.get('run_at'):
            job_data['run_at'] = datetime.fromtimestamp(job['run_at']).isoformat()
        if job.get('error_message'):
            job_data['error_message'] = job['error_message']
        if job.get('stdout'):
            job_data['stdout'] = job['stdout']
        if job.get('stderr'):
            job_data['stderr'] = job['stderr']
        if job.get('started_at'):
            job_data['started_at'] = datetime.fromtimestamp(job['started_at']).isoformat()
        if job.get('completed_at'):
            job_data['completed_at'] = datetime.fromtimestamp(job['completed_at']).isoformat()
        
        return jsonify(job_data)
    
    @app.route('/api/metrics')
    def api_metrics():
        """API endpoint for metrics."""
        metrics = storage.get_metrics()
        stats = storage.get_execution_stats()
        
        return jsonify({
            'metrics': metrics,
            'stats': stats
        })
    
    return app


def run_dashboard(host='localhost', port=5000, debug=False):
    """Run the dashboard server."""
    app = create_app()
    print(f"Starting queuectl dashboard on http://{host}:{port}")
    print(f"Press CTRL+C to stop")
    app.run(host=host, port=port, debug=debug)

