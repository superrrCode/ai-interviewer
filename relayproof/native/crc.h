#ifndef RELAY_CRC_H
#define RELAY_CRC_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint32_t relay_crc32(const unsigned char *data, size_t n);
#ifdef __cplusplus
}
#endif
#endif
