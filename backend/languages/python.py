import os
from languages.base import LanguageAdapter

class PythonAdapter(LanguageAdapter):
    def prepare(self, code, workdir):
        source_path = os.path.join(workdir, "main.py")

        with open(source_path, "w", encoding="utf-8") as file:
            file.write(code)

    # def compile_command(self):
    #     return ["python", "-m", "py_compile", "main.py"]

    def execution_command(self):
        return ["python", "main.py"]