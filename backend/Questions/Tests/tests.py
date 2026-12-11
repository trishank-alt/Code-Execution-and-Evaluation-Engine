def run_test(q_id : int):
    return tests.get(q_id)
    
tests = {
    1: [
        {
            "Input": "5 10",
            "Expected Output": "15"
        },
        {
            "Input": "100 200",
            "Expected Output": "300"
        },
        {
            "Input": "1000 2000",
            "Expected Output": "3000"
        }
    ]
}