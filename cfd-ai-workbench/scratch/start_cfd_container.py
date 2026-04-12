import docker
try:
    client = docker.from_env()
    container = client.containers.get('cfd-openfoam')
    print(f"Container ID: {container.id}")
    print(f"Status: {container.status}")
    print(f"Mounts: {container.attrs['Mounts']}")
    
    if container.status != 'running':
        print("Starting container...")
        container.start()
        print("Container started.")
    
    # Check if we can run simpleFoam -help
    result = container.exec_run("bash -c 'source /opt/openfoam10/etc/bashrc && simpleFoam -help'")
    print(f"simpleFoam -help exit code: {result.exit_code}")
except Exception as e:
    print(f"Error: {e}")
