// Unit tests for afla::Controller. No framework: each TEST registers itself,
// main() runs all and returns non-zero on failure (works with ctest).
#include <cstdio>
#include <functional>
#include <vector>

#include "fakes.h"

using namespace afla;

static std::vector<std::pair<const char*, std::function<void()>>>& registry() {
  static std::vector<std::pair<const char*, std::function<void()>>> r;
  return r;
}
static int g_failures = 0;
#define TEST(name)                                                   \
  static void name();                                                \
  static bool name##_reg = (registry().push_back({#name, name}), true); \
  static void name()
#define CHECK(cond)                                                  \
  do {                                                               \
    if (!(cond)) {                                                   \
      std::printf("  FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);  \
      ++g_failures;                                                  \
    }                                                                \
  } while (0)

// Test rig ------------------------------------------------------------------
struct Rig {
  FakeHal hal;
  FakeLink link;
  Config cfg;
  Controller ctrl;
  Rig() : ctrl(hal, link, cfg) { ctrl.begin(); }
  explicit Rig(const Config& c) : cfg(c), ctrl(hal, link, cfg) { ctrl.begin(); }

  // advance time in 1 ms steps, tracking UV on-time
  void run(uint32_t ms) {
    for (uint32_t i = 0; i < ms; ++i) {
      ++hal.t;
      ctrl.tick();
      if (hal.uv) {
        ++hal.uv_on_total;
        ++hal.uv_cur;
        if (hal.uv_cur > hal.uv_longest) hal.uv_longest = hal.uv_cur;
      } else {
        hal.uv_cur = 0;
      }
      ctrl.onHeartbeat();
    }
  }
  // run until the controller asks for a frame (or timeout)
  bool runUntilCapture(uint32_t max_ms = 2000) {
    size_t n = link.count("capture");
    for (uint32_t i = 0; i < max_ms; ++i) {
      run(1);
      if ((size_t)link.count("capture") > n) return true;
    }
    return false;
  }
  // full happy-path capture of one fig; returns the seq
  uint32_t captureAll(uint32_t ack_delay = 20) {
    for (int p = 0; p < 3; ++p) {
      CHECK(runUntilCapture());
      const Msg* m = link.last("capture");
      CHECK(m->b == (uint32_t)p);
      // lights must match the phase while the frame is being taken
      CHECK((hal.white > 0) == (p == 1));
      CHECK((hal.uv > 0) == (p == 2));
      run(ack_delay);
      ctrl.onFrameCaptured(m->a, (Phase)m->b);
    }
    return link.last("capture")->a;
  }
  // top view clean -> bottom view captured -> final verdict; tray tilting
  void inspectBothViews(Verdict bottom, uint32_t ack_delay = 20) {
    uint32_t seq = captureAll(ack_delay);
    CHECK(link.last("capture")->c == (uint32_t)View::Top);
    ctrl.onVerdict(seq, Verdict::Clean);
    run(2);
    CHECK(ctrl.state() == State::ArmMoving);
    CHECK(hal.arm == cfg.arm_bottom_deg);
    captureAll(ack_delay);
    CHECK(link.last("capture")->c == (uint32_t)View::Bottom);
    CHECK(link.last("capture")->a == seq);  // same fig, second view
    ctrl.onVerdict(seq, bottom);
    run(2);
    CHECK(ctrl.state() == State::ArmMoving);  // arm goes up before the tilt
    CHECK(hal.arm == cfg.arm_top_deg);
    CHECK(hal.tray == cfg.tray_level_deg);
    run(cfg.arm_move_ms);
    CHECK(ctrl.state() == State::Sorting);
    CHECK(hal.tilts_with_arm_down == 0);
  }
};

// Tests ---------------------------------------------------------------------

TEST(starts_safe) {
  Rig r;
  CHECK(r.ctrl.state() == State::Idle);
  CHECK(!r.hal.belt);
  CHECK(r.hal.uv == 0 && r.hal.white == 0);
  CHECK(r.hal.tray == 90);
  CHECK(r.hal.arm == r.cfg.arm_top_deg);
}

TEST(happy_path_clean) {
  Rig r;
  r.ctrl.command(Command::Start);
  CHECK(r.hal.belt);
  r.run(100);
  r.hal.fig = true;
  r.inspectBothViews(Verdict::Clean);
  CHECK(r.hal.uv == 0);
  CHECK(r.hal.tray == r.cfg.tray_clean_deg);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.link.last("sorted") && r.link.last("sorted")->b == (uint32_t)Verdict::Clean);
  CHECK(r.ctrl.counters().clean == 1);
  CHECK(r.ctrl.state() == State::Feeding);  // continues with next fig
  CHECK(r.hal.belt);
}

TEST(belt_overruns_then_stops_before_capture) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.run(50);
  r.hal.fig = true;
  r.run(2);
  CHECK(r.ctrl.state() == State::Settling);
  CHECK(r.hal.belt);  // still pushing the fig onto the tray
  r.run(r.cfg.feed_overrun_ms);
  CHECK(!r.hal.belt);
  CHECK(r.ctrl.state() == State::Settling);
  CHECK(r.runUntilCapture());
  CHECK(!r.hal.belt);  // never capture with a moving belt
}

TEST(lid_open_during_overrun_stops_belt) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.run(5);
  CHECK(r.hal.belt);
  r.hal.lid = false;
  r.run(1);
  CHECK(!r.hal.belt);
  r.hal.lid = true;
  r.ctrl.command(Command::Reset);
  r.run(r.cfg.feed_overrun_ms + 10);
  CHECK(!r.hal.belt);  // overrun must not resume after a fault
}

TEST(uv_off_while_waiting_for_verdict) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.captureAll();
  r.run(1);
  CHECK(r.ctrl.state() == State::AwaitVerdict);
  CHECK(r.hal.uv == 0);  // UV off right after the UV frame
}

TEST(suspicious_from_top_skips_bottom_view) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  uint32_t seq = r.captureAll();
  r.ctrl.onVerdict(seq, Verdict::Suspicious);
  r.run(2);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
  CHECK(r.hal.arm == r.cfg.arm_top_deg);  // arm never left the top
  CHECK(r.link.count("capture") == 3);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.ctrl.counters().suspicious == 1);
  CHECK(r.ctrl.counters().forced == 0);
}

TEST(suspicious_from_bottom_rejects) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.inspectBothViews(Verdict::Suspicious);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.ctrl.counters().suspicious == 1);
  CHECK(r.ctrl.counters().forced == 0);
}

TEST(bottom_frame_timeout_raises_arm_then_rejects) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  uint32_t seq = r.captureAll();
  r.ctrl.onVerdict(seq, Verdict::Clean);
  CHECK(r.runUntilCapture(r.cfg.arm_move_ms + 500));  // bottom dark, never acked
  r.run(2 * r.cfg.frame_timeout_ms + 200);
  CHECK(r.ctrl.state() == State::ArmMoving);
  CHECK(r.hal.arm == r.cfg.arm_top_deg);
  r.run(r.cfg.arm_move_ms);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
  CHECK(r.hal.tilts_with_arm_down == 0);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.link.last("sorted")->c & kSortForced);
}

TEST(early_verdict_is_kept) {
  // Linux may answer before the controller reaches AwaitVerdict.
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  for (int p = 0; p < 3; ++p) {
    CHECK(r.runUntilCapture());
    const Msg* m = r.link.last("capture");
    if (p == 2) r.ctrl.onVerdict(m->a, Verdict::Clean);
    r.ctrl.onFrameCaptured(m->a, (Phase)m->b);
  }
  r.run(2);
  CHECK(r.ctrl.state() == State::ArmMoving);  // clean from above: look below
  CHECK(r.hal.arm == r.cfg.arm_bottom_deg);
}

TEST(verdict_timeout_rejects_fig) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.captureAll();
  r.run(r.cfg.verdict_timeout_ms + 2);
  CHECK(r.link.hasEvent(Event::VerdictTimeout));
  CHECK(r.ctrl.state() == State::Sorting);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
  CHECK(r.hal.uv == 0);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.link.last("sorted")->c & kSortForced);
  CHECK(r.ctrl.counters().forced == 1);
}

TEST(frame_timeout_retries_then_rejects) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  CHECK(r.runUntilCapture());  // dark frame, never acked
  r.run(r.cfg.frame_timeout_ms + 1);
  CHECK(r.link.hasEvent(Event::FrameTimeout));
  CHECK(r.ctrl.state() == State::Illuminating);  // retry
  CHECK(r.runUntilCapture());
  r.run(r.cfg.frame_timeout_ms + 1);
  CHECK(r.ctrl.state() == State::Sorting);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
}

TEST(uv_never_exceeds_max_pulse) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  for (int p = 0; p < 2; ++p) {
    CHECK(r.runUntilCapture());
    const Msg* m = r.link.last("capture");
    r.ctrl.onFrameCaptured(m->a, (Phase)m->b);
  }
  // UV phase: Linux hangs completely
  r.run(3000);
  CHECK(r.hal.uv_longest <= r.cfg.uv_max_pulse_ms);
  CHECK(r.hal.uv == 0);
}

TEST(uv_respects_cooldown_between_pulses) {
  Config c;
  c.frame_timeout_ms = 1000;  // so the UV cap triggers the retry
  Rig r(c);
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  for (int p = 0; p < 2; ++p) {
    CHECK(r.runUntilCapture());
    const Msg* m = r.link.last("capture");
    r.ctrl.onFrameCaptured(m->a, (Phase)m->b);
  }
  // first pulse capped at uv_max_pulse_ms, then retry must wait uv_min_off
  uint32_t off_start = 0, gap = 0;
  bool was_on = false, seen_off = false;
  for (uint32_t i = 0; i < 2000; ++i) {
    r.run(1);
    if (was_on && !r.hal.uv) { off_start = r.hal.t; seen_off = true; }
    if (seen_off && !was_on && r.hal.uv && gap == 0) gap = r.hal.t - off_start;
    was_on = r.hal.uv;
  }
  CHECK(r.link.hasEvent(Event::UvPulseCapped));
  CHECK(gap >= r.cfg.uv_min_off_ms);
}

TEST(lid_open_latches_fault_and_cuts_outputs) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  for (int p = 0; p < 2; ++p) {
    CHECK(r.runUntilCapture());
    const Msg* m = r.link.last("capture");
    r.ctrl.onFrameCaptured(m->a, (Phase)m->b);
  }
  r.run(r.cfg.light_settle_ms / 2);  // UV on now
  CHECK(r.hal.uv > 0);
  r.hal.lid = false;
  r.run(1);
  CHECK(r.ctrl.state() == State::Fault);
  CHECK(r.ctrl.fault() == Fault::LidOpen);
  CHECK(r.hal.uv == 0 && r.hal.white == 0 && !r.hal.belt);
  // reset refused while still open
  r.ctrl.command(Command::Reset);
  CHECK(r.ctrl.state() == State::Fault);
  // start refused while faulted
  r.ctrl.command(Command::Start);
  CHECK(!r.ctrl.running());
  // close lid, reset: fig on tray is rejected as forced
  r.hal.lid = true;
  r.ctrl.command(Command::Reset);
  CHECK(r.ctrl.state() == State::Sorting);
  CHECK(r.hal.tray == r.cfg.tray_suspect_deg);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.ctrl.state() == State::Idle);  // run flag cleared by the fault
  CHECK(r.ctrl.counters().forced == 1);
}

TEST(estop_isr_cuts_outputs_immediately) {
  Rig r;
  r.ctrl.command(Command::Start);
  CHECK(r.hal.belt);
  r.hal.estop = true;
  r.ctrl.emergencyStop();  // as if called from the interrupt
  CHECK(!r.hal.belt && r.hal.uv == 0 && r.hal.white == 0);  // before tick
  r.run(1);
  CHECK(r.ctrl.fault() == Fault::EStop);
  r.hal.estop = false;
  r.ctrl.command(Command::Reset);
  CHECK(r.ctrl.state() == State::Idle);
}

TEST(unsafe_at_boot_faults) {
  FakeHal hal;
  hal.lid = false;
  FakeLink link;
  Controller c(hal, link);
  c.begin();
  CHECK(c.state() == State::Fault);
}

TEST(feed_empty_goes_idle) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.run(r.cfg.feed_timeout_ms + 2);
  CHECK(r.link.hasEvent(Event::FeedEmpty));
  CHECK(r.ctrl.state() == State::Idle);
  CHECK(!r.hal.belt);
}

TEST(host_lost_stops_feeding) {
  FakeHal hal;
  FakeLink link;
  Controller c(hal, link);
  c.begin();
  c.command(Command::Start);
  hal.fig = true;
  // no heartbeats at all from now on; let one fig time out
  for (int i = 0; i < 6000; ++i) { ++hal.t; c.tick(); }
  CHECK(link.hasEvent(Event::HostLost));
  CHECK(c.state() == State::Idle);
  CHECK(!hal.belt);
}

TEST(tray_jam_faults_after_retry) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.hal.jammed = true;
  uint32_t seq = r.captureAll();
  r.ctrl.onVerdict(seq, Verdict::Suspicious);
  r.run(2 * (r.cfg.sort_hold_ms + r.cfg.return_ms) + 10);
  CHECK(r.ctrl.fault() == Fault::TrayJam);
}

TEST(stale_messages_are_ignored) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  CHECK(r.runUntilCapture());
  const Msg* m = r.link.last("capture");
  r.ctrl.onFrameCaptured(m->a + 7, (Phase)m->b);  // wrong seq
  r.ctrl.onFrameCaptured(m->a, Phase::Uv);        // wrong phase
  r.run(1);
  CHECK(r.ctrl.state() == State::AwaitFrame);
  CHECK(r.link.hasEvent(Event::StaleMessage));
  r.ctrl.onVerdict(m->a + 1, Verdict::Clean);  // verdict for a future fig
  r.ctrl.onFrameCaptured(m->a, (Phase)m->b);
  r.run(1);
  CHECK(r.ctrl.phase() == Phase::White);
}

TEST(stop_finishes_current_fig) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  r.run(5);  // fig on the tray, cycle started
  r.ctrl.command(Command::Stop);
  r.inspectBothViews(Verdict::Clean);
  r.run(r.cfg.sort_hold_ms + r.cfg.return_ms + 5);
  CHECK(r.ctrl.counters().clean == 1);
  CHECK(r.ctrl.state() == State::Idle);
  CHECK(!r.hal.belt);
}

TEST(stop_while_feeding_stops_belt) {
  Rig r;
  r.ctrl.command(Command::Start);
  r.run(10);
  r.ctrl.command(Command::Stop);
  CHECK(r.ctrl.state() == State::Idle);
  CHECK(!r.hal.belt);
}

TEST(cycle_time_under_budget) {
  // A clean fig is inspected from both sides (two arm swings): the worst
  // case. With a responsive Linux side it stays under 4 s.
  Rig r;
  r.ctrl.command(Command::Start);
  r.hal.fig = true;
  const uint32_t t0 = r.hal.t;
  uint32_t seq = r.captureAll(30);
  r.run(150);  // inference time
  r.ctrl.onVerdict(seq, Verdict::Clean);
  r.captureAll(30);
  r.run(150);
  r.ctrl.onVerdict(seq, Verdict::Clean);
  while (r.ctrl.counters().clean == 0 && r.hal.t - t0 < 8000) r.run(1);
  const uint32_t dt = r.hal.t - t0;
  std::printf("  cycle time (both views): %u ms\n", (unsigned)dt);
  CHECK(dt < 4000);
}

int main() {
  for (auto& [name, fn] : registry()) {
    int before = g_failures;
    fn();
    std::printf("%s %s\n", g_failures == before ? "[ OK ]" : "[FAIL]", name);
  }
  std::printf("%d failure(s)\n", g_failures);
  return g_failures ? 1 : 0;
}
