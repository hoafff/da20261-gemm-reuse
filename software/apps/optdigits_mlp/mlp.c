/* DA20261 r4.5. M normalized UCI bitmaps lie side by side in one fixed grid. */
#include <da20261.h>

enum { A = 0x1000, W1 = 0x1800, RAW_OR_C = 0x2000, W2 = 0x3000,
       BIAS1 = 0x3140, BIAS2 = 0x31c0, LABELS = 0x3200,
       CPU_W1T = 0x3280, CPU_W2T = 0x3a80 };

static inline void mark(unsigned value) {
    BARRIER();
    mailbox.marker = value;
    BARRIER();
}

static inline uint32_t nibble_counts(uint32_t x) {
    x -= (x >> 1) & 0x55555555u;
    return (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
}

static inline uint32_t features4(uint32_t hi, uint32_t lo) {
    return (hi & 255u) | ((lo & 255u) << 8) | ((hi & 0xff00u) << 8) | ((lo & 0xff00u) << 16);
}

static void preprocess(unsigned rows) {
    const volatile uint32_t *raw = (const volatile uint32_t *)RAW_OR_C;
    volatile uint32_t *dest = (volatile uint32_t *)A;
    for (unsigned cell = 0; cell < rows; ++cell) {
        const volatile uint32_t *ptr = raw + cell;
        for (unsigned block = 0; block < 8; ++block) {
            uint32_t p = nibble_counts(ptr[0]) + nibble_counts(ptr[rows]);
            uint32_t q = nibble_counts(ptr[2*rows]) + nibble_counts(ptr[3*rows]);
            uint32_t hi = ((p >> 4) & 0x0f0f0f0fu) + ((q >> 4) & 0x0f0f0f0fu);
            uint32_t lo = (p & 0x0f0f0f0fu) + (q & 0x0f0f0f0fu);
            *dest++ = features4(hi, lo);
            *dest++ = features4(hi >> 16, lo >> 16);
            ptr += 4*rows;
        }
    }
}

/* Prepacked RISC-V comparator. Each word load covers four signed inputs. */
static inline int32_t dot4(uint32_t a, uint32_t b) {
    int32_t result;
    __asm__(".insn r 0x33,4,4,%0,%1,%2" : "=r"(result) : "r"(a), "r"(b));
    return result;
}

__attribute__((noinline))
static void packed_fc(unsigned rows, unsigned n, unsigned k, const uint32_t *bt) {
    const uint32_t *a = (const uint32_t *)A;
    int32_t *c = (int32_t *)RAW_OR_C;
    unsigned words = k / 4;
    unsigned row = 0;
    for (; row+1 < rows; row += 2, a += 2*words, c += 2*n) {
        const uint32_t *b = bt;
        for (unsigned col = 0; col < n; col += 2, b += 2*words) {
            int32_t s00=0, s01=0, s10=0, s11=0;
            for (unsigned i=0; i<words; ++i) {
                uint32_t x=a[i], y=a[words+i], u=b[i], v=b[words+i];
                s00 += dot4(x,u); s01 += dot4(x,v);
                s10 += dot4(y,u); s11 += dot4(y,v);
            }
            c[col]=s00; c[col+1]=s01;
            c[n+col]=s10; c[n+col+1]=s11;
        }
    }
    if (row < rows) {
        const uint32_t *b = bt;
        for (unsigned col=0; col<n; col+=2, b+=2*words) {
            int32_t s0=0, s1=0;
            for (unsigned i=0; i<words; ++i) {
                uint32_t x=a[i];
                s0+=dot4(x,b[i]); s1+=dot4(x,b[words+i]);
            }
            c[col]=s0; c[col+1]=s1;
        }
    }
}

/* Both fully connected layers have an even number of output channels. */
__attribute__((noinline))
static void scalar_fc(unsigned rows, unsigned n, unsigned k, const int8_t *weights) {
    const int8_t *a = (const int8_t *)A;
    int32_t *c = (int32_t *)RAW_OR_C;
    for (unsigned row = 0; row < rows; ++row, a += k) {
        for (unsigned col = 0; col < n; col += 2) {
            int32_t s0 = 0, s1 = 0;
            const int8_t *weights_row = weights + col;
            for (unsigned i = 0; i < k; ++i, weights_row += n) {
                s0 += mul_i32(a[i], weights_row[0]);
                s1 += mul_i32(a[i], weights_row[1]);
            }
            *c++ = s0;
            *c++ = s1;
        }
    }
}

/* Pack four consecutive K entries of one column into each little-endian word. */
__attribute__((noinline))
static void transpose_weights(unsigned n, unsigned k, const uint8_t *src, uint32_t *dst) {
    for (unsigned col = 0; col < n; ++col) {
        const uint8_t *p = src + col;
        for (unsigned i = 0; i < k; i += 4, p += 4*n) {
            uint32_t x0 = p[0], x1 = p[n], x2 = p[2*n], x3 = p[3*n];
            *dst++ = x0 | (x1 << 8) | (x2 << 16) | (x3 << 24);
        }
    }
}

static int layer(unsigned rows, unsigned n, unsigned k, uint32_t w, uint32_t wt, unsigned cpu) {
    if (cpu == 2) {
        scalar_fc(rows,n,k,(const int8_t *)(uintptr_t)w);
        return 0;
    }
    if (cpu == 3)
        transpose_weights(n,k,(const uint8_t *)(uintptr_t)w,(uint32_t *)(uintptr_t)wt);
    if (cpu) {
        packed_fc(rows,n,k,(const uint32_t *)(uintptr_t)wt);
        return 0;
    }
    const struct gemm_job job = { rows, n, k, A, w, RAW_OR_C, 8192 };
    return (int)gemm_run(&job, DA20261_POLL);
}

static inline int8_t hidden_value(int32_t score, int32_t bias) {
    int32_t v = score + bias;
    v = v <= 0 ? 0 : (v + (1 << (HIDDEN_SHIFT - 1))) >> HIDDEN_SHIFT;
    return (int8_t)(v > 127 ? 127 : v);
}

int main(void) {
    unsigned rows = mailbox.m, cpu = mailbox.mode;
    if (!rows || rows>32 || cpu>3) return 10;
    const volatile int32_t *scores = (const volatile int32_t *)RAW_OR_C;
    const int32_t *bias1 = (const int32_t *)BIAS1, *bias2 = (const int32_t *)BIAS2;
    volatile int8_t *hidden = (volatile int8_t *)A;
    volatile int32_t *labels = (volatile int32_t *)LABELS;
    mark(1);
    preprocess(rows);
    mark(2);
    int err = layer(rows,32,64,W1,CPU_W1T,cpu);
    if (err) return err;
    mark(3);
#ifdef MLP_ROWWISE_ACTIVATION
    const volatile int32_t *next_score = scores;
    for (unsigned row = 0; row < rows; ++row) {
        const int32_t *next_bias = bias1;
        for (unsigned col = 0; col < 32; ++col)
            *hidden++ = hidden_value(*next_score++, *next_bias++);
    }
#else
    for (unsigned i = 0; i < rows * 32; ++i)
        hidden[i] = hidden_value(scores[i], bias1[i & 31]);
#endif
    mark(4);
    err = layer(rows,10,32,W2,CPU_W2T,cpu);
    if (err) return err;
    mark(5);
    for (unsigned r=0; r<rows; ++r, scores+=10) {
        int32_t highest=scores[0]+bias2[0];
        unsigned best=0;
        for (unsigned i=1; i<10; ++i) {
            int32_t v = scores[i]+bias2[i];
            if (v>highest) { best=i; highest=v; }
        }
        labels[r]=(int32_t)best;
    }
    mark(6);
    for (unsigned i=0; i<rows; ++i) da20261_put_i32(labels[i]);
    return 0;
}
