
from backend.languages.java import JavaAdapter
from backend.languages.python import PythonAdapter

LANGUAGES = {
    "java": JavaAdapter,
    "python": PythonAdapter
}

def get_language(language_name):
    language_name = language_name.lower()
    if language_name in LANGUAGES:
        return LANGUAGES[language_name]()
    else:
        raise ValueError(f"Unsupported language: {language_name}")