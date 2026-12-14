    volatile uint32_t *hidden_words = (volatile uint32_t *)A;
    for (unsigned base = 0; base < rows * 32; base += 4) {
        uint32_t packed = 0;
        for (unsigned lane = 0; lane < 4; ++lane) {
            unsigned i = base + lane;
            int32_t v = scores[i] + bias1[i & 31];
            v = v <= 0 ? 0 : (v + (1 << (HIDDEN_SHIFT - 1))) >> HIDDEN_SHIFT;
            packed |= (uint32_t)(v > 127 ? 127 : v) << (8 * lane);
        }
        hidden_words[base / 4] = packed;
    }
