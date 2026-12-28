import http.client
import json
import select
import socket
import subprocess
import sys
import time

from lab import app_revision, ssh


def tunnel(hosts, folder, version, port):
    if not 1024 <= port <= 65535:
        sys.exit("Порт должен быть в диапазоне 1024–65535")
    address = "127.0.0.1"
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((address, port))
        except OSError:
            sys.exit(f"Порт {port} занят. Выберите свободный порт, например PORT=18083.")

    cmd = ssh(hosts["cp"], folder, "developer")
    dest = f"{address}:{port}:{hosts['worker']['node_ip']}:30081"
    args = [*cmd[:-1], "-o", "ExitOnForwardFailure=yes", "-N", "-T", "-L", dest, cmd[-1]]
    with subprocess.Popen(args, stdin=subprocess.DEVNULL) as proc:
        try:
            for _ in range(40):
                if proc.poll() is not None:
                    sys.exit("Не удалось открыть туннель SSH.")
                conn = http.client.HTTPConnection(address, port, timeout=3)
                try:
                    conn.request("GET", "/api/health")
                    response = conn.getresponse()
                    body = json.loads(response.read(65536))
                    if (response.status == 200 and body.get("version") == version and
                            body.get("revision") == app_revision() and body.get("node") == "worker"):
                        break
                except (OSError, http.client.HTTPException, ValueError):
                    pass
                finally:
                    conn.close()
                time.sleep(0.25)
            else:
                sys.exit("Не получен ожидаемый ответ приложения. Запустите make verify с той же версией.")

            print(f"HTTP 200 · {version} · http://{address}:{port}/", flush=True)
            if sys.stdin.isatty():
                print("Нажмите Enter, чтобы закрыть туннель.", flush=True)
                while proc.poll() is None:
                    if select.select([sys.stdin], [], [], 0.5)[0]:
                        sys.stdin.readline()
                        return
            else:
                proc.wait()
            if proc.returncode:
                sys.exit(f"Сеанс SSH завершился с кодом {proc.returncode}.")
        except KeyboardInterrupt:
            pass
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait()
