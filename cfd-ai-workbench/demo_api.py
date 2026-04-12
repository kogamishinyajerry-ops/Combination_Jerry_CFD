"""
CFD Workbench - Standalone Demo API Server

A simple standalone API server that doesn't require the full project dependencies.
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Paths
WORKSPACE_HOST = Path.home() / "Documents" / "Combination_Jerry_CFD" / "docker" / "workspace" / "cases"
CONTAINER_NAME = "cfd-openfoam"


def run_docker_command(cmd):
    """Run a docker exec command"""
    import subprocess
    result = subprocess.run(
        f"docker exec cfd-openfoam bash -c '{cmd}'",
        shell=True,
        capture_output=True,
        text=True,
    )
    return result.stdout, result.stderr, result.returncode


def get_cases():
    """Get list of cases"""
    cases = []
    if WORKSPACE_HOST.exists():
        for item in WORKSPACE_HOST.iterdir():
            if item.is_dir():
                case_info = {
                    "name": item.name,
                    "has_mesh": (item / "constant" / "polyMesh").exists(),
                    "has_system": (item / "system").exists(),
                    "log_files": [f.name for f in item.glob("log.*")],
                }
                cases.append(case_info)
    return cases


def run_case(case_name, solver="simpleFoam"):
    """Run a CFD case"""
    # Run blockMesh
    cmd = f"cd /workspace/cases/{case_name} && source /opt/openfoam10/etc/bashrc && blockMesh > log.blockMesh 2>&1 && {solver} > log.{solver} 2>&1"
    stdout, stderr, code = run_docker_command(cmd)

    return {
        "success": code == 0,
        "case_name": case_name,
        "solver": solver,
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": code,
    }


class CFDHandler(BaseHTTPRequestHandler):
    """HTTP request handler for CFD API"""

    def log_message(self, format, *args):
        logger.info(f"{self.client_address[0]} - {format % args}")

    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        if self.path == "/health" or self.path == "/api/v1/cfd/health":
            self.send_json({
                "status": "healthy",
                "docker_available": True,
                "timestamp": datetime.utcnow().isoformat(),
            })
        elif self.path == "/api/v1/cfd/cases" or self.path == "/cases":
            self.send_json({"cases": get_cases(), "count": len(get_cases())})
        elif self.path.startswith("/api/v1/cfd/cases/"):
            case_name = self.path.split("/")[-1]
            cases = get_cases()
            case = next((c for c in cases if c["name"] == case_name), None)
            if case:
                self.send_json(case)
            else:
                self.send_json({"error": "Case not found"}, 404)
        else:
            self.send_json({"message": "CFD Workbench API"}, 200)

    def do_POST(self):
        if self.path.startswith("/api/v1/cfd/cases/") and "/run" in self.path:
            # Extract case name - format: /api/v1/cfd/cases/{case_name}/run
            # parts = ['', 'api', 'v1', 'cfd', 'cases', 'case_name', 'run']
            parts = self.path.split("/")
            case_name = parts[5] if len(parts) > 5 else None

            if not case_name:
                self.send_json({"error": "Case name required"}, 400)
                return

            # Get solver from request body
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode() if content_length > 0 else "{}"
            try:
                data = json.loads(body)
            except:
                data = {}

            solver = data.get("solver", "simpleFoam")

            # Run case in background
            thread = threading.Thread(target=run_case, args=(case_name, solver))
            thread.start()

            self.send_json({
                "success": True,
                "message": f"Case {case_name} started",
                "case_name": case_name,
                "solver": solver,
            })
        else:
            self.send_json({"error": "Not found"}, 404)


def main():
    """Main entry point"""
    port = 8000
    server = HTTPServer(("0.0.0.0", port), CFDHandler)

    logger.info(f"🎉 CFD Workbench API Server started on http://localhost:{port}")
    logger.info(f"📁 Workspace: {WORKSPACE_HOST}")
    logger.info(f"📚 API: http://localhost:{port}/api/v1/cfd/cases")
    logger.info(f"💻 Web UI: http://localhost:8501 (Streamlit)")
    logger.info("")
    logger.info("Press Ctrl+C to stop")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
