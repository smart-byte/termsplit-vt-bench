#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t monotonic_nanos(void) {
  struct timespec ts;
  if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
    perror("clock_gettime");
    exit(2);
  }
  return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

int main(int argc, char **argv) {
  if (argc < 4 || strcmp(argv[1], "--metrics") != 0) {
    fprintf(stderr, "usage: %s --metrics OUTPUT -- PROGRAM [ARG ...]\n", argv[0]);
    return 2;
  }
  int command_index = 3;
  if (strcmp(argv[3], "--") == 0) {
    command_index++;
  }
  if (command_index >= argc) {
    fprintf(stderr, "missing command\n");
    return 2;
  }

  const uint64_t started = monotonic_nanos();
  pid_t child = fork();
  if (child < 0) {
    perror("fork");
    return 2;
  }
  if (child == 0) {
    execvp(argv[command_index], &argv[command_index]);
    perror(argv[command_index]);
    _exit(127);
  }

  int status = 0;
  struct rusage usage;
  memset(&usage, 0, sizeof(usage));
  while (wait4(child, &status, 0, &usage) < 0) {
    if (errno != EINTR) {
      perror("wait4");
      return 2;
    }
  }
  const uint64_t elapsed = monotonic_nanos() - started;
  const int exit_code = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
  const int signal_number = WIFSIGNALED(status) ? WTERMSIG(status) : 0;
#if defined(__APPLE__)
  const uint64_t peak_rss_bytes = (uint64_t)usage.ru_maxrss;
#else
  const uint64_t peak_rss_bytes = (uint64_t)usage.ru_maxrss * UINT64_C(1024);
#endif

  FILE *output = fopen(argv[2], "wb");
  if (output == NULL) {
    perror(argv[2]);
    return 2;
  }
  fprintf(output,
          "{\"schema\":\"termsplit.vt-exec-metrics.v1\","
          "\"elapsed_ns\":%" PRIu64 ",\"user_seconds\":%.9f,"
          "\"system_seconds\":%.9f,\"peak_rss_bytes\":%" PRIu64
          ",\"minor_page_faults\":%ld,\"major_page_faults\":%ld"
          ",\"exit_code\":%d,\"signal\":%d}\n",
          elapsed,
          (double)usage.ru_utime.tv_sec + (double)usage.ru_utime.tv_usec / 1e6,
          (double)usage.ru_stime.tv_sec + (double)usage.ru_stime.tv_usec / 1e6,
          peak_rss_bytes, usage.ru_minflt, usage.ru_majflt, exit_code, signal_number);
  fclose(output);

  if (WIFEXITED(status)) {
    return WEXITSTATUS(status);
  }
  if (WIFSIGNALED(status)) {
    return 128 + WTERMSIG(status);
  }
  return 2;
}
