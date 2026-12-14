import os
import subprocess
import threading
import time
import uuid

from backend.execution.resource_limits import ResourceLimits

def get_container_user():
    if os.name == "nt":
        return None

    return f"{os.getuid()}:{os.getgid()}"

class Sandbox:

    def __init__(self, image="eclipse-temurin:21-jdk"):
        self.image = image

    def run(
        self,
        command,
        workdir,
        stdin="",
        writable=False,
        limits=None
    ):
        limits = limits or ResourceLimits()
        container_name = f"sandbox-{uuid.uuid4().hex}"

        mount_mode = "rw" if writable else "ro"

        user = get_container_user()

        docker_command = [
            "docker", "run",
            "-i",
            "--init",
            "--name", container_name,
            "--network", "none",

            "--memory", f"{limits.memory_limit_mb}m",
            "--memory-swap", f"{limits.memory_limit_mb}m",
            "--cpus", str(limits.cpu_limit),
            "--pids-limit", str(limits.pids_limit),

            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",

            "--user", user,

            "-v", f"{os.path.abspath(workdir)}:/code:{mount_mode}",
            "-w", "/code",

            self.image,
            *command
        ]
        if user:
            docker_command.extend(["--user", user])

        result = {
            "code": None,
            "stdout": "",
            "stderr": "",
            "oom": False,
            "timed_out": False,
            "output_limited": False,
            "system_error": False,
            "time": 0.0
        }

        stdout_data = bytearray()
        stderr_data = bytearray()
        output_exceeded = threading.Event()
        output_lock = threading.Lock()
        total_output = 0

        def collect(stream, buffer):
            nonlocal total_output

            while True:
                chunk = stream.read(4096)

                if not chunk:
                    break

                with output_lock:
                    remaining = limits.output_limit_bytes - total_output
                    accepted = max(0, min(len(chunk), remaining))

                    if accepted:
                        buffer.extend(chunk[:accepted])
                        total_output += accepted

                    if accepted < len(chunk):
                        output_exceeded.set()

        def send_input(stream):
            try:
                if stdin:
                    stream.write(stdin.encode("utf-8"))
                    stream.flush()
            except (BrokenPipeError, OSError):
                pass
            finally:
                try:
                    stream.close()
                except OSError:
                    pass

        process = None
        start = time.perf_counter()

        try:
            process = subprocess.Popen(
                docker_command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0
            )

            stdout_thread = threading.Thread(
                target=collect,
                args=(process.stdout, stdout_data),
                daemon=True
            )

            stderr_thread = threading.Thread(
                target=collect,
                args=(process.stderr, stderr_data),
                daemon=True
            )

            input_thread = threading.Thread(
                target=send_input,
                args=(process.stdin,),
                daemon=True
            )

            stdout_thread.start()
            stderr_thread.start()
            input_thread.start()

            while process.poll() is None:

                if time.perf_counter() - start >= limits.time_limit_seconds:
                    result["timed_out"] = True
                    self._kill(container_name)
                    break

                if output_exceeded.is_set():
                    result["output_limited"] = True
                    self._kill(container_name)
                    break

                time.sleep(0.01)

            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

            stdout_thread.join(timeout=5)
            stderr_thread.join(timeout=5)
            input_thread.join(timeout=1)

            result["code"] = process.returncode

            result["stdout"] = stdout_data.decode(
                "utf-8", errors="replace"
            )

            result["stderr"] = stderr_data.decode(
                "utf-8", errors="replace"
            )

            result["oom"] = self._was_oom_killed(container_name)

            if process.returncode == 125 and not result["timed_out"]:
                result["system_error"] = True

        except FileNotFoundError:
            result["system_error"] = True
            result["stderr"] = "Docker executable not found."

        except Exception as error:
            result["system_error"] = True
            result["stderr"] = str(error)

        finally:
            if process and process.poll() is None:
                self._kill(container_name)

                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

            self._remove(container_name)

            result["time"] = time.perf_counter() - start

        return result

    def _kill(self, container_name):
        try:
            subprocess.run(
                ["docker", "kill", container_name],
                capture_output=True,
                timeout=5
            )
        except (subprocess.TimeoutExpired, OSError):
            pass

    def _remove(self, container_name):
        try:
            subprocess.run(
                ["docker", "rm", "-f", container_name],
                capture_output=True,
                timeout=5
            )
        except (subprocess.TimeoutExpired, OSError):
            pass

    def _was_oom_killed(self, container_name):
        try:
            result = subprocess.run(
                [
                    "docker", "inspect",
                    "-f", "{{.State.OOMKilled}}",
                    container_name
                ],
                capture_output=True,
                text=True,
                timeout=5
            )

            return result.returncode == 0 and result.stdout.strip() == "true"

        except (subprocess.TimeoutExpired, OSError):
            return False