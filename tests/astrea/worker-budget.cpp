#include "dxvk_astrea_workers.h"
using dxvk::astrea::compilerWorkerBudget;
static_assert(compilerWorkerBudget(12, 6) == 9);
static_assert(compilerWorkerBudget(6, 6) == 6);
static_assert(compilerWorkerBudget(8, 4) == 6);
static_assert(compilerWorkerBudget(2, 1) == 1);
static_assert(compilerWorkerBudget(0, 0) == 1);
static_assert(compilerWorkerBudget(12, 0) == 12);
static_assert(compilerWorkerBudget(4, 6) == 4);
static_assert(compilerWorkerBudget(128, 0) == 64);
constexpr bool bounded() {
  for (uint32_t logical = 1; logical <= 64; ++logical)
    for (uint32_t physical = 0; physical <= logical; ++physical) {
      auto count = compilerWorkerBudget(logical, physical);
      if (!count || count > logical || count < physical)
        return false;
    }
  return true;
}
static_assert(bounded());
int main() {
#ifdef _WIN32
  return dxvk::astrea::topologyWorkerBudget(12) ? 0 : 1;
#else
  return 0;
#endif
}
