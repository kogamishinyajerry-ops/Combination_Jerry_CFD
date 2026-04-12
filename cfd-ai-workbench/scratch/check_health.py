import docker
client = docker.from_env()
container = client.containers.get('cfd-openfoam')
print(f"Status: {container.status}")
result = container.exec_run("uname -a")
print(f"uname -a exit code: {result.exit_code}")
print(f"uname -a output: {result.output.decode('utf-8')}")

# Try to check memory
result = container.exec_run("free -m")
print(f"free -m output: {result.output.decode('utf-8')}")
