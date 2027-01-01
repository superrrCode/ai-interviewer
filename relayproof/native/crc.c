#include "crc.h"
/* IEEE CRC-32, detects accidental corruption, not malicious tampering. */
uint32_t relay_crc32(const unsigned char *data, size_t n) {
    uint32_t crc = 0xffffffffu;
    for (size_t i=0;i<n;i++) {
        crc ^= data[i];
        for (unsigned b=0;b<8;b++)
            crc = (crc >> 1) ^ (0xedb88320u & (0u-(crc & 1u)));
    }
    return crc ^ 0xffffffffu;
}
