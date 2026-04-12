import docker
client = docker.from_env()
container_name = 'cfd-openfoam'
image_name = 'cfd-workbench/openfoam-v10:arm64'
host_path = '/Users/Zhuanz/Documents/Combination_Jerry_CFD'

try:
    # Remove existing if it's broken
    try:
        c = client.containers.get(container_name)
        print(f"Found existing container {container_name}, removing...")
        c.remove(force=True)
    except:
        pass
    
    # Run new one
    print(f"Starting new container {container_name} with image {image_name}...")
    container = client.containers.run(
        image_name,
        command="tail -f /dev/null",
        name=container_name,
        volumes={host_path: {'bind': '/workspace', 'mode': 'rw'}},
        detach=True
    )
    print(f"Container {container_name} started successfully. ID: {container.id}")
    
    # Verification
    print("Verifying simpleFoam...")
    result = container.exec_run("bash -c 'source /opt/openfoam10/etc/bashrc && simpleFoam -help'")
    print(f"simpleFoam -help exit code: {result.exit_code}")
    if result.exit_code == 0:
        print("Verification SUCCESS.")
    else:
        print(f"Verification FAILED. Output: {result.output.decode('utf-8')}")

except Exception as e:
    print(f"Error: {e}")
