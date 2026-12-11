from fastapi import FastAPI
from Questions.Tests.tests import run_test
from run import run_code
from pydantic import BaseModel

class Submission(BaseModel):
    q_id : int
    language : str
    code : str

app = FastAPI()
@app.get('/')
def home():
    return {"data" : "Home"}

@app.post('/submit')
def submit(submission : Submission):
    tests = run_test(submission.q_id)
    if tests:
        return run_code(submission.code, submission.language, tests)
    else:
        return {"verdict" : "ERROR : Invalid Question ID"}

