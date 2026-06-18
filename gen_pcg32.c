#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

// xoshiro256** 1.0
static uint64_t s[4];

static inline uint64_t rotl(uint64_t x, int k) {
    return (x << k) | (x >> (64 - k));
}

static uint64_t splitmix64(uint64_t* x) {
    uint64_t z = (*x += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static uint64_t next(void) {
    const uint64_t result = rotl(s[1] * 5, 7) * 9;
    const uint64_t t = s[1] << 17;

    s[2] ^= s[0];
    s[3] ^= s[1];
    s[1] ^= s[2];
    s[0] ^= s[3];

    s[2] ^= t;
    s[3] = rotl(s[3], 45);

    return result;
}

int main(int argc, char *argv[]) {
    if (argc != 3 && argc != 4) {
        printf("Usage: %s <bits> <output_file> [seed]\n", argv[0]);
        return 1;
    }

    long long bits = atoll(argv[1]);
    if (bits <= 0) {
        fprintf(stderr, "bits must be > 0\n");
        return 1;
    }

    FILE *f = fopen(argv[2], "wb");
    if (!f) {
        perror("fopen");
        return 1;
    }

    unsigned int seed = (unsigned int)time(NULL);
    if (argc == 4) {
        seed = (unsigned int)strtoul(argv[3], NULL, 10);
    }

    // Initialize state with SplitMix64
    uint64_t sm = seed;
    s[0] = splitmix64(&sm);
    s[1] = splitmix64(&sm);
    s[2] = splitmix64(&sm);
    s[3] = splitmix64(&sm);

    long long bytes = (bits + 7) / 8;
    uint64_t buffer = 0;
    int buf_bits = 0;

    for (long long i = 0; i < bytes; ++i) {
        if (buf_bits < 8) {
            buffer = next();
            buf_bits = 64;
        }
        unsigned char byte = buffer & 0xFF;
        buffer >>= 8;
        buf_bits -= 8;
        fputc(byte, f);
    }

    fclose(f);
    return 0;
}



