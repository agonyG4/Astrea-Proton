#include "dxvk_astrea_worker_stats.h"
#include <cassert>
#include <memory>
#include <mutex>
struct Owner {
  dxvk::DxvkPipelineWorkerCounters counters;
  std::mutex queue;
};
int main() {
  auto owner = std::make_unique<Owner>();
  auto base = reinterpret_cast<uintptr_t>(&owner->counters);
  auto total = reinterpret_cast<uintptr_t>(&owner->counters.total);
  auto done = reinterpret_cast<uintptr_t>(&owner->counters.completed);
  auto lock = reinterpret_cast<uintptr_t>(&owner->queue);
  assert(base % dxvk::CACHE_LINE_SIZE == 0);
  assert(total / dxvk::CACHE_LINE_SIZE != done / dxvk::CACHE_LINE_SIZE);
  assert(done / dxvk::CACHE_LINE_SIZE != lock / dxvk::CACHE_LINE_SIZE);
  owner->counters.total.fetch_add(1, std::memory_order_relaxed);
  owner->counters.completed.fetch_add(1, std::memory_order_relaxed);
  assert(owner->counters.total.load() == owner->counters.completed.load());
}
