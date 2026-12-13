#include <stdbool.h>
#include <stdint.h>
#include <assert.h>
typedef uint64_t VkDeviceSize;
#define VKD3D_VA_BLOCK_SIZE (1ull << 21)
#define max(a,b) ((a)>(b)?(a):(b))
/* Power-of-two chunk sizes, bounded by the existing 2 MiB VA granularity. */
static bool astrea_chunk_retry_size(VkDeviceSize current, VkDeviceSize required, VkDeviceSize *next)
{
    VkDeviceSize minimum = max(required, VKD3D_VA_BLOCK_SIZE);

    if (current / 2 < minimum)
        return false;

    *next = current / 2;
    return true;
}


int main(void)
{
    const uint64_t mib = 1ull << 20;
    uint64_t next = 0;
    assert(astrea_chunk_retry_size(16*mib, 1*mib, &next) && next == 8*mib);
    assert(astrea_chunk_retry_size(8*mib, 1*mib, &next) && next == 4*mib);
    assert(astrea_chunk_retry_size(4*mib, 1*mib, &next) && next == 2*mib);
    assert(!astrea_chunk_retry_size(2*mib, 1*mib, &next));
    assert(astrea_chunk_retry_size(32*mib, 7*mib, &next) && next == 16*mib);
    assert(astrea_chunk_retry_size(16*mib, 7*mib, &next) && next == 8*mib);
    assert(!astrea_chunk_retry_size(8*mib, 7*mib, &next));
    for (uint64_t required = 1; required <= 8*mib; required += 4093)
    {
        uint64_t size = required < 2*mib ? 16*mib : 32*mib;
        unsigned retries = 0;
        while (astrea_chunk_retry_size(size, required, &next))
        {
            assert(next < size && next >= required && next >= 2*mib);
            size = next;
            assert(++retries <= 4);
        }
    }
    return 0;
}
