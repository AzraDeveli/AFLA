// AFLA MCU simulator.
//
// Runs the exact firmware core of app/sketch/src/afla on the host and wires
// it to Gazebo (GzHal) and to the Linux-side app (TcpBridge). This file is
// the simulation counterpart of app/sketch/sketch.ino - keep the RPC
// handlers in sync with it.
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>

#include "afla/controller.h"
#include "afla/protocol.h"
#include "gz_hal.h"
#include "tcp_bridge.h"

using namespace afla;

namespace {

volatile std::sig_atomic_t g_stop = 0;

class TcpLink : public HostLink {
 public:
  explicit TcpLink(TcpBridge& b) : b_(b) {}
  void requestFrame(uint32_t seq, Phase phase, View view) override {
    b_.notify(AFLA_RPC_CAPTURE, {seq, static_cast<int64_t>(phase), static_cast<int64_t>(view)});
  }
  void reportSorted(uint32_t seq, Verdict v, uint8_t flags) override {
    std::printf("[mcu] fig #%u -> %s%s\n", seq, toString(v), (flags & kSortForced) ? " (forced)" : "");
    std::fflush(stdout);
    b_.notify(AFLA_RPC_SORTED, {seq, static_cast<int64_t>(v), flags});
  }
  void reportEvent(Event e, uint32_t arg) override {
    if (e != Event::StateChanged) {
      std::printf("[mcu] event %d arg %u\n", static_cast<int>(e), arg);
      std::fflush(stdout);
    }
    b_.notify(AFLA_RPC_EVENT, {static_cast<int64_t>(e), arg});
  }

 private:
  TcpBridge& b_;
};

int64_t arg(const TcpBridge::Params& p, size_t i) {
  return i < p.size() ? p[i].i : 0;
}

void usage() {
  std::puts(
      "usage: afla_mcu_sim [--world NAME] [--port N] [--wall-clock]\n"
      "                    [--belt-speed M_S] [--white-intensity X]");
}

}  // namespace

int main(int argc, char** argv) {
  GzHalConfig hcfg;
  uint16_t port = 5555;
  for (int i = 1; i < argc; ++i) {
    const std::string a = argv[i];
    auto next = [&]() -> const char* {
      if (i + 1 >= argc) { usage(); std::exit(2); }
      return argv[++i];
    };
    if (a == "--world") hcfg.world = next();
    else if (a == "--port") port = static_cast<uint16_t>(std::atoi(next()));
    else if (a == "--wall-clock") hcfg.wall_clock = true;
    else if (a == "--belt-speed") hcfg.belt_speed = std::atof(next());
    else if (a == "--white-intensity") hcfg.white_intensity = std::atof(next());
    else { usage(); return a == "--help" ? 0 : 2; }
  }
  std::signal(SIGINT, [](int) { g_stop = 1; });
  std::signal(SIGTERM, [](int) { g_stop = 1; });

  GzHal hal(hcfg);
  TcpBridge bridge(port);
  TcpLink link(bridge);
  Controller ctrl(hal, link);
  hal.onSafetyEdge([&ctrl] { ctrl.emergencyStop(); });

  bridge.provide(AFLA_RPC_COMMAND, [&](const TcpBridge::Params& p) {
    ctrl.command(static_cast<Command>(arg(p, 0)));
    return std::string("null");
  });
  bridge.provide(AFLA_RPC_FRAME_DONE, [&](const TcpBridge::Params& p) {
    ctrl.onFrameCaptured(static_cast<uint32_t>(arg(p, 0)), static_cast<Phase>(arg(p, 1)));
    return std::string("null");
  });
  bridge.provide(AFLA_RPC_VERDICT, [&](const TcpBridge::Params& p) {
    ctrl.onVerdict(static_cast<uint32_t>(arg(p, 0)), static_cast<Verdict>(arg(p, 1)));
    return std::string("null");
  });
  bridge.provide(AFLA_RPC_HEARTBEAT, [&](const TcpBridge::Params&) {
    ctrl.onHeartbeat();
    return std::string("null");
  });
  bridge.provide(AFLA_RPC_STATUS, [&](const TcpBridge::Params&) {
    const Counters& c = ctrl.counters();
    char buf[96];
    std::snprintf(buf, sizeof(buf), "\"%d,%d,%u,%d,%u,%u,%u\"", static_cast<int>(ctrl.state()),
                  static_cast<int>(ctrl.fault()), ctrl.seq(), ctrl.running() ? 1 : 0, c.clean,
                  c.suspicious, c.forced);
    return std::string(buf);
  });

  std::printf("[mcu] waiting for Gazebo clock on /world/%s/clock ...\n", hcfg.world.c_str());
  std::fflush(stdout);
  while (!hal.clockReady() && !g_stop) std::this_thread::sleep_for(std::chrono::milliseconds(50));

  ctrl.begin();
  std::printf("[mcu] AFLA MCU simulator running (protocol v%d)\n", AFLA_PROTOCOL_VERSION);
  std::fflush(stdout);

  // Same shape as loop() on the board: RPC dispatch, then the state machine.
  while (!g_stop) {
    bridge.poll();
    ctrl.tick();
    hal.update();
    std::this_thread::sleep_for(std::chrono::microseconds(500));
  }
  hal.setUv(0);
  hal.setWhite(0);
  hal.setBelt(false);
  return 0;
}
