#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>

#define A 1664525
#define C 1013904223

uint32_t lcg(uint32_t *state) {
    *state = (*state * A + C);
    return *state;
}

int main(int argc, char *argv[]) {
    if (argc != 3 && argc != 5) {
        printf("Usage: %s <bits> <output_file> [seed1 seed2]\n", argv[0]);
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

    uint32_t state = (uint32_t)time(NULL);
    if (argc == 5) {
        state = (uint32_t)strtoul(argv[3], NULL, 10);
    }
    if (state == 0) state = 1;

    long long bytes = bits / 8;
    int remaining_bits = bits % 8;

    for (long long i = 0; i < bytes; ++i) {
        lcg(&state);
        uint8_t byte = (uint8_t)(state & 0xFF);
        fputc(byte, f);
    }

    if (remaining_bits > 0) {
        lcg(&state);
        uint8_t byte = (uint8_t)(state & 0xFF);
        byte >>= (8 - remaining_bits);
        fputc(byte, f);
    }

    fclose(f);
    return 0;
}