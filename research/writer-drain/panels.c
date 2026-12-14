#include <da20261.h>

enum { M = 9, N = 9, K = 4, SENTINEL = 0x12345678 };

int main(void) {
  volatile int8_t *a = (volatile int8_t *)0x3000;
  volatile int8_t *b = (volatile int8_t *)0x3100;
  volatile int32_t *c = (volatile int32_t *)0x3200;
  volatile uint32_t *report = (volatile uint32_t *)0x3600;
  const struct gemm_job job = {M, N, K, 0x3000, 0x3100, 0x3200, 20000};
  unsigned bitmap[3] = {0, 0, 0}, changed = 0, wrong = 0;
  const uint32_t cookie = 0xd241c001;
  unsigned rc;
  if (report[14] == cookie) {
    report[14] = 0;
    rc = report[0];
  } else {
    for (unsigned i = 0; i < M * K; ++i)
      a[i] = i / K + 1;
    for (unsigned k = 0; k < K; ++k)
      for (unsigned j = 0; j < N; ++j)
        b[k * N + j] = j + 1;
    for (int i = -1; i <= M * N; ++i)
      c[i] = SENTINEL;
    rc = gemm_run(&job, DA20261_POLL);
    report[0] = rc;
    report[1] = gemm_event.code;
    report[2] = gemm_event.addr;
    report[3] = gemm_event.info;
    report[4] = gemm_event.panels;
    report[5] = gemm_event.pending;
    report[6] = gemm_event.after_ack;
    if (rc == GEMM_FATAL) {
      report[14] = cookie;
      (void)c[0]; // Deliberate protected load. The harness observes the trap
                  // before resetting.
      return 32;
    }
  }
  for (unsigned row = 0; row < M; ++row) {
    for (unsigned col = 0; col < N; ++col) {
      unsigned i = N * row + col;
      int value = c[i];
      if (value != SENTINEL) {
        bitmap[i / 32] |= 1u << (i % 32);
        ++changed;
        if (value != mul_i32(4 * (int)(row + 1), (int)(col + 1)))
          ++wrong;
      }
    }
  }
  report[7] = changed;
  report[8] = wrong;
  report[9] = bitmap[0];
  report[10] = bitmap[1];
  report[11] = bitmap[2];
  report[12] = (uint32_t)c[-1];
  report[13] = (uint32_t)c[M * N];
  if (wrong || c[-1] != SENTINEL || c[M * N] != SENTINEL)
    return 31;
  return rc;
}
