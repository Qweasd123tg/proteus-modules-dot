/* Measure the worker from a new fork, not the Python fixture generator's
   inherited max-RSS high-water mark from before exec. */
#define _DEFAULT_SOURCE
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    int status;
    struct rusage usage = {0};
    pid_t child = fork();
    if (child < 0) return 3;
    if (child == 0) {
        execl(argv[1], argv[1], (char *)0);
        _exit(127);
    }
    if (wait4(child, &status, 0, &usage) != child || !WIFEXITED(status)) return 4;
    fprintf(stderr, "%ld\n", usage.ru_maxrss);
    return WEXITSTATUS(status);
}
