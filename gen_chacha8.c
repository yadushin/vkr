#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <stdint.h>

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
    srand(seed);

    long long bytes = (bits + 7) / 8;
    for (long long i = 0; i < bytes; ++i) {
        unsigned char byte = rand() & 0xFF;
        fputc(byte, f);
    }

    fclose(f);
    return 0;
}
