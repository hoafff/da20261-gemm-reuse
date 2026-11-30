/* Byte operations that Clang can emit even for freestanding C (e.g. struct copies). */
#include <stdint.h>
#include <string.h>

void *memcpy(void *restrict dest, const void *restrict src, size_t count) {
    unsigned char *to = dest;
    const unsigned char *from = src;
    for (size_t i = 0; i < count; ++i)
        to[i] = from[i];
    return dest;
}

void *memmove(void *dest, const void *src, size_t count) {
    unsigned char *to = dest;
    const unsigned char *from = src;
    if ((uintptr_t)to <= (uintptr_t)from) {
        for (size_t i = 0; i < count; ++i)
            to[i] = from[i];
    } else {
        while (count > 0) {
            --count;
            to[count] = from[count];
        }
    }
    return dest;
}

void *memset(void *dest, int value, size_t count) {
    unsigned char *to = dest;
    for (size_t i = 0; i < count; ++i)
        to[i] = (unsigned char)value;
    return dest;
}

int memcmp(const void *left, const void *right, size_t count) {
    const unsigned char *a = left;
    const unsigned char *b = right;
    for (size_t i = 0; i < count; ++i) {
        if (a[i] != b[i])
            return (int)a[i] - (int)b[i];
    }
    return 0;
}
