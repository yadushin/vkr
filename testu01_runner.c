#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#if defined(__has_include)
#  if __has_include(<TestU01.h>)
#    include <TestU01.h>
#  elif __has_include(<bbattery.h>)
#    include <bbattery.h>
#  else
#    error "TestU01 headers not found. Install libtestu01-0-dev."
#  endif
#else
#  include <TestU01.h>
#endif

static unsigned long long get_bits_in_file(const char *path) {
    FILE *f = fopen(path, "rb");
    long bytes;
    if (!f) {
        return 0;
    }
    if (fseek(f, 0L, SEEK_END) != 0) {
        fclose(f);
        return 0;
    }
    bytes = ftell(f);
    fclose(f);
    if (bytes < 0) {
        return 0;
    }
    return (unsigned long long)bytes * 8ULL;
}

int main(int argc, char **argv) {
    const char *mode = "rabbit";
    const char *input_file;
    unsigned long long bits;

    if (argc < 2 || argc > 4) {
        fprintf(stderr, "Usage: %s [rabbit|alphabit] <input_file> [nbits]\n", argv[0]);
        return 2;
    }

    if (argc == 2) {
        input_file = argv[1];
        bits = get_bits_in_file(input_file);
    } else {
        mode = argv[1];
        input_file = argv[2];
        bits = (argc == 4) ? strtoull(argv[3], NULL, 10) : get_bits_in_file(input_file);
    }
    if (bits == 0) {
        fprintf(stderr, "Cannot determine file size in bits for %s\n", input_file);
        return 1;
    }

    if (strcmp(mode, "rabbit") == 0) {
        bbattery_RabbitFile(input_file, bits);
    } else if (strcmp(mode, "alphabit") == 0) {
        bbattery_AlphabitFile(input_file, bits);
    } else {
        fprintf(stderr, "Unknown mode: %s (supported: rabbit, alphabit)\n", mode);
        return 2;
    }

    return 0;
}
