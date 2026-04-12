import docker
try:
    client = docker.from_env()
    print("Docker client initialized.")
    containers = client.containers.list(all=True)
    print(f"All containers: {[c.name for c in containers]}")
    # Search for anything with 'openfoam' or 'cfd' in the name
    cfd_related = [c.name for c in containers if 'openfoam' in c.name.lower() or 'cfd' in c.name.lower()]
    print(f"CFD related containers: {cfd_related}")
except Exception as e:
    print(f"Error: {e}")
