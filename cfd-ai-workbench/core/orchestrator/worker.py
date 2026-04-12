"""
Celery Worker Management

CLI commands for starting and managing Celery workers.
"""

import sys
import signal
from typing import Optional

from .task_queue import celery_app


class WorkerManager:
    """
    Manages Celery worker processes.
    """

    def __init__(self):
        self.workers = []
        self.running = False

    def start_worker(
        self,
        queue: str = "cfd求解器",
        concurrency: int = 4,
        log_level: str = "INFO",
        autoscale: Optional[str] = None,
    ) -> None:
        """
        Start a Celery worker.

        Args:
            queue: Queue name to consume from
            concurrency: Number of concurrent workers
            log_level: Logging level
            autoscale: Autoscale configuration (e.g., "10,3")
        """
        argv = [
            "worker",
            f"--hostname=worker@{queue}",
            f"--concurrency={concurrency}",
            f"--loglevel={log_level.lower()}",
            f"--queues={queue}",
        ]

        if autoscale:
            argv.append(f"--autoscale={autoscale}")

        print(f"Starting Celery worker: {' '.join(argv)}")
        celery_app.worker_main(argv)

    def start_all_queues(self, concurrency: int = 2) -> None:
        """
        Start workers for all queues.

        Args:
            concurrency: Number of workers per queue
        """
        queues = ["cfd求解器", "mesh", "quality"]

        for queue in queues:
            argv = [
                "worker",
                f"--hostname=worker@{queue}",
                f"--concurrency={concurrency}",
                "--loglevel=INFO",
                f"--queues={queue}",
            ]
            print(f"Starting worker for {queue}: {' '.join(argv)}")

        # Start with all queues
        argv = [
            "worker",
            "--loglevel=INFO",
            "--queues=cfd求解器,mesh,quality",
            f"--concurrency={concurrency * len(queues)}",
        ]
        print(f"Starting multi-queue worker: {' '.join(argv)}")
        celery_app.worker_main(argv)

    def start_beat(
        self,
        schedule_file: Optional[str] = None,
        log_level: str = "INFO",
    ) -> None:
        """
        Start Celery Beat scheduler.

        Args:
            schedule_file: Path to schedule file (beat schedule)
            log_level: Logging level
        """
        argv = [
            "beat",
            f"--loglevel={log_level.lower()}",
        ]

        if schedule_file:
            argv.append(f"--schedule={schedule_file}")

        print(f"Starting Celery Beat: {' '.join(argv)}")
        celery_app.Beat(argv).run()

    def Flower(self, port: int = 5555) -> None:
        """
        Start Flower monitoring (if installed).

        Args:
            port: Port for Flower UI
        """
        try:
            from flower import command
            argv = ["flower", f"--port={port}"]
            print(f"Starting Flower: {' '.join(argv)}")
            command.app.start()
        except ImportError:
            print("Flower not installed. Install with: pip install flower")
            sys.exit(1)


def worker_signal_handler(signum, frame):
    """Handle shutdown signals."""
    print("\nShutting down worker...")
    sys.exit(0)


def main():
    """Main entry point for worker CLI."""
    import argparse

    parser = argparse.ArgumentParser(description="CFD Workbench Worker Manager")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Start worker command
    start_parser = subparsers.add_parser("start", help="Start a worker")
    start_parser.add_argument(
        "--queue",
        default="cfd求解器",
        help="Queue name (default: cfd求解器)",
    )
    start_parser.add_argument(
        "--concurrency",
        type=int,
        default=4,
        help="Number of workers (default: 4)",
    )
    start_parser.add_argument(
        "--loglevel",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default: INFO)",
    )
    start_parser.add_argument(
        "--autoscale",
        help="Autoscale configuration (e.g., '10,3')",
    )

    # Start all queues command
    all_parser = subparsers.add_parser("start-all", help="Start workers for all queues")
    all_parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="Workers per queue (default: 2)",
    )

    # Beat scheduler command
    beat_parser = subparsers.add_parser("beat", help="Start Celery Beat scheduler")
    beat_parser.add_argument(
        "--schedule",
        help="Schedule file path",
    )
    beat_parser.add_argument(
        "--loglevel",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default: INFO)",
    )

    args = parser.parse_args()

    manager = WorkerManager()

    # Setup signal handlers
    signal.signal(signal.SIGINT, worker_signal_handler)
    signal.signal(signal.SIGTERM, worker_signal_handler)

    if args.command == "start":
        manager.start_worker(
            queue=args.queue,
            concurrency=args.concurrency,
            log_level=args.loglevel,
            autoscale=args.autoscale,
        )
    elif args.command == "start-all":
        manager.start_all_queues(concurrency=args.concurrency)
    elif args.command == "beat":
        manager.start_beat(
            schedule_file=args.schedule,
            log_level=args.loglevel,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
