import os
import subprocess
import tempfile
import time
import uuid
import sys

IMAGE = "eclipse-temurin:21-jdk"

TIME_LIMIT = 2
OUTPUT_LIMIT = 64 * 1024
BUILD_MEMORY = "512m"
RUNTIME_MEMORY = "512m"
JAVA_HEAP = "200m"


def run_in_container(workdir, command, stdin="", readonly=True, timeout=15, memory=RUNTIME_MEMORY):
    name = f"judge-{uuid.uuid4().hex}"
    mode = "ro" if readonly else "rw"
    user = "1000:1000" if sys.platform == "win32" else f"{os.getuid()}:{os.getgid()}"

    docker_cmd = [
        "docker", "run", "-i", "--init", "--name", name,
        "--network", "none",
        "--memory", memory,
        "--memory-swap", memory,
        "--cpus", "1",
        "--pids-limit", "128",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--read-only",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
        "--user", user,
        "-v", f"{workdir}:/code:{mode}",
        "-w", "/code",
        IMAGE, *command
    ]

    result = {
        "code": None,
        "stdout": "",
        "stderr": "",
        "oom": False,
        "timed_out": False,
        "time": 0.0
    }

    start = time.perf_counter()

    try:
        proc = subprocess.run(
            docker_cmd,
            input=stdin,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout
        )

        result.update(
            code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            time=time.perf_counter() - start
        )

        inspect = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.OOMKilled}}", name],
            capture_output=True,
            text=True,
            timeout=5
        )

        result["oom"] = inspect.stdout.strip() == "true"

    except subprocess.TimeoutExpired:
        result["timed_out"] = True
        result["time"] = time.perf_counter() - start

    except FileNotFoundError:
        result["stderr"] = "Docker executable not found."

    except Exception as e:
        result["stderr"] = str(e)

    finally:
        subprocess.run(
            ["docker", "rm", "-f", name],
            capture_output=True,
            timeout=10
        )

    return result


def normalize(text):
    return [line.rstrip() for line in text.strip().splitlines()]


def compile_java(workdir):
    build = run_in_container(
        workdir,
        ["javac", "Main.java"],
        readonly=False,
        timeout=30,
        memory=BUILD_MEMORY
    )

    if build["code"] == 125:
        return {"success": False, "verdict": "SYSTEM ERROR", "error": build["stderr"]}

    if build["oom"]:
        return {"success": False, "verdict": "SYSTEM ERROR", "error": "Compiler exceeded memory limit."}

    if build["timed_out"]:
        return {"success": False, "verdict": "SYSTEM ERROR", "error": "Compilation timed out."}

    if build["code"] is None:
        return {"success": False, "verdict": "SYSTEM ERROR", "error": build["stderr"]}

    if build["code"] != 0:
        return {
            "success": False,
            "verdict": "COMPILATION ERROR",
            "error": build["stderr"][:4000]
        }

    return {"success": True, "verdict": "COMPILED"}


def execute_java(workdir, stdin):
    script = f"""
set +e
timeout -k 1 {TIME_LIMIT} java -Xmx{JAVA_HEAP} Main 2>/tmp/err | head -c {OUTPUT_LIMIT + 1}
program_status=${{PIPESTATUS[0]}}
head -c {OUTPUT_LIMIT} /tmp/err >&2
exit "$program_status"
"""

    return run_in_container(
        workdir,
        ["bash", "-c", script],
        stdin=stdin,
        readonly=True,
        timeout=TIME_LIMIT + 10,
        memory=RUNTIME_MEMORY
    )


def classify_verdict(run, expected_output):
    if run["code"] == 125:
        return "SYSTEM ERROR"

    if run["oom"] or "java.lang.OutOfMemoryError" in run["stderr"]:
        return "MEMORY LIMIT"

    if len(run["stdout"].encode("utf-8")) > OUTPUT_LIMIT:
        return "OUTPUT LIMIT"

    if run["timed_out"] or run["code"] in (124, 137):
        return "TIMEOUT"

    if run["code"] is None:
        return "SYSTEM ERROR"

    if run["code"] != 0:
        return "RUNTIME ERROR"

    if normalize(run["stdout"]) != normalize(expected_output):
        return "WRONG ANSWER"

    return "PASSED"


def run_code(code, language, tests):
    if language.lower() != "java":
        return {"verdict": "UNSUPPORTED LANGUAGE"}

    if not tests:
        return {"verdict": "SYSTEM ERROR", "error": "No test cases provided."}

    with tempfile.TemporaryDirectory() as workdir:
        source_path = os.path.join(workdir, "Main.java")

        with open(source_path, "w", encoding="utf-8") as f:
            f.write(code)

        compilation = compile_java(workdir)

        if not compilation["success"]:
            return {
                "verdict": compilation["verdict"],
                "error": compilation["error"]
            }

        slowest = 0.0

        for i, test in enumerate(tests):
            run = execute_java(workdir, test["Input"] + "\n")
            slowest = max(slowest, run["time"])

            verdict = classify_verdict(run, test["Expected Output"])

            if verdict != "PASSED":
                return {
                    "verdict": verdict,
                    "failed_at": i,
                    "execution_time": slowest
                }

        return {
            "verdict": "PASSED",
            "execution_time": slowest
        }


if __name__ == "__main__":
    sample = """
public class Main {
    public static void main(String[] args) {
        System.out.println(42);
    }
}
"""

    tests = [{"Input": "21", "Expected Output": "42"}]
    print(run_code(sample, "java", tests))