def get_input():
    language = 'Java'
    code = '''
        import java.util.Scanner;

        public class Main {
            public static void main(String[] args) {
                Scanner sc = new Scanner(System.in);

                int a = sc.nextInt();
                int b = sc.nextInt();

                System.out.println(a + b);
            }
        }
    '''
    quest_id = 1

    return [(quest_id, code, language)]

