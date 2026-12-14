from abc import ABC, abstractmethod


class LanguageAdapter(ABC):

    @abstractmethod
    def prepare(self, code, workdir):
        pass

    @abstractmethod
    def compile_command(self):
        pass

    @abstractmethod
    def execution_command(self):
        pass