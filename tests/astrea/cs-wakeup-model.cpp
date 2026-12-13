#include <array>
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>

// Model the command stream's two shared queues and single consumer.
// Notification and queue mutation share the same mutex, as in DXVK.
struct Model {
  std::mutex mutex;
  std::condition_variable cond;
  std::array<std::vector<unsigned>, 2> queues;
  bool stopped = false;
  unsigned notifications = 0;
  void push(unsigned q, unsigned seq) {
    std::lock_guard<std::mutex> lock(mutex);
    const bool wake = queues[0].empty() && queues[1].empty();
    queues[q].push_back(seq);
    if (wake) {
      ++notifications;
      cond.notify_one();
    }
  }
};
int main() {
  constexpr unsigned N = 20000;
  for (unsigned repeat = 0; repeat < 8; ++repeat) {
    Model model;
    std::array<unsigned, 2> seen{};
    // Deterministic burst: only the first enqueue should notify.
    for (unsigned q = 0; q < 2; ++q)
      for (unsigned i = 0; i < 128; ++i)
        model.push(q, i);
    assert(model.notifications == 1);
    std::thread consumer([&] {
      for (;;) {
        std::array<std::vector<unsigned>, 2> local;
        {
          std::unique_lock<std::mutex> lock(model.mutex);
          model.cond.wait(lock, [&] {
            return model.stopped || !model.queues[0].empty() || !model.queues[1].empty();
          });
          if (model.stopped && model.queues[0].empty() && model.queues[1].empty())
            break;
          local.swap(model.queues);
        }
        for (unsigned q : {1u, 0u})
          for (unsigned i : local[q])
            assert(i == seen[q]++);
      }
    });
    std::thread a([&] {
      for (unsigned i = 128; i < N; ++i) {
        model.push(0, i);
        if (!(i % 31)) std::this_thread::yield();
      }
    });
    std::thread b([&] {
      for (unsigned i = 128; i < N; ++i) {
        model.push(1, i);
        if (!(i % 17)) std::this_thread::yield();
      }
    });
    a.join();
    b.join();
    {
      std::lock_guard<std::mutex> lock(model.mutex);
      model.stopped = true;
    }
    model.cond.notify_one();
    consumer.join();
    assert(seen[0] == N && seen[1] == N);
    assert(model.notifications < 2 * N);
    std::cout << "pass " << repeat << ": " << 2*N << " jobs, " << model.notifications << " work notifications\n";
  }
}
