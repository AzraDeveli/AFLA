// TCP stand-in for Arduino_RouterBridge on the MCU side.
//
// Accepts one client (app/python/afla/platform/sim_bridge.py) and exchanges
// newline-delimited JSON. Incoming notify / call messages are queued and
// dispatched from poll(), i.e. on the main loop thread - the same contract
// as Bridge.provide_safe() on the real board.
#pragma once

#include <atomic>
#include <cstdint>
#include <deque>
#include <functional>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "mini_json.h"

class TcpBridge {
 public:
  using Params = std::vector<minijson::Value>;
  // Handlers return a JSON-encoded result ("null" for void).
  using Handler = std::function<std::string(const Params&)>;

  explicit TcpBridge(uint16_t port);
  ~TcpBridge();

  void provide(const std::string& method, Handler h) { handlers_[method] = std::move(h); }
  void notify(const std::string& method, const std::vector<int64_t>& params);
  // Dispatch queued messages. Call from the main loop.
  void poll();
  bool connected() const { return client_fd_.load() >= 0; }

 private:
  void acceptLoop();
  void readLoop(int fd);
  void sendLine(const std::string& line);

  uint16_t port_;
  int listen_fd_ = -1;
  std::atomic<int> client_fd_{-1};
  std::atomic<bool> stop_{false};
  std::thread accept_thread_;
  std::mutex send_mu_;
  std::mutex inbox_mu_;
  std::deque<std::string> inbox_;
  std::map<std::string, Handler> handlers_;
};
