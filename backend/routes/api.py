from fastapi import FastAPI
from run import run_code

app = FastAPI()

@app.post("/")
def home():
    return {"status" : "OK"}

@app.post("/submit")
def submit_code(code : str, language : str):
    # write code for the function 
    
    return run_code(code, language)