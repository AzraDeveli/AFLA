// Hal implementation that drives the Gazebo world instead of UNO Q pins.
//
//   setBelt        -> /model/conveyor/link/belt/track_cmd_vel   (Double, m/s)
//   setTrayAngle   -> /model/tray/joint/hinge/0/cmd_pos          (Double, rad)
//                     with MG996R-like slew rate (~350 deg/s)
//   setArmAngle    -> /model/camera_arm/joint/swing/0/cmd_pos    (Double, rad)
//                     same slew; 0 deg = above the tray, 180 = below it
//   setWhite/setUv -> /world/<w>/light_config service (white_led, uv_led)
//                     + /afla/sim/white, /afla/sim/uv (Double 0..1) for the
//                     fluorescence emulator and monitoring
//   figOnTray      <- /afla/ir (fixed gpu_lidar aimed at the tray at 42 deg)
//   lidClosed      <- /afla/sim/lid_closed (Boolean, default true)
//   estopActive    <- /afla/sim/estop      (Boolean, default false)
//   nowMs          <- /world/<w>/clock (simulation time) or wall clock
#pragma once

#include <atomic>
#include <functional>
#include <mutex>
#include <string>

#include <gz/msgs/boolean.pb.h>
#include <gz/msgs/clock.pb.h>
#include <gz/msgs/double.pb.h>
#include <gz/msgs/laserscan.pb.h>
#include <gz/msgs/light.pb.h>
#include <gz/transport/Node.hh>

#include "afla/hal.h"

struct GzHalConfig {
  std::string world = "afla";
  bool wall_clock = false;
  double belt_speed = 0.06;          // m/s (40 rpm motor, 14 mm roller)
  double servo_deg_per_s = 350.0;    // MG996R at 6 V: 0.17 s / 60 deg
  double ir_threshold_m = 0.077;     // range below this = fig on tray (tray >= 0.082, 12 mm fig <= 0.072)
  double white_intensity = 0.45;     // Gazebo light intensity at duty 255 (tray ~130: leaves
                                     // headroom so white + ambient never saturates)
  double uv_intensity = 1.0;
};

class GzHal : public afla::Hal {
 public:
  explicit GzHal(const GzHalConfig& cfg);

  // Called on lid-open / e-stop edges (the "interrupt").
  void onSafetyEdge(std::function<void()> isr) { isr_ = std::move(isr); }
  // Must be called regularly from the main loop (servo slew, refresh).
  void update();
  bool clockReady() const { return cfg_.wall_clock || sim_ms_.load() > 0; }

  uint32_t nowMs() override;
  void setBelt(bool run) override;
  void setWhite(uint8_t duty) override;
  void setUv(uint8_t duty) override;
  void setTrayAngle(int16_t deg) override;
  void setArmAngle(int16_t deg) override { arm_target_deg_ = deg; }
  bool figOnTray() override { return fig_.load(); }
  bool lidClosed() override { return lid_closed_.load(); }
  bool estopActive() override { return estop_.load(); }
  void showStatus(afla::State state, afla::Fault fault) override;

 private:
  struct LightSpec {
    std::string name;
    double pos[3];
    double dir[3];
    double rgb[3];
  };
  void sendLight(const LightSpec& spec, double intensity);
  void publishTray();
  void publishArm();

  GzHalConfig cfg_;
  gz::transport::Node node_;
  gz::transport::Node::Publisher belt_pub_, tray_pub_, arm_pub_, white_pub_, uv_pub_;
  std::function<void()> isr_;

  std::atomic<uint64_t> sim_ms_{0};
  std::atomic<bool> fig_{false};
  std::atomic<bool> lid_closed_{true};
  std::atomic<bool> estop_{false};
  int ir_hits_ = 0;

  bool belt_on_ = false;
  int uv_duty_ = -1, white_duty_ = -1;
  double tray_target_deg_ = 90.0, tray_deg_ = 90.0;
  double arm_target_deg_ = 0.0, arm_deg_ = 0.0;
  uint32_t last_update_ms_ = 0, last_refresh_ms_ = 0;
  LightSpec white_spec_, uv_spec_;
};
