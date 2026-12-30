// Deterministic test doubles for the AFLA firmware core.
#pragma once

#include <string>
#include <vector>

#include "afla/controller.h"

struct FakeHal : afla::Hal {
  uint32_t t = 0;
  bool belt = false;
  uint8_t white = 0, uv = 0;
  int16_t tray = -1;
  int16_t arm = -1;
  int tilts_with_arm_down = 0;  // tray must never tilt into the swinging arm
  bool fig = false, lid = true, estop = false;
  // fig falls off when the tray is tilted (unless jammed)
  bool jammed = false;
  uint32_t uv_on_total = 0;  // accumulated UV on-time in ms
  uint32_t uv_longest = 0, uv_cur = 0;

  uint32_t nowMs() override { return t; }
  void setBelt(bool r) override { belt = r; }
  void setWhite(uint8_t d) override { white = d; }
  void setUv(uint8_t d) override { uv = d; }
  void setTrayAngle(int16_t d) override {
    tray = d;
    if (d != 90 && arm != 0) ++tilts_with_arm_down;
    if (d != 90 && !jammed) fig = false;
  }
  void setArmAngle(int16_t d) override { arm = d; }
  bool figOnTray() override { return fig; }
  bool lidClosed() override { return lid; }
  bool estopActive() override { return estop; }
};

struct Msg {
  std::string kind;
  uint32_t a, b, c;
};

struct FakeLink : afla::HostLink {
  std::vector<Msg> log;
  void requestFrame(uint32_t s, afla::Phase p, afla::View v) override {
    log.push_back({"capture", s, (uint32_t)p, (uint32_t)v});
  }
  void reportSorted(uint32_t s, afla::Verdict v, uint8_t f) override {
    log.push_back({"sorted", s, (uint32_t)v, f});
  }
  void reportEvent(afla::Event e, uint32_t a) override {
    log.push_back({"event", (uint32_t)e, a, 0});
  }
  int count(const std::string& k) const {
    int n = 0;
    for (auto& m : log) n += m.kind == k;
    return n;
  }
  bool hasEvent(afla::Event e) const {
    for (auto& m : log)
      if (m.kind == "event" && m.a == (uint32_t)e) return true;
    return false;
  }
  const Msg* last(const std::string& k) const {
    for (auto it = log.rbegin(); it != log.rend(); ++it)
      if (it->kind == k) return &*it;
    return nullptr;
  }
};
