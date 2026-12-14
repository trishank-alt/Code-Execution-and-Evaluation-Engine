import os
from languages.base import LanguageAdapter

class JavaAdapter(LanguageAdapter):
    def prepare(self, code, workdir):
        source_path = os.path.join(workdir, "Main.java")

        with open(source_path, "w", encoding="utf-8") as file:
            file.write(code)

    def compile_command(self):
        return ["javac", "Main.java"]

    def execution_command(self):
        return ["java", "-Xmx200m", "Main"]