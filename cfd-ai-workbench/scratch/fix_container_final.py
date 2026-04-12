import docker
client = docker.from_env()
container_name = 'cfd-openfoam'
image_name = 'cfd-workbench/openfoam-v10:arm64'
host_path = '/Users/Zhuanz/Documents/Combination_Jerry_CFD'

try:
    try:
        c = client.containers.get(container_name)
        c.remove(force=True)
    except:
        pass
    
    print(f"Creating container with empty entrypoint...")
    container = client.containers.run(
        image_name,
        entrypoint="",
        command="tail -f /dev/null",
        name=container_name,
        volumes={host_path: {'bind': '/workspace', 'mode': 'rw'}},
        detach=True
    )
    print(f"Container created. Status: {container.status}")
    import time
    time.sleep(2)
    container.reload()
    print(f"Status after 2s: {container.status}")
    
    if container.status == 'running':
        print("Success! Container is stays alive.")
    else:
        print(f"Failed again. Logs: {container.logs().decode('utf-8')}")
except Exception as e:
    print(f"Error: {e}")
