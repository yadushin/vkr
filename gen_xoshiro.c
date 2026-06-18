#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

#define CHACHA_BLOCK_SIZE 64

static uint32_t rotl32(uint32_t x, int n) {
    return (x << n) | (x >> (32 - n));
}

static void chacha8_block(uint32_t out[16], const uint32_t key[8], uint64_t counter, const uint32_t nonce[2]) {
    // Constants "expand 32-byte k"
    uint32_t state[16] = {
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        key[0], key[1], key[2], key[3],
        key[4], key[5], key[6], key[7],
        (uint32_t)counter,
        (uint32_t)(counter >> 32),
        nonce[0], nonce[1]
    };

    uint32_t working[16];
    memcpy(working, state, sizeof(state));

    for (int i = 0; i < 8; i++) {
        // Quarter round on columns/diagonals (8 rounds = 4 double rounds)
        #define QR(a,b,c,d) do { \
            working[a] += working[b]; working[d] ^= working[a]; working[d] = rotl32(working[d],16); \
            working[c] += working[d]; working[b] ^= working[c]; working[b] = rotl32(working[b],12); \
            working[a] += working[b]; working[d] ^= working[a]; working[d] = rotl32(working[d],8);  \
            working[c] += working[d]; working[b] ^= working[c]; working[b] = rotl32(working[b],7);  \
        } while(0)

        // Column round
        QR(0, 4,  8, 12);
        QR(1, 5,  9, 13);
        QR(2, 6, 10, 14);
        QR(3, 7, 11, 15);

        // Diagonal round
        QR(0, 5, 10, 15);
        QR(1, 6, 11, 12);
        QR(2, 7,  8, 13);
        QR(3, 4,  9, 14);
        #undef QR
    }

    for (int i = 0; i < 16; i++) {
        out[i] = working[i] + state[i];
    }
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

    // Prepare key: repeat seed 8 times to fill 256-bit key
    uint32_t key[8];
    for (int i = 0; i < 8; i++) {
        key[i] = seed;
    }
    uint32_t nonce[2] = {0, 0};
    uint64_t counter = 0;

    long long bytes = (bits + 7) / 8;
    uint32_t block[16];
    int pos_in_block = CHACHA_BLOCK_SIZE; // force new block first iteration

    for (long long i = 0; i < bytes; ++i) {
        if (pos_in_block >= CHACHA_BLOCK_SIZE) {
            chacha8_block(block, key, counter, nonce);
            counter++;
            pos_in_block = 0;
        }
        unsigned char byte = ((unsigned char*)block)[pos_in_block];
        pos_in_block++;
        fputc(byte, f);
    }

    fclose(f);
    return 0;
}