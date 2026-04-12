"""
Web UI 可视化组件

提供参数扫描结果和优化历史的可视化组件。
"""

from __future__ import annotations

import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


# =============================================================================
# JavaScript 组件生成器
# =============================================================================

class WebComponentGenerator:
    """
    Web 组件生成器

    生成用于前端的可视化组件代码。
    """

    def generate_parametric_plot_component(self) -> str:
        """生成参数扫描图表组件"""
        return '''
function ParametricPlot() {
    const [data, setData] = React.useState(null);
    const [selectedMetric, setSelectedMetric] = React.useState('lift');

    useEffect(() => {
        fetch('/api/v1/visualization/plot', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                baseline_id: baselineId,
                comparison_ids: comparisonIds,
                metrics: [selectedMetric]
            })
        })
        .then(r => r.json())
        .then(setData);
    }, [baselineId, comparisonIds, selectedMetric]);

    if (!data) return <div>Loading...</div>;

    return (
        <div className="parametric-plot">
            <Plot
                data={[
                    {
                        x: 'baseline',
                        y: data.baseline.value,
                        type: 'bar',
                        marker: { color: '#1f77b4' }
                    },
                    ...data.comparisons.map(c => ({
                        x: c.case_name,
                        y: c.value,
                        type: 'bar',
                        marker: { color: c.difference > 0 ? '#d62728' : '#2ca02c' }
                    }))
                ]}
                layout={{
                    title: `${selectedMetric} Comparison`,
                    xaxis: { title: 'Case' },
                    yaxis: { title: selectedMetric }
                }}
            />
        </div>
    );
}
'''

    def generate_optimization_progress_component(self) -> str:
        """生成优化进度追踪组件"""
        return '''
function OptimizationProgress() {
    const [progress, setProgress] = React.useState({
        iteration: 0,
        best_value: null,
        history: []
    });

    useEffect(() => {
        const ws = new WebSocket(`ws://localhost/api/v1/monitoring/ws/studies/${studyId}`);

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'study_progress') {
                setProgress({
                    iteration: data.samples_completed || 0,
                    total: data.samples_total || 100,
                    progress_percent: data.progress_percent || 0
                });
            }
        };

        return () => ws.close();
    }, [studyId]);

    return (
        <div className="optimization-progress">
            <ProgressBar
                value={progress.progress_percent}
                text={`${progress.iteration} / ${progress.total} samples`}
            />
            <LineChart
                data={progress.history}
                x="iteration"
                y="best_value"
                title="Optimization Progress"
            />
        </div>
    );
}
'''

    def generate_pareto_chart_component(self) -> str:
        """生成帕累托前沿图表组件"""
        return '''
function ParetoFrontChart() {
    const [paretoData, setParetoData] = React.useState(null);

    useEffect(() => {
        fetch(`/api/v1/studies/${studyId}/pareto`)
            .then(r => r.json())
            .then(data => setParetoData(data.pareto_front));
    }, [studyId]);

    if (!paretoData) return <div>Loading...</div>;

    return (
        <div className="pareto-chart">
            <ScatterPlot
                data={paretoData.map(p => ({
                    x: p.outputs.lift,
                    y: p.outputs.drag,
                    customdata: p.parameters
                }))}
                layout={{
                    title: 'Pareto Front',
                    xaxis: { title: 'Lift Coefficient' },
                    yaxis: { title: 'Drag Coefficient' }
                }}
            />
            <TableContainer>
                <Table>
                    <TableHead>
                        <TableRow>
                            <TableCell>Parameters</TableCell>
                            <TableCell>Lift</TableCell>
                            <TableCell>Drag</TableCell>
                            <TableCell>L/D Ratio</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {paretoData.map((p, i) => {
                            const ld = p.outputs.lift / p.outputs.drag;
                            return (
                                <TableRow key={i}>
                                    <TableCell>{JSON.stringify(p.parameters)}</TableCell>
                                    <TableCell>{p.outputs.lift.toFixed(4)}</TableCell>
                                    <TableCell>{p.outputs.drag.toFixed(4)}</TableCell>
                                    <TableCell>{ld.toFixed(4)}</TableCell>
                                </TableRow>
                            );
                        })}
                    </TableBody>
                </Table>
            </TableContainer>
        </div>
    );
}
'''

    def generate_sensitivity_heatmap_component(self) -> str:
        """生成敏感性热力图组件"""
        return '''
function SensitivityHeatmap() {
    const [sensitivityData, setSensitivityData] = React.useState(null);

    useEffect(() => {
        fetch(`/api/v1/studies/${studyId}/sensitivity`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                parameter_name: selectedParameter,
                output_name: selectedOutput
            })
        })
        .then(r => r.json())
        .then(setSensitivityData);
    }, [studyId, selectedParameter, selectedOutput]);

    if (!sensitivityData) return <div>Loading...</div>;

    const heatmapData = Object.entries(sensitivityData.parameter_effects || {}).map(
        ([param, effect]) => ({
            parameter: param,
            effect: effect,
            sensitivity: Math.abs(effect)
        })
    );

    return (
        <div className="sensitivity-heatmap">
            <Heatmap
                data={[heatmapData]}
                x="parameter"
                y="effect"
                title="Parameter Sensitivity"
                colorscale="RdBu"
            />
            <InfoBox>
                <p>Correlation: {sensitivityData.correlation?.toFixed(4)}</p>
                <p>Sensitivity: {sensitivityData.sensitivity?.toFixed(4)}</p>
            </InfoBox>
        </div>
    );
}
'''

    def generate_dashboard_component(self) -> str:
        """生成优化仪表板组件"""
        return '''
function OptimizationDashboard() {
    const [studies, setStudies] = React.useState([]);
    const [selectedStudy, setSelectedStudy] = React.useState(null);

    return (
        <div className="optimization-dashboard">
            {/* Study List */}
            <Paper className="study-list">
                <Typography variant="h6">Optimization Studies</Typography>
                <List>
                    {studies.map(study => (
                        <ListItem
                            button
                            selected={selectedStudy?.study_id === study.study_id}
                            onClick={() => setSelectedStudy(study)}
                        >
                            <ListItemText
                                primary={study.name}
                                secondary={`${study.completed_runs}/${study.total_runs} completed`}
                            />
                            <ListItemSecondary>
                                <Chip
                                    label={study.status}
                                    color={study.status === 'completed' ? 'success' : 'default'}
                                    size="small"
                                />
                            </ListItemSecondary>
                        </ListItem>
                    ))}
                </List>
            </Paper>

            {/* Study Details */}
            {selectedStudy && (
                <Grid container spacing={2}>
                    {/* Parameters */}
                    <Grid item xs={12} md={6}>
                        <Paper className="parameters-panel">
                            <Typography variant="h6">Parameters</Typography>
                            <Table size="small">
                                <TableBody>
                                    {selectedStudy.parameters.map(param => (
                                        <TableRow key={param.name}>
                                            <TableCell>{param.name}</TableCell>
                                            <TableCell>{param.min_value} - {param.max_value}</TableCell>
                                            <TableCell>{param.type}</TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </Paper>
                    </Grid>

                    {/* Progress */}
                    <Grid item xs={12} md={6}>
                        <Paper className="progress-panel">
                            <Typography variant="h6">Progress</Typography>
                            <LinearProgress
                                variant="determinate"
                                value={(selectedStudy.completed_runs / selectedStudy.total_runs) * 100}
                            />
                            <Typography variant="body2">
                                {selectedStudy.completed_runs} / {selectedStudy.total_runs} samples
                            </Typography>
                        </Paper>
                    </Grid>

                    {/* Charts */}
                    <Grid item xs={12}>
                        <Paper className="charts-panel">
                            <Tabs>
                                <Tab label="Results">
                                    <ResultsChart studyId={selectedStudy.study_id} />
                                </Tab>
                                <Tab label="Pareto Front">
                                    <ParetoChart studyId={selectedStudy.study_id} />
                                </Tab>
                                <Tab label="Sensitivity">
                                    <SensitivityAnalysis studyId={selectedStudy.study_id} />
                                </Tab>
                            </Tabs>
                        </Paper>
                    </Grid>
                </Grid>
            )}
        </div>
    );
}
'''

    def generate_job_monitor_component(self) -> str:
        """生成作业监控组件"""
        return '''
function JobMonitor() {
    const [jobs, setJobs] = React.useState([]);
    const [selectedJob, setSelectedJob] = React.useState(null);

    // WebSocket connection for real-time updates
    useEffect(() => {
        const ws = new WebSocket('ws://localhost/api/v1/monitoring/ws/user/' + userId);

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'job_update') {
                setJobs(prev => prev.map(job =>
                    job.job_id === data.job_id
                        ? { ...job, ...data }
                        : job
                ));
            }
        };

        return () => ws.close();
    }, [userId]);

    const handleCancel = async (jobId) => {
        await fetch(`/api/v1/parallel/jobs/${jobId}/cancel`, {
            method: 'POST'
        });
    };

    return (
        <div className="job-monitor">
            <TableContainer component={Paper}>
                <Table>
                    <TableHead>
                        <TableRow>
                            <TableCell>Job ID</TableCell>
                            <TableCell>Status</TableCell>
                            <TableCell>Processes</TableCell>
                            <TableCell>Submit Time</TableCell>
                            <TableCell>Actions</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {jobs.map((job, index) => (
                            <TableRow key={index}>
                                <TableCell>{job.job_id.substring(0, 8)}...</TableCell>
                                <TableCell>
                                    <Chip
                                        label={job.status}
                                        color={getStatusColor(job.status)}
                                        size="small"
                                    />
                                </TableCell>
                                <TableCell>{job.num_processes}</TableCell>
                                <TableCell>
                                    {new Date(job.submit_time).toLocaleTimeString()}
                                </TableCell>
                                <TableCell>
                                    {job.status === 'running' && (
                                        <Button
                                            size="small"
                                            color="error"
                                            onClick={() => handleCancel(job.job_id)}
                                        >
                                            Cancel
                                        </Button>
                                    )}
                                </TableCell>
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            </TableContainer>
        </div>
    );
}
'''

    def generate_comparison_table_component(self) -> str:
        """生成结果对比表格组件"""
        return '''
function ComparisonTable({ baselineId, comparisonIds, metrics }) {
    const [comparisonData, setComparisonData] = React.useState(null);

    useEffect(() => {
        fetch('/api/v1/benchmark/visualization/table', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ case_ids: [baselineId, ...comparisonIds], metrics })
        })
        .then(r => r.json())
        .then(setComparisonData);
    }, [baselineId, comparisonIds, metrics]);

    if (!comparisonData) return <div>Loading...</div>;

    return (
        <div className="comparison-table">
            <TableContainer component={Paper}>
                <Table>
                    <TableHead>
                        <TableRow>
                            <TableCell>Case</TableCell>
                            {comparisonData.headers.slice(2).map(header => (
                                <TableCell key={header}>{header}</TableCell>
                            ))}
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {comparisonData.rows.map((row, index) => (
                            <TableRow key={index}>
                                <TableCell>{row.case_name}</TableCell>
                                {Object.entries(row.values).map(([metric, value]) => (
                                    <TableCell key={metric}>
                                        {value !== null ? value.toFixed(6) : '-'}
                                    </TableCell>
                                ))}
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            </TableContainer>
        </div>
    );
}
'''


# =============================================================================
# HTML Page Generator
# =============================================================================

class PageGenerator:
    """HTML 页面生成器"""

    def __init__(self):
        self.component_generator = WebComponentGenerator()

    def generate_dashboard_html(self, title: str = "CFD-AI Optimization Dashboard") -> str:
        """生成完整的仪表板 HTML 页面"""
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>

    <!-- Plotly.js for charts -->
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <!-- React -->
    <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
    <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
    <!-- Material UI -->
    <link rel="stylesheet" href="https://fonts.googleapis.com/css?family=Roboto:300,400,500,700&display=swap">
    <link rel="stylesheet" href="https://fonts.googleapis.com/icon?family=Material+Icons">

    <style>
        body {{
            font-family: 'Roboto', sans-serif;
            margin: 0;
            padding: 0;
            background: #f5f5f5;
        }}
        .header {{
            background: #1976d2;
            color: white;
            padding: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .header h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .card {{
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            padding: 20px;
            margin-bottom: 20px;
        }}
        .card h2 {{
            margin-top: 0;
            color: #1976d2;
        }}
        .plot-container {{
            height: 400px;
        }}
        .toolbar {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}
        .toolbar button {{
            background: #1976d2;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
        }}
        .toolbar select {{
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }}
        .stats {{
            display: flex;
            gap: 20px;
            margin-bottom: 20px;
        }}
        .stat {{
            flex: 1;
            background: #f5f5f5;
            padding: 15px;
            border-radius: 4px;
            text-align: center;
        }}
        .stat-value {{
            font-size: 24px;
            font-weight: bold;
            color: #1976d2;
        }}
        .stat-label {{
            font-size: 14px;
            color: #666;
        }}
        .results-table {{
            width: 100%;
            border-collapse: collapse;
        }}
        .results-table th,
        .results-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        .results-table th {{
            background: #f5f5f5;
            font-weight: 500;
        }}
        .status-badge {{
            padding: 4px 8px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 500;
        }}
        .status-completed {{ background: #e8f5e9; color: #2e7d32; }}
        .status-running {{ background: #fff3e0; color: #f57c00; }}
        .status-failed {{ background: #ffebee; color: #c62828; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{title}</h1>
        <div class="user-info">
            <span id="connection-status">●</span>
            Connected
        </div>
    </div>

    <div class="container">
        <!-- Stats Overview -->
        <div class="stats" id="stats-overview">
            <div class="stat">
                <div class="stat-value" id="total-studies">0</div>
                <div class="stat-label">Total Studies</div>
            </div>
            <div class="stat">
                <div class="stat-value" id="running-jobs">0</div>
                <div class="stat-label">Running Jobs</div>
            </div>
            <div class="stat">
                <div class="stat-value" id="completed-runs">0</div>
                <div class="stat-label">Completed Runs</div>
            </div>
            <div class="stat">
                <div class="stat-value" id="avg-time">0s</div>
                <div class="stat-label">Avg. Time</div>
            </div>
        </div>

        <!-- Main Content -->
        <div class="card">
            <h2>Parameter Scan Results</h2>

            <div class="toolbar">
                <select id="study-select">
                    <option value="">Select Study...</option>
                </select>
                <select id="metric-select">
                    <option value="lift">Lift Coefficient</option>
                    <option value="drag">Drag Coefficient</option>
                    <option value="residual">Final Residual</option>
                </select>
                <button onclick="loadResults()">Load Results</button>
                <button onclick="exportData()">Export CSV</button>
            </div>

            <div id="plot-container" class="plot-container"></div>
        </div>

        <!-- Results Table -->
        <div class="card">
            <h2>Detailed Results</h2>
            <table class="results-table" id="results-table">
                <thead>
                    <tr>
                        <th>Case ID</th>
                        <th>Parameters</th>
                        <th>Lift</th>
                        <th>Drag</th>
                        <th>L/D Ratio</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody id="results-body">
                    <tr><td colspan="7" style="text-align:center">Select a study and load results</td></tr>
                </tbody>
            </table>
        </div>
    </div>

    <script>
        // State
        let currentData = null;
        let ws = null;

        // Load studies list
        async function loadStudies() {{
            const response = await fetch('/api/v1/cases');
            const data = await response.json();

            const select = document.getElementById('study-select');
            select.innerHTML = '<option value="">Select Study...</option>';

            data.cases.forEach(study => {{
                const option = document.createElement('option');
                option.value = study.case_id;
                option.textContent = `${{study.name}} (${{study.status}})`;
                select.appendChild(option);
            }});
        }}

        // Load results for selected study
        async function loadResults() {{
            const studyId = document.getElementById('study-select').value;
            const metric = document.getElementById('metric-select').value;

            if (!studyId) {{
                alert('Please select a study first');
                return;
            }}

            const response = await fetch(`/api/v1/cases/${{studyId}}`);
            const study = await response.json();

            // Display plot
            const plotResponse = await fetch('/api/v1/benchmark/visualization/plot', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{
                    baseline_id: study.case_results[0],
                    comparison_ids: study.case_results.slice(1),
                    metrics: [metric]
                }})
            }});

            const plotData = await plotResponse.json();
            renderPlot(plotData);

            // Display table
            renderResultsTable(study);
        }}

        function renderPlot(data) {{
            currentData = data;

            const traces = [];

            // Baseline
            traces.push({{
                x: ['baseline'],
                y: [data.baseline?.value || 0],
                name: 'Baseline',
                type: 'bar',
                marker: {{ color: '#1f77b4' }}
            }});

            // Comparisons
            if (data.comparisons) {{
                data.comparisons.forEach(comp => {{
                    traces.push({{
                        x: [comp.case_name],
                        y: [comp.value],
                        name: comp.case_name,
                        type: 'bar',
                        marker: {{ color: comp.difference > 0 ? '#d62728' : '#2ca02c' }}
                    }});
                }});
            }}

            const layout = {{
                title: `${{data.metric || 'Metric'}} Comparison`,
                barmode: 'group',
                xaxis: {{ title: 'Case' }},
                yaxis: {{ title: 'Value' }}
            }};

            Plotly.newPlot('plot-container', traces, layout);
        }}

        function renderResultsTable(study) {{
            // This would populate the results table with actual data
            console.log('Rendering table for study:', study);
        }}

        function exportData() {{
            if (!currentData) {{
                alert('No data to export');
                return;
            }}

            // Generate CSV
            let csv = 'Case,Value\\n';
            csv += `Baseline,${{currentData.baseline?.value}\\n`;

            if (currentData.comparisons) {{
                currentData.comparisons.forEach(comp => {{
                    csv += `${{comp.case_name}},${{comp.value}}\\n`;
                }});
            }}

            // Download
            const blob = new Blob([csv], {{ type: 'text/csv' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `comparison_${{new Date().toISOString().slice(0,10)}}.csv`;
            a.click();
        }}

        // Initialize
        loadStudies();

        // WebSocket connection for live updates
        ws = new WebSocket('ws://localhost:8000/api/v1/monitoring/ws/user/demo');
        ws.onopen = () => {{
            document.getElementById('connection-status').style.color = '#4caf50';
        }};
        ws.onclose = () => {{
            document.getElementById('connection-status').style.color = '#f44336';
        }};
        ws.onmessage = (event) => {{
            const data = JSON.parse(event.data);
            console.log('WebSocket message:', data);
        }};
    </script>
</body>
</html>
'''


def get_component_generator() -> WebComponentGenerator:
    """获取组件生成器实例"""
    return WebComponentGenerator()


def get_page_generator() -> PageGenerator:
    """获取页面生成器实例"""
    return PageGenerator()
