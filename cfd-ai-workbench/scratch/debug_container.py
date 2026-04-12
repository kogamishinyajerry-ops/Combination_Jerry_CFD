import docker
try:
    client = docker.from_env()
    container = client.containers.get('cfd-openfoam')
    print(f"Container ID: {container.id}")
    print(f"Status: {container.status}")
    print(f"State: {container.attrs['State']}")
    print("--- Logs ---")
    print(container.logs().decode('utf-8')[-2000:])
except Exception as e:
    print(f"Error: {e}")
