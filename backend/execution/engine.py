#coordinates exection lifecycle
import tempfile

from languages.registry import get_language
from execution.sandbox import Sandbox
from execution.resource_limits import ResourceLimits


class ExecutionEngine:

    def __init__(self):
        self.sandbox = Sandbox()

    def execute(self, code, language, stdin=""):
        adapter = get_language(language)
        limits = ResourceLimits()

        with tempfile.TemporaryDirectory() as workdir:

            adapter.prepare(code, workdir)

            compile_command = adapter.compile_command()

            if compile_command:
                build = self.sandbox.run(
                    command=compile_command,
                    workdir=workdir,
                    writable=True,
                    limits=limits
                )

                if build["code"] != 0:
                    return {
                        "status": "COMPILATION_ERROR",
                        "stdout": build["stdout"],
                        "stderr": build["stderr"]
                    }

            result = self.sandbox.run(
                command=adapter.execution_command(),
                workdir=workdir,
                stdin=stdin,
                writable=False,
                limits=limits
            )

            return {
                "status": self._get_status(result),
                "stdout": result["stdout"],
                "stderr": result["stderr"],
                "exit_code": result["code"],
                "execution_time": result["time"]
            }

    def _get_status(self, result):
        if result["system_error"]:
            return "SYSTEM_ERROR"

        if result["timed_out"]:
            return "TIMEOUT"

        if result["oom"]:
            return "MEMORY_LIMIT"

        if result["output_limited"]:
            return "OUTPUT_LIMIT"

        if result["code"] != 0:
            return "RUNTIME_ERROR"

        return "COMPLETED"