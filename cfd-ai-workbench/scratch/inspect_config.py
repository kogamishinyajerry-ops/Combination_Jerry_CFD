import docker
client = docker.from_env()
try:
    c = client.containers.get('cfd-openfoam')
    print(f"Image: {c.image.tags}")
    print(f"Binds: {c.attrs['HostConfig']['Binds']}")
    print(f"Command: {c.attrs['Config']['Cmd']}")
    print(f"Entrypoint: {c.attrs['Config']['Entrypoint']}")
except Exception as e:
    print(f"Error: {e}")
