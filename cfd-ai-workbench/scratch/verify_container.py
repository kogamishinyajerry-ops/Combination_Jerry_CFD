import docker
try:
    client = docker.from_env()
    container = client.containers.get('cfd-openfoam')
    print(f"Status: {container.status}")
    
    # Try a simple ls command
    result = container.exec_run("ls /workspace")
    print(f"ls /workspace exit code: {result.exit_code}")
    print(f"ls /workspace output: {result.output.decode('utf-8')[:500]}")
    
    # Try sourcing bashrc without command
    result = container.exec_run("bash -c 'source /opt/openfoam10/etc/bashrc && echo FOAM_INST_DIR is $FOAM_INST_DIR'")
    print(f"Env check exit code: {result.exit_code}")
    print(f"Env check output: {result.output.decode('utf-8')}")
except Exception as e:
    print(f"Error: {e}")
