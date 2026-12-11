#include "gz_hal.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <limits>

namespace {
constexpr double kPi = 3.14159265358979323846;

uint32_t wallMs() {
  using namespace std::chrono;
  static const auto t0 = steady_clock::now();
  return static_cast<uint32_t>(duration_cast<milliseconds>(steady_clock::now() - t0).count());
}
}  // namespace

GzHal::GzHal(const GzHalConfig& cfg) : cfg_(cfg) {
  // Light geometry must match sim/worlds/afla_cabin.sdf: light_config
  // replaces the whole light, so pose / direction / colour are re-sent.
  // Both LEDs ride on the camera arm: pose and direction are in its frame.
  white_spec_ = {"white_led", {0.028, 0, 0.097}, {-0.28, 0, -1}, {1, 1, 1}};
  uv_spec_ = {"uv_led", {-0.028, 0, 0.097}, {0.28, 0, -1}, {0.35, 0.05, 0.85}};

  belt_pub_ = node_.Advertise<gz::msgs::Double>("/model/conveyor/link/belt/track_cmd_vel");
  tray_pub_ = node_.Advertise<gz::msgs::Double>("/model/tray/joint/hinge/0/cmd_pos");
  arm_pub_ = node_.Advertise<gz::msgs::Double>("/model/camera_arm/joint/swing/0/cmd_pos");
  white_pub_ = node_.Advertise<gz::msgs::Double>("/afla/sim/white");
  uv_pub_ = node_.Advertise<gz::msgs::Double>("/afla/sim/uv");

  if (!cfg_.wall_clock) {
    node_.Subscribe<gz::msgs::Clock>("/world/" + cfg_.world + "/clock",
        [this](const gz::msgs::Clock& m) {
          const uint64_t ms = static_cast<uint64_t>(m.sim().sec()) * 1000 +
                              static_cast<uint64_t>(m.sim().nsec()) / 1000000;
          sim_ms_ = ms > 0 ? ms : 1;
        });
  }
  node_.Subscribe<gz::msgs::LaserScan>("/afla/ir", [this](const gz::msgs::LaserScan& m) {
    double best = std::numeric_limits<double>::infinity();
    for (double r : m.ranges())
      if (std::isfinite(r) && r < best) best = r;
    // E18-D80NK-like debounce: two consecutive scans (20 ms).
    ir_hits_ = best < cfg_.ir_threshold_m ? std::min(ir_hits_ + 1, 3) : 0;
    fig_ = ir_hits_ >= 2;
  });
  node_.Subscribe<gz::msgs::Boolean>("/afla/sim/lid_closed", [this](const gz::msgs::Boolean& m) {
    const bool was = lid_closed_.exchange(m.data());
    if (was && !m.data() && isr_) isr_();
  });
  node_.Subscribe<gz::msgs::Boolean>("/afla/sim/estop", [this](const gz::msgs::Boolean& m) {
    const bool was = estop_.exchange(m.data());
    if (!was && m.data() && isr_) isr_();
  });
}

uint32_t GzHal::nowMs() {
  return cfg_.wall_clock ? wallMs() : static_cast<uint32_t>(sim_ms_.load());
}

void GzHal::setBelt(bool run) {
  belt_on_ = run;
  gz::msgs::Double m;
  m.set_data(run ? cfg_.belt_speed : 0.0);
  belt_pub_.Publish(m);
}

void GzHal::sendLight(const LightSpec& s, double intensity) {
  gz::msgs::Light m;
  m.set_name(s.name);
  m.set_type(gz::msgs::Light::SPOT);
  m.mutable_pose()->mutable_position()->set_x(s.pos[0]);
  m.mutable_pose()->mutable_position()->set_y(s.pos[1]);
  m.mutable_pose()->mutable_position()->set_z(s.pos[2]);
  m.mutable_pose()->mutable_orientation()->set_w(1.0);
  m.mutable_direction()->set_x(s.dir[0]);
  m.mutable_direction()->set_y(s.dir[1]);
  m.mutable_direction()->set_z(s.dir[2]);
  m.mutable_diffuse()->set_r(s.rgb[0]);
  m.mutable_diffuse()->set_g(s.rgb[1]);
  m.mutable_diffuse()->set_b(s.rgb[2]);
  m.mutable_diffuse()->set_a(1.0);
  m.set_range(1.0);
  m.set_attenuation_constant(0.6);
  m.set_attenuation_linear(0.2);
  m.set_spot_inner_angle(0.6);
  m.set_spot_outer_angle(1.1);
  m.set_spot_falloff(1.0);
  m.set_cast_shadows(false);
  m.set_intensity(intensity);
  // Asynchronous: never block the control loop on Gazebo.
  std::function<void(const gz::msgs::Boolean&, const bool)> cb =
      [](const gz::msgs::Boolean&, const bool) {};
  node_.Request("/world/" + cfg_.world + "/light_config", m, cb);
}

void GzHal::setWhite(uint8_t duty) {
  if (duty == white_duty_) return;
  white_duty_ = duty;
  sendLight(white_spec_, cfg_.white_intensity * duty / 255.0);
  gz::msgs::Double m;
  m.set_data(duty / 255.0);
  white_pub_.Publish(m);
}

void GzHal::setUv(uint8_t duty) {
  if (duty == uv_duty_) return;
  uv_duty_ = duty;
  sendLight(uv_spec_, cfg_.uv_intensity * duty / 255.0);
  gz::msgs::Double m;
  m.set_data(duty / 255.0);
  uv_pub_.Publish(m);
}

void GzHal::setTrayAngle(int16_t deg) { tray_target_deg_ = deg; }

void GzHal::publishTray() {
  gz::msgs::Double m;
  // Hinge axis is +x: a positive angle raises the +y edge (right-hand
  // rule). Servo angles < 90 deg mean "clean" (+y bin), so the +y edge must
  // go down: angle = deg - 90.
  m.set_data((tray_deg_ - 90.0) * kPi / 180.0);
  tray_pub_.Publish(m);
}

void GzHal::publishArm() {
  gz::msgs::Double m;
  m.set_data(arm_deg_ * kPi / 180.0);  // +x axis: swings through -y
  arm_pub_.Publish(m);
}

static double slew(double cur, double target, double step) {
  const double err = target - cur;
  return std::fabs(err) <= step ? target : cur + (err > 0 ? step : -step);
}

void GzHal::update() {
  const uint32_t now = nowMs();
  const double dt = (now - last_update_ms_) / 1000.0;
  last_update_ms_ = now;
  // Servo slew towards the commanded angle.
  if (tray_deg_ != tray_target_deg_ && dt > 0 && dt < 1.0) {
    tray_deg_ = slew(tray_deg_, tray_target_deg_, cfg_.servo_deg_per_s * dt);
    publishTray();
  }
  if (arm_deg_ != arm_target_deg_ && dt > 0 && dt < 1.0) {
    arm_deg_ = slew(arm_deg_, arm_target_deg_, cfg_.servo_deg_per_s * dt);
    publishArm();
  }
  // Periodic refresh so late-joining subscribers get the current command.
  if (now - last_refresh_ms_ >= 200) {
    last_refresh_ms_ = now;
    publishTray();
    publishArm();
    gz::msgs::Double m;
    m.set_data(belt_on_ ? cfg_.belt_speed : 0.0);
    belt_pub_.Publish(m);
  }
}

void GzHal::showStatus(afla::State state, afla::Fault fault) {
  std::printf("[mcu] state=%s%s%s\n", afla::toString(state),
              fault != afla::Fault::None ? " fault=" : "",
              fault != afla::Fault::None ? afla::toString(fault) : "");
  std::fflush(stdout);
}
