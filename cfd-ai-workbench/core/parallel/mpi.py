"""
MPI 并行计算支持模块

提供 MPI 并行任务调度、作业管理和性能监控。
"""

from __future__ import annotations

import os
import re
import json
import logging
import subprocess
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class MPIBackend(Enum):
    """MPI 后端"""
    OPENMPI = "openmpi"
    MPICH = "mpich"
    INTEL_MPI = "intel_mpi"
    MICROSOFT_MPI = "msmpi"


class SchedulerType(Enum):
    """作业调度器类型"""
    SLURM = "slurm"
    PBS = "pbs"
    LSF = "lsf"
    LOCAL = "local"


@dataclass
class NodeInfo:
    """计算节点信息"""
    name: str
    cores: int = 1
    memory_gb: float = 0
    available: bool = True
    properties: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MPIJobConfig:
    """MPI 作业配置"""
    executable: str
    arguments: List[str] = field(default_factory=list)
    working_dir: Optional[Path] = None
    num_processes: int = 1
    processes_per_node: int = 1
    num_nodes: int = 1
    mpi_backend: MPIBackend = MPIBackend.OPENMPI
    hostfile: Optional[Path] = None
    environment: Dict[str, str] = field(default_factory=dict)
    output_file: Optional[Path] = None
    error_file: Optional[Path] = None
    wall_time: Optional[str] = None  # HH:MM:SS
    memory_per_core_mb: Optional[int] = None

    def get_command(self) -> str:
        """构建 MPI 命令"""
        cmd_parts = []

        # MPI 命令前缀
        if self.mpi_backend == MPIBackend.OPENMPI:
            cmd_parts.append("mpirun")
            cmd_parts.append(f"--np {self.num_processes}")

            if self.hostfile:
                cmd_parts.append(f"--hostfile {self.hostfile}")

            if self.processes_per_node > 0:
                cmd_parts.append(f"--map-by ppr:{self.processes_per_node}:node")

            if self.num_nodes > 1:
                cmd_parts.append(f"--n {self.num_nodes}")

        elif self.mpi_backend == MPIBackend.MPICH:
            cmd_parts.append("mpirun")
            cmd_parts.append(f"-n {self.num_processes}")

            if self.hostfile:
                cmd_parts.append(f"-hostfile {self.hostfile}")

        elif self.mpi_backend == MPIBackend.INTEL_MPI:
            cmd_parts.append("mpirun")
            cmd_parts.append(f"-n {self.num_processes}")

            if self.num_nodes > 1:
                cmd_parts.append(f"-ppn {self.processes_per_node}")

        # 可执行文件和参数
        cmd_parts.append(self.executable)
        cmd_parts.extend(self.arguments)

        # 重定向输出
        cmd = " ".join(cmd_parts)

        if self.output_file:
            cmd += f" > {self.output_file}"

        if self.error_file:
            cmd += f" 2> {self.error_file}"

        return cmd


@dataclass
class MPIJobStatus:
    """MPI 作业状态"""
    job_id: str
    status: str  # pending, running, completed, failed, cancelled
    exit_code: Optional[int] = None
    submit_time: datetime = field(default_factory=datetime.utcnow)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    nodes: List[str] = field(default_factory=list)
    num_processes: int = 1
    output_files: List[Path] = field(default_factory=list)
    error_message: Optional[str] = None


class MPIEnvironment:
    """
    MPI 环境管理

    检测 MPI 安装和配置计算环境。
    """

    def __init__(self):
        self._detected_backends: Dict[MPIBackend, Path] = {}
        self._available_cores: int = 0
        self._node_list: List[NodeInfo] = []

    def detect_mpi_installations(self) -> Dict[MPIBackend, Path]:
        """检测已安装的 MPI 后端"""
        detected = {}

        # 检查 OpenMPI
        if self._check_command("mpirun", "--version"):
            output = subprocess.run(
                ["mpirun", "--version"],
                capture_output=True,
                text=True,
            ).stdout
            if "Open MPI" in output:
                exe_path = subprocess.run(
                    ["which", "mpirun"],
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                detected[MPIBackend.OPENMPI] = Path(exe_path).parent

        # 检查 MPICH
        if self._check_command("mpirun", "-version"):
            exe_path = subprocess.run(
                ["which", "mpirun"],
                capture_output=True,
                text=True,
            ).stdout.strip()
            detected[MPIBackend.MPICH] = Path(exe_path).parent

        self._detected_backends = detected
        return detected

    def _check_command(self, cmd: str, *args) -> bool:
        """检查命令是否可用"""
        try:
            result = subprocess.run(
                [cmd] + list(args),
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def detect_available_cores(self) -> int:
        """检测可用核心数"""
        import multiprocessing
        self._available_cores = multiprocessing.cpu_count()
        return self._available_cores

    def detect_cluster_nodes(self) -> List[NodeInfo]:
        """检测集群节点"""
        nodes = []

        # 检查 SLURM
        if self._check_command("sinfo"):
            try:
                result = subprocess.run(
                    ["sinfo", "-N", "-o", "%n %c %m %O"],
                    capture_output=True,
                    text=True,
                )
                for line in result.stdout.strip().split("\n")[1:]:  # 跳过标题行
                    parts = line.split()
                    if len(parts) >= 3:
                        nodes.append(NodeInfo(
                            name=parts[0],
                            cores=int(parts[1]),
                            memory_gb=float(parts[2]) / 1024,
                            available=(parts[3] if len(parts) > 3 else "") == "idle",
                        ))
            except Exception as e:
                logger.warning(f"Failed to parse sinfo output: {e}")

        # 如果没有集群节点，使用本地机器
        if not nodes:
            self.detect_available_cores()
            nodes.append(NodeInfo(
                name="localhost",
                cores=self._available_cores,
                memory_gb=0,  # 未知
                available=True,
            ))

        self._node_list = nodes
        return nodes

    def create_hostfile(
        self,
        path: Path,
        nodes: List[NodeInfo] = None,
    ) -> None:
        """创建 MPI hostfile"""
        nodes = nodes or self._node_list

        if not nodes:
            nodes = [NodeInfo(
                name="localhost",
                cores=self.detect_available_cores(),
            )]

        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w") as f:
            for node in nodes:
                if node.available:
                    f.write(f"{node.name} slots={node.cores}\n")

    def get_recommended_config(self, num_processes: int) -> MPIJobConfig:
        """获取推荐的 MPI 配置"""
        if not self._node_list:
            self.detect_cluster_nodes()

        total_cores = sum(n.cores for n in self._node_list if n.available)

        if num_processes > total_cores:
            logger.warning(f"Requested {num_processes} cores but only {total_cores} available")

        # 计算节点数
        if self._node_list and len(self._node_list) > 1:
            nodes_needed = 1
            cores_allocated = 0
            for node in self._node_list:
                if node.available:
                    nodes_needed += 1
                    cores_allocated += node.cores
                    if cores_allocated >= num_processes:
                        break

            num_nodes = min(len(self._node_list), nodes_needed)
        else:
            num_nodes = 1

        # 每节点进程数
        processes_per_node = num_processes // num_nodes if num_nodes > 0 else num_processes

        return MPIJobConfig(
            num_processes=num_processes,
            num_nodes=num_nodes,
            processes_per_node=processes_per_node,
            mpi_backend=list(self._detected_backends.keys())[0] if self._detected_backends else MPIBackend.OPENMPI,
        )


class MPIJobScheduler:
    """
    MPI 作业调度器

    管理并行作业的提交、监控和取消。
    """

    def __init__(self, environment: MPIEnvironment = None):
        self.environment = environment or MPIEnvironment()
        self.jobs: Dict[str, MPIJobStatus] = {}
        self.scheduler_type = SchedulerType.LOCAL

    def submit_job(
        self,
        config: MPIJobConfig,
        scheduler: SchedulerType = SchedulerType.LOCAL,
    ) -> str:
        """
        提交 MPI 作业

        Args:
            config: 作业配置
            scheduler: 调度器类型

        Returns:
            作业 ID
        """
        job_id = f"mpi-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}-{id(config)}"

        if scheduler == SchedulerType.SLURM:
            return self._submit_slurm(job_id, config)
        elif scheduler == SchedulerType.PBS:
            return self._submit_pbs(job_id, config)
        else:  # LOCAL
            return self._submit_local(job_id, config)

    def _submit_local(self, job_id: str, config: MPIJobConfig) -> str:
        """提交本地作业"""
        cmd = config.get_command()

        job_status = MPIJobStatus(
            job_id=job_id,
            status="pending",
            num_processes=config.num_processes,
        )

        try:
            # 启动进程
            process = subprocess.Popen(
                cmd,
                shell=True,
                cwd=config.working_dir,
                env={**os.environ, **config.environment},
                stdout=subprocess.PIPE if not config.output_file else None,
                stderr=subprocess.PIPE if not config.error_file else None,
            )

            job_status.status = "running"
            job_status.start_time = datetime.utcnow()

            # 保存进程引用用于后续监控
            job_status.process = process

        except Exception as e:
            job_status.status = "failed"
            job_status.error_message = str(e)

        self.jobs[job_id] = job_status
        return job_id

    def _submit_slurm(self, job_id: str, config: MPIJobConfig) -> str:
        """提交 SLURM 作业"""
        # 生成 SLURM 脚本
        script_path = (config.working_dir or Path(".")) / f"{job_id}.sh"

        script_content = f"""#!/bin/bash
#SBATCH --job-name={job_id}
#SBATCH --nodes={config.num_nodes}
#SBATCH --ntasks={config.num_processes}
#SBATCH --cpus-per-task={config.processes_per_node}
"""

        if config.wall_time:
            script_content += f"#SBATCH --time={config.wall_time}\n"

        if config.output_file:
            script_content += f"#SBATCH --output={config.output_file}\n"

        if config.error_file:
            script_content += f"#SBATCH --error={config.error_file}\n"

        if config.memory_per_core_mb:
            script_content += f"#SBATCH --mem-per-cpu={config.memory_per_core_mb}M\n"

        script_content += f"""
cd {config.working_dir or '.'}

# MPI 命令
{config.get_command()}
"""

        script_path.write_text(script_content)

        # 提交作业
        result = subprocess.run(
            ["sbatch", script_path],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            # 解析作业 ID
            match = re.search(r"Submitted batch job (\d+)", result.stdout)
            if match:
                slurm_id = match.group(1)
                job_status = MPIJobStatus(
                    job_id=slurm_id,
                    status="pending",
                    num_processes=config.num_processes,
                )
                self.jobs[job_id] = job_status
                return slurm_id

        raise RuntimeError(f"Failed to submit SLURM job: {result.stderr}")

    def _submit_pbs(self, job_id: str, config: MPIJobConfig) -> str:
        """提交 PBS 作业"""
        # 生成 PBS 脚本
        script_path = (config.working_dir or Path(".")) / f"{job_id}.pbs"

        script_content = f"""#!/bin/bash
#PBS -N {job_id}
#PBS -l nodes={config.num_nodes}:ppn={config.processes_per_node}
#PBS -l walltime={config.wall_time or '1:00:00'}
"""

        if config.output_file:
            script_content += f"#PBS -o {config.output_file}\n"

        if config.error_file:
            script_content += f"#PBS -e {config.error_file}\n"

        script_content += f"""
cd {config.working_dir or '.'}

# MPI 命令
{config.get_command()}
"""

        script_path.write_text(script_content)

        # 提交作业
        result = subprocess.run(
            ["qsub", script_path],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            pbs_id = result.stdout.strip()
            job_status = MPIJobStatus(
                job_id=pbs_id,
                status="pending",
                num_processes=config.num_processes,
            )
            self.jobs[job_id] = job_status
            return pbs_id

        raise RuntimeError(f"Failed to submit PBS job: {result.stderr}")

    def get_job_status(self, job_id: str) -> Optional[MPIJobStatus]:
        """获取作业状态"""
        if job_id not in self.jobs:
            return None

        job_status = self.jobs[job_id]

        # 如果是本地进程，检查状态
        if hasattr(job_status, 'process'):
            process = job_status.process
            poll_result = process.poll()

            if poll_result is not None:
                job_status.status = "completed" if poll_result == 0 else "failed"
                job_status.exit_code = poll_result
                job_status.end_time = datetime.utcnow()

        # SLURM 作业状态查询
        elif job_id.isdigit():
            try:
                result = subprocess.run(
                    ["sacct", "-j", job_id, "-o", "State", "--noheader"],
                    capture_output=True,
                    text=True,
                )
                if result.stdout:
                    state = result.stdout.strip().split()[0]
                    state_map = {
                        "P": "pending",
                        "R": "running",
                        "CD": "completed",
                        "F": "failed",
                        "CA": "cancelled",
                    }
                    job_status.status = state_map.get(state, state)

                    if job_status.status in ("completed", "failed", "cancelled"):
                        job_status.end_time = datetime.utcnow()

            except Exception:
                pass

        return job_status

    def cancel_job(self, job_id: str) -> bool:
        """取消作业"""
        job_status = self.get_job_status(job_id)
        if not job_status:
            return False

        # 本地进程
        if hasattr(job_status, 'process'):
            job_status.process.terminate()
            job_status.status = "cancelled"
            return True

        # SLURM 作业
        if job_id.isdigit():
            result = subprocess.run(
                ["scancel", job_id],
                capture_output=True,
            )
            if result.returncode == 0:
                job_status.status = "cancelled"
                return True

        # PBS 作业
        if job_id.startswith(("0", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
            result = subprocess.run(
                ["qdel", job_id],
                capture_output=True,
            )
            if result.returncode == 0:
                job_status.status = "cancelled"
                return True

        return False

    def list_jobs(self) -> List[MPIJobStatus]:
        """列出所有作业"""
        return list(self.jobs.values())


def create_mpi_job(
    executable: str,
    num_processes: int,
    arguments: List[str] = None,
    working_dir: Path = None,
    hostfile: Path = None,
) -> MPIJobConfig:
    """
    创建 MPI 作业配置

    Args:
        executable: 可执行文件路径
        num_processes: 进程数
        arguments: 命令行参数
        working_dir: 工作目录
        hostfile: hostfile 路径

    Returns:
        MPIJobConfig
    """
    return MPIJobConfig(
        executable=executable,
        arguments=arguments or [],
        working_dir=working_dir,
        num_processes=num_processes,
        hostfile=hostfile,
    )


def run_openfoam_parallel(
    case_path: Path,
    solver: str = "simpleFoam",
    num_cores: int = 4,
    decomposer: str = "scotch",
) -> MPIJobConfig:
    """
    并行运行 OpenFOAM 求解器

    Args:
        case_path: 案例路径
        solver: 求解器名称
        num_cores: 核心数
        decomposer: 域分解方法 (scotch, simple, hierarchical, manual)

    Returns:
        MPIJobConfig
    """
    environment = MPIEnvironment()

    # 检测 MPI 环境
    if not environment.detect_mpi_installations():
        raise RuntimeError("No MPI installation detected")

    # 生成 hostfile
    hostfile = case_path / "machines"
    environment.create_hostfile(hostfile)

    # 域分解命令
    decompose_cmd = f"decomposePar -cellDist -decomposeMethod {decomposer} -force"

    # 并行求解命令
    solver_cmd = f"mpirun -np {num_cores} {solver} -parallel"

    # 重构域命令
    reconstruct_cmd = "reconstructPar"

    return MPIJobConfig(
        executable="bash",
        arguments=["-c", f"{decompose_cmd} && {solver_cmd} && {reconstruct_cmd}"],
        working_dir=case_path,
        num_processes=num_cores,
        hostfile=hostfile,
        output_file=case_path / f"log.{solver}.parallel",
    )
