import os
import subprocess
import tempfile
import time
import uuid
import sys

IMAGE = "eclipse-temurin:21-jdk"
TIME_LIMIT = 2  # seconds


def run_in_container(workdir, command, stdin="", readonly=True, timeout=15):
    name = f"judge-{uuid.uuid4().hex}"
    mode = "ro" if readonly else "rw"
    if sys.platform == "win32":
        user = "1000:1000"
    else:
        user = f"{os.getuid()}:{os.getgid()}"

    docker_cmd = [
        "docker", "run", "-i", "--init", "--name", name,
        "--network", "none",
        "--memory", "256m", "--memory-swap", "256m",
        "--cpus", "1", "--pids-limit", "128",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--read-only", "--tmpfs", "/tmp",
        "--user", user,
        "-v", f"{workdir}:/code:{mode}", "-w", "/code",
        IMAGE, *command,
    ]

    result = {"code": None, "stdout": "", "stderr": "",
              "oom": False, "timed_out": False, "time": 0.0}
    start = time.perf_counter()
    try:
        proc = subprocess.run(docker_cmd, input=stdin, capture_output=True,
                              text=True, errors="replace", timeout=timeout)
        result.update(code=proc.returncode, stdout=proc.stdout,
                      stderr=proc.stderr, time=time.perf_counter() - start)
        inspect = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.OOMKilled}}", name],
            capture_output=True, text=True)
        result["oom"] = inspect.stdout.strip() == "true"
    except subprocess.TimeoutExpired:
        result["timed_out"] = True
    finally:
        # Always remove the container, even if it is still running
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    return result


def normalize(text):
    return [line.rstrip() for line in text.strip().splitlines()]


def run_code(code, language, tests):
    if language.lower() != "java":
        return {"verdict": "UNSUPPORTED LANGUAGE"}

    # A separate folder per submission, deleted automatically
    with tempfile.TemporaryDirectory() as workdir:
        with open(os.path.join(workdir, "Main.java"), "w", encoding="utf-8") as f:
            f.write(code)

        build = run_in_container(workdir, ["javac", "Main.java"],
                                 readonly=False, timeout=30)
        if build["code"] == 125:
            return {"verdict": "SYSTEM ERROR", "error": build["stderr"]}
        if build["code"] != 0:
            return {"verdict": "COMPILATION ERROR", "error": build["stderr"][:4000]}

        slowest = 0.0
        for i, test in enumerate(tests):
            run = run_in_container(
                workdir,
                ["timeout", "-k", "1", str(TIME_LIMIT), "java", "-Xmx200m", "Main"],
                stdin=test["Input"] + "\n",
                timeout=TIME_LIMIT + 10,
            )
            slowest = max(slowest, run["time"])

            if run["code"] == 125:
                verdict = "SYSTEM ERROR"
            elif run["oom"] or "java.lang.OutOfMemoryError" in run["stderr"]:
                verdict = "MEMORY LIMIT"
            elif run["timed_out"] or run["code"] in (124, 137):
                verdict = "TIMEOUT"
            elif run["code"] != 0:
                verdict = "RUNTIME ERROR"
            elif normalize(run["stdout"]) != normalize(test["Expected Output"]):
                verdict = "WRONG ANSWER"
            else:
                continue

            return {"verdict": verdict, "failed_at": i, "execution_time": slowest}

        return {"verdict": "PASSED", "execution_time": slowest}


if __name__ == "__main__":
    sample = """
import java.util.*;
public class Main {
    public static void main(String[] args) {
        while(true){
            System.out.println("Hello World");
        }
    }
}
"""
    print(run_code(sample, "java", [{"Input": "21", "Expected Output": "42"}]))