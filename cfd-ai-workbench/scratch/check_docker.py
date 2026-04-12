import docker
try:
    client = docker.from_env()
    print("Docker client initialized.")
    containers = client.containers.list()
    print(f"Active containers: {[c.name for c in containers]}")
except Exception as e:
    print(f"Error: {e}")
