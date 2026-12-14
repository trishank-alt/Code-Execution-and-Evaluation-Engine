import pytest
from run import run_code

TESTS = [{"Input": "21", "Expected Output": "42"}]


def java(body):
    return ("public class Main { public static void main(String[] a) "
            "throws Exception { " + body + " } }")


@pytest.mark.parametrize("body, verdict", [
    ("System.out.println(42);", "PASSED"),
    ("System.out.println(41);", "WRONG ANSWER"),
    ("int x = ", "COMPILATION ERROR"),
    ("int z = 0; System.out.println(1 / z);", "RUNTIME ERROR"),
    ("while (true) {}", "TIMEOUT"),
    ("int[] x = new int[100_000_000];", "MEMORY LIMIT"),
    ('while (true) System.out.println("spam");', "OUTPUT LIMIT"),
])
def test_verdicts(body, verdict):
    assert run_code(java(body), "java", TESTS)["verdict"] == verdict