// AFLA - 3D printed parts of the inspection station.
//
// One parametric file. Every part is modelled in machine coordinates (mm):
//   origin = centre of the tray top surface, on the common axis of the tray
//            hinge and the camera arm
//   +x     = away from the belt, towards the post (belt at -x)
//   +y     = clean rail side, -y = suspicious rail side (the arm swings
//            through -y; +y above the tray is free for the IR sensor)
//   z      = up, floor at z = -AXIS_Z
// The same geometry is used in sim/worlds/afla_cabin.sdf (in metres).
//
// Export one part, laid out for printing:
//   openscad -D 'part="tray_frame"' -o stl/tray_frame.stl afla.scad
// or all of them with build.sh. part="assembly" shows the whole station.

part = "assembly";
arm_deg = 0;          // assembly view: 0 = top view, 180 = bottom view
tray_deg = 0;         // assembly view: tray tilt, + = towards +y (clean)

$fn = 64;
e = 0.01;

// --- machine layout -------------------------------------------------------
AXIS_Z = 220;         // floor -> axis (tray top)
TRAY = 80;            // tray outer size across the belt (y)
BELT_END = -18;       // belt end; its pushed fig stops ~17 mm further, at the centre
BELT_H = 10;          // belt top above the tray top
TRAY_X = [-16.5, 40]; // tray along the belt, 1.5 mm gap to the belt end
TRAY_T = 6;           // tray frame thickness
WINDOW_X = [-13.5, 28.5]; // clear opening under the mica; only 3 mm of frame on the
WINDOW_Y = 64;            // belt side, where the fig's tail lies. y: 8 mm frame the
                          // detector finds the tray by
MICA_X = [-15, 30];   // mica sheet 45 x 68 x 0.5 mm, glued into a pocket
MICA_Y = 68;
MICA_POCKET = 0.8;
STOPPER_H = 18;       // stopper wall at x = 34..40 (only a safety stop), above the tray top
LIP_H = 2;            // lips on the two rail sides: keep a fig from rolling off,
LIP_RUN = 5.5;        // ramped 20 deg inwards so a tilted fig still slides out
SHAFT_D = 8;          // steel or aluminium rod, tray hinge
SHAFT_CLR = 8.4;      // printed bore for the rod (rotating)
SHAFT_FIT = 8.15;     // printed bore for the rod (fixed with a grub screw)

ARM_R = 100;          // camera optical centre -> axis
TUBE_D = 16;          // fixed tube on the post, the arm hub turns on it
TUBE_X = [94, 146];   // tube from x = 94 to the post plate
HUB_X = [100, 118];   // arm hub on the tube
FLANGE_X = [118, 122];
GEAR_X = [122, 130];  // both gears, 8 mm face
GEAR_M = 1.5;         // module
GEAR_Z = 30;          // teeth, 1:1 so the servo's 180 deg = arm's 180 deg
GEAR_CD = GEAR_M * GEAR_Z;  // centre distance 45 mm
PLATE_X = [146, 152]; // post plate

// MG996R (check with calipers before printing: clones differ slightly)
SERVO_L = 40.7;       // along the ears
SERVO_W = 19.7;
SERVO_H = 37.0;       // top face (spline side) -> bottom
SERVO_EAR_FROM_TOP = 9.0;
SERVO_HOLES = [49.5, 10];   // ear hole spacing along L, across W
SERVO_SHAFT_FROM_END = 10.2;  // output axis -> near end of the body
SERVO_TOP_TO_HORN = 4.0;      // horn seat above the top face
HORN_PCD = 18;        // 25T aluminium disc horn: M3 holes on this circle
HORN_D = 25;

// rails
RIDGE_Z = -135;       // ridge of the splitter (0.135 m from the axis)
RAIL_END_Y = 200;
RAIL_END_Z = -210;    // 10 mm above the floor
RAIL_W = 80;          // inside width (along x)
RAIL_T = 3;
RAIL_WALL = 18;

M3 = 3.3; M3_NUT = 6.4; M4 = 4.4;

// --- helpers --------------------------------------------------------------
module xcyl(d, x0, x1) { translate([x0, 0, 0]) rotate([0, 90, 0]) cylinder(d = d, h = x1 - x0); }
module box(x, y, z) { translate([x[0], y[0], z[0]]) cube([x[1] - x[0], y[1] - y[0], z[1] - z[0]]); }

// Involute spur gear in the YZ plane, axis along x from x0 to x1.
function inv(r_b, t) = [r_b * (cos(t * 180 / PI) + t * sin(t * 180 / PI)),
                        r_b * (sin(t * 180 / PI) - t * cos(t * 180 / PI))];
function rot2(p, a) = [p[0] * cos(a) - p[1] * sin(a), p[0] * sin(a) + p[1] * cos(a)];
module gear2d(m, z, pa = 20, clearance = 0.15) {
  r_p = m * z / 2; r_b = r_p * cos(pa); r_a = r_p + m - clearance / 2; r_f = r_p - 1.25 * m;
  t_a = sqrt(pow(r_a / r_b, 2) - 1);
  // half tooth angle at the pitch circle, minus backlash
  inv_pa = tan(pa) - pa * PI / 180;
  half = (90 / z) + inv_pa * 180 / PI - clearance / r_p * 90 / PI;
  flank = [for (i = [0:8]) inv(r_b, t_a * i / 8)];
  union() {
    circle(r = max(r_f, 1), $fn = z * 4);
    for (k = [0:z - 1]) rotate(k * 360 / z)
      polygon(concat([[0, 0]],
                     [for (p = flank) rot2([p[0], -p[1]], half)],
                     [for (i = [8:-1:0]) rot2(flank[i], -half)]));
  }
}
module gear(x0, x1) { translate([x0, 0, 0]) rotate([0, 90, 0]) linear_extrude(x1 - x0) gear2d(GEAR_M, GEAR_Z); }

// Servo envelope with its output on the x axis, top face at x = top facing
// -x, body long side along +z (dir = 1) or -y (dir = -1). Used for
// pockets / clearance.
module servo_body(top, dir = 1, grow = 0) {
  off = SERVO_L / 2 - SERVO_SHAFT_FROM_END;
  rotate([dir == 1 ? 0 : -90, 0, 0])
    translate([top - grow, -SERVO_W / 2 - grow, off - SERVO_L / 2 - grow])
      cube([SERVO_H + 2 * grow, SERVO_W + 2 * grow, SERVO_L + 2 * grow]);
}
module servo_ear_holes(x0, x1, dir = 1) {
  off = SERVO_L / 2 - SERVO_SHAFT_FROM_END;
  rotate([dir == 1 ? 0 : -90, 0, 0])
    for (a = [-1, 1], b = [-1, 1])
      translate([x0, b * SERVO_HOLES[1] / 2, off + a * SERVO_HOLES[0] / 2])
        rotate([0, 90, 0]) cylinder(d = M3, h = x1 - x0);
}

// --- tray -----------------------------------------------------------------
module tray_frame() {
  difference() {
    union() {
      box(TRAY_X, [-TRAY / 2, TRAY / 2], [-TRAY_T, 0]);
      box([TRAY_X[1] - 6, TRAY_X[1]], [-TRAY / 2, TRAY / 2], [-e, STOPPER_H]);  // stopper, clear of the mica
      for (s = [-1, 1]) hull() {                                              // side lips
        box([TRAY_X[0], TRAY_X[1] - 5], s > 0 ? [TRAY / 2 - LIP_RUN, TRAY / 2] : [-TRAY / 2, -TRAY / 2 + LIP_RUN], [-1, 0]);
        box([TRAY_X[0], TRAY_X[1] - 5], s > 0 ? [TRAY / 2 - e, TRAY / 2] : [-TRAY / 2, -TRAY / 2 + e], [-1, LIP_H]);
      }
      // hinge boss, flat bottom flush with the frame
      intersection() {
        xcyl(18, TRAY_X[1] - e, 60);
        box([TRAY_X[1] - e, 61], [-10, 10], [-TRAY_T, 10]);
      }
      box([TRAY_X[1] - e, 52], [-9, 9], [-TRAY_T, 0]);
    }
    box(WINDOW_X, [-WINDOW_Y / 2, WINDOW_Y / 2], [-TRAY_T - e, 1]);
    box([MICA_X[0] - 0.2, MICA_X[1] + 0.2], [-MICA_Y / 2 - 0.2, MICA_Y / 2 + 0.2], [-MICA_POCKET, 1]);
    xcyl(SHAFT_FIT, 44, 61);                            // rod, glued or grub screw
    translate([54, 0, 0]) cylinder(d = M3, h = 20);      // M3 grub screw onto a flat on the rod
    translate([54, 0, 5]) cylinder(d = M3_NUT, h = 20, $fn = 6);
  }
}

// --- post -----------------------------------------------------------------
TRAY_SERVO_TOP = 175;   // top face of the tray servo (output on the axis)
ARM_SERVO_TOP = GEAR_X[1] + 3 + SERVO_TOP_TO_HORN;  // horn on the gear's +x side
ARM_SERVO_EAR = ARM_SERVO_TOP + SERVO_EAR_FROM_TOP;  // = 146 = PLATE_X[0]
module post_head() {
  difference() {
    union() {
      box(PLATE_X, [-36, 36], [-82, 26]);                                  // plate
      xcyl(TUBE_D, TUBE_X[0], PLATE_X[0] + e);                            // fixed tube
      xcyl(26, PLATE_X[0] - 6, PLATE_X[0] + e);                           // tube root
      // tray servo bracket: two cheeks and the ear plate
      for (s = [-1, 1]) box([PLATE_X[1] - e, TRAY_SERVO_TOP + SERVO_EAR_FROM_TOP + 4], s > 0 ? [13, 18] : [-18, -13], [-12, 46]);
      box([TRAY_SERVO_TOP + SERVO_EAR_FROM_TOP, TRAY_SERVO_TOP + SERVO_EAR_FROM_TOP + 4], [-18, 18], [-12, 46]);
      // foot onto the column
      box([PLATE_X[0], 172], [-22, 22], [-88, -82]);
      // IR bracket seat on the +y side
      box([PLATE_X[0] - 10, PLATE_X[0]], [30, 36], [-10, 26]);
    }
    xcyl(SHAFT_CLR, TUBE_X[0] - 1, TRAY_SERVO_TOP);                       // rod through tube and plate
    // tray servo: body clearance and ear holes
    servo_body(TRAY_SERVO_TOP, 1, 0.4);
    translate([TRAY_SERVO_TOP - 20, 0, 0]) xcyl(30, 0, 21);              // horn + coupler space
    servo_ear_holes(TRAY_SERVO_TOP + SERVO_EAR_FROM_TOP - 1, TRAY_SERVO_TOP + SERVO_EAR_FROM_TOP + 5);
    // arm servo: through the plate, ears on its -x face
    translate([0, 0, -GEAR_CD]) {
      servo_body(ARM_SERVO_TOP, -1, 0.4);
      servo_ear_holes(PLATE_X[0] - 1, PLATE_X[1] + 1, -1);
    }
    // column screws
    for (a = [-1, 1], b = [-1, 1]) translate([162 + a * 6, b * 14, -95]) cylinder(d = M4, h = 20);
    // IR bracket screws
    for (z = [0, 16]) translate([PLATE_X[0] - 11, 33, z]) rotate([0, 90, 0]) cylinder(d = M3, h = 20);
  }
}

module post_column() {
  difference() {
    union() {
      box([150, 174], [-22, 22], [-AXIS_Z + 4, -88]);                    // column
      box([120, 200], [-45, 45], [-AXIS_Z, -AXIS_Z + 5]);               // foot
      for (s = [-1, 1]) hull() {                                         // gussets
        box([150, 174], s > 0 ? [20, 22] : [-22, -20], [-AXIS_Z + 4, -AXIS_Z + 60]);
        box([150, 174], s > 0 ? [40, 42] : [-42, -40], [-AXIS_Z + 4, -AXIS_Z + 6]);
      }
      hull() for (x = [126, 196]) box([x, x + 2], [-4, 4], [-AXIS_Z + 4, x < 150 ? -AXIS_Z + 6 : -AXIS_Z + 50]);
    }
    for (a = [-1, 1], b = [-1, 1]) translate([162 + a * 6, b * 14, -110]) cylinder(d = 3.4, h = 30);  // M4 thread-forming / insert
    for (a = [-1, 1], b = [-1, 1]) translate([160 + a * 32, b * 36, -AXIS_Z - e]) cylinder(d = M4, h = 10);
  }
}

// --- camera arm -------------------------------------------------------------
BOOM_Z = [104, 114];
BOOM_X = [-45, 110];
ARM_HALF = 13;
module camera_arm() {
  difference() {
    union() {
      box([HUB_X[0], HUB_X[1]], [-ARM_HALF, ARM_HALF], [-ARM_HALF, ARM_HALF]);  // hub block
      intersection() {
        xcyl(40, FLANGE_X[0], FLANGE_X[1]);                                     // gear flange
        box(FLANGE_X, [-ARM_HALF, ARM_HALF], [-20, 20]);
      }
      box([HUB_X[0], HUB_X[0] + 10], [-ARM_HALF, ARM_HALF], [0, BOOM_Z[1]]);    // spoke
      box(BOOM_X, [-ARM_HALF, ARM_HALF], BOOM_Z);                               // boom
      hull() {                                                                  // corner gusset
        box([HUB_X[0] - 20, HUB_X[0] + 10], [-ARM_HALF, ARM_HALF], [BOOM_Z[0] - 1, BOOM_Z[0]]);
        box([HUB_X[0], HUB_X[0] + 10], [-ARM_HALF, ARM_HALF], [BOOM_Z[0] - 20, BOOM_Z[0]]);
      }
    }
    xcyl(TUBE_D + 0.4, HUB_X[0] - 1, FLANGE_X[1] + 1);
    for (a = [0, 120, 240]) rotate([a + 90, 0, 0]) translate([FLANGE_X[0] - 5, 16, 0]) rotate([0, 90, 0]) cylinder(d = M3, h = 10);
    for (x = [-41, 41]) translate([x, 0, BOOM_Z[0] - e]) cylinder(d = M3, h = 20);  // head screws
    translate([0, 0, BOOM_Z[0] - e]) cylinder(d = 10, h = 20);                     // USB cable
    // lightening slot in the boom
    box([-20, 80], [-6, 6], [BOOM_Z[0] - 1, BOOM_Z[1] + 1]);
  }
}

// gears: 30 T, module 1.5, 8 mm. The arm gear bolts to the hub flange, the
// servo gear to the servo's 25T aluminium disc horn.
module arm_gear() {
  difference() {
    gear(GEAR_X[0], GEAR_X[1]);
    xcyl(TUBE_D + 0.4, GEAR_X[0] - 1, GEAR_X[1] + 1);
    for (a = [0, 120, 240]) rotate([a + 90, 0, 0]) translate([GEAR_X[0] - 1, 16, 0]) rotate([0, 90, 0]) cylinder(d = M3, h = 10);
  }
}
module servo_gear() {
  translate([0, 0, -GEAR_CD]) difference() {
    gear(GEAR_X[0], GEAR_X[1]);
    xcyl(8, GEAR_X[0] - 1, GEAR_X[1] + 1);                         // spline screw access
    translate([GEAR_X[1] - 1.5, 0, 0]) xcyl(HORN_D + 0.4, 0, 2);   // horn seat
    for (a = [0:90:270]) rotate([a + 45, 0, 0]) translate([GEAR_X[0] - 1, HORN_PCD / 2, 0]) rotate([0, 90, 0]) cylinder(d = M3, h = 12);
  }
}

module hub_collar() {
  difference() {
    xcyl(26, TUBE_X[0], HUB_X[0] - 0.3);
    xcyl(TUBE_D + 0.2, TUBE_X[0] - 1, HUB_X[0]);
    translate([(TUBE_X[0] + HUB_X[0]) / 2, 0, 0]) cylinder(d = M3, h = 20);
  }
}

// tray coupler: 8 mm rod -> 25T aluminium disc horn of the tray servo
module tray_coupler() {
  x1 = TRAY_SERVO_TOP - SERVO_TOP_TO_HORN;  // horn face
  difference() {
    union() { xcyl(HORN_D, x1 - 4, x1); xcyl(16, x1 - 14, x1 - 4 + e); }
    xcyl(SHAFT_FIT, x1 - 15, x1 - 2);
    translate([x1 - 9, 0, 0]) cylinder(d = M3, h = 10);
    for (a = [0:90:270]) rotate([a + 45, 0, 0]) translate([x1 - 5, HORN_PCD / 2, 0]) rotate([0, 90, 0]) cylinder(d = M3, h = 6);
  }
}

// --- camera head ------------------------------------------------------------
// 32 x 32 mm USB camera board (M2 holes on 28 mm), two 20 mm LED star boards
// on 15.6 deg wedges aimed at the tray centre (white +x, 365 nm UV -x), and a
// 25 mm round slot for the yellow long-pass filter in front of the lens.
LED_X = 28;
LED_TILT = atan(LED_X / ARM_R);
module camera_head() {
  z1 = BOOM_Z[0];
  difference() {
    union() {
      box([-45, 45], [-20, 20], [z1 - 5, z1]);
      for (s = [-1, 1]) hull() {                       // LED wedges
        translate([s * LED_X, 0, z1 - 5]) rotate([0, s * LED_TILT, 0]) translate([0, 0, -6]) cylinder(d = 24, h = 6);
        translate([s * LED_X, 0, z1 - 5]) cylinder(d = 24, h = 1);
      }
      translate([0, 0, z1 - 9]) cylinder(d = 30, h = 4);  // filter ring
    }
    translate([0, 0, z1 - 20]) cylinder(d = 16, h = 30);   // lens
    translate([0, 0, z1 - 9 - e]) cylinder(d = 25.4, h = 2.2);  // filter slot (glue)
    for (a = [-1, 1], b = [-1, 1]) translate([a * 14, b * 14, z1 - 10]) cylinder(d = 2.2, h = 20);
    for (x = [-41, 41]) translate([x, 0, z1 - 10]) cylinder(d = M3, h = 20);
    for (s = [-1, 1]) translate([s * LED_X, 0, z1 - 5]) rotate([0, s * LED_TILT, 0]) {
      translate([0, 0, -6 - e]) cylinder(d = 20.4, h = 1.2);      // star seat (thermal glue)
      for (a = [0, 180]) rotate(a) translate([0, 7.5, -10]) cylinder(d = 2.5, h = 20);  // wires
    }
  }
}

// --- IR bracket ---------------------------------------------------------------
// E18-D80NK (M18 x 45 mm) fixed above the +y side, aimed at the tray centre
// 48 deg from vertical. The arm never sweeps this quarter.
IR_POS = [8, 60, 60];   // x: the beam must miss the belt end
IR_DIR_DEG = 48;   // from vertical, towards -y
module ir_bracket() {
  difference() {
    union() {
      box([IR_POS[0] + 6, PLATE_X[0] - 10], [30, 36], [IR_POS[2] - 4, IR_POS[2] + 4]);   // beam
      box([PLATE_X[0] - 22, PLATE_X[0] - 10], [30, 36], [-10, IR_POS[2] + 4]);              // riser
      hull() {
        translate(IR_POS) rotate([-IR_DIR_DEG, 0, 0]) translate([0, 0, -6]) cylinder(d = 28, h = 12);
        box([IR_POS[0] + 6, IR_POS[0] + 8], [30, 36], [IR_POS[2] - 4, IR_POS[2] + 4]);
      }
    }
    translate(IR_POS) rotate([-IR_DIR_DEG, 0, 0]) translate([0, 0, -20]) cylinder(d = 18.5, h = 40);  // M18 + two nuts
    for (z = [0, 16]) translate([PLATE_X[0] - 23, 33, z]) rotate([0, 90, 0]) cylinder(d = M3, h = 20);
  }
}

// --- rails ------------------------------------------------------------------
// One rail; the -y rail is the same part turned 180 deg about z. They meet at
// the ridge (y = 0, 135 mm below the axis: outside the 114 mm the arm head
// reaches) and run down to y = 200 at about 20.6 deg.
RAIL_ANG = atan((RIDGE_Z - RAIL_END_Z) / RAIL_END_Y);
RAIL_LEN = sqrt(pow(RAIL_END_Y, 2) + pow(RIDGE_Z - RAIL_END_Z, 2));
module rail() {
  translate([0, 0, RIDGE_Z]) rotate([-RAIL_ANG, 0, 0]) difference() {
    union() {
      box([-RAIL_W / 2 - RAIL_T, RAIL_W / 2 + RAIL_T], [0, RAIL_LEN], [-RAIL_T, 0]);
      // side walls start flat at the ridge so the swinging head clears them
      for (s = [-1, 1]) hull() {
        xs = s > 0 ? [RAIL_W / 2, RAIL_W / 2 + RAIL_T] : [-RAIL_W / 2 - RAIL_T, -RAIL_W / 2];
        box(xs, [0, 1], [-RAIL_T, 0]);
        box(xs, [60, RAIL_LEN], [-RAIL_T, RAIL_WALL]);
      }
    }
    for (x = [-25, 25]) translate([x, 4, -RAIL_T - 1]) cylinder(d = M3, h = 20);   // into the stand
  }
}
module rail_stand() {
  // A-frame under the ridge; the saddle follows the two rail slopes.
  difference() {
    hull() {
      box([-50, 50], [-40, 40], [-AXIS_Z, -AXIS_Z + 4]);
      box([-46, 46], [-9, 9], [RIDGE_Z - RAIL_T - 20, RIDGE_Z - RAIL_T - 8]);
    }
    for (s = [-1, 1]) translate([0, 0, RIDGE_Z]) rotate([s * RAIL_ANG, 0, 0])
      box([-60, 60], s > 0 ? [-60, 0] : [0, 60], [-RAIL_T, 60]);   // rail seats
    box([-34, 34], [-50, 50], [-AXIS_Z - 1, RIDGE_Z - 40]);         // open frame
    for (x = [-25, 25], s = [-1, 1]) translate([x, s * 4, RIDGE_Z - 40]) cylinder(d = 2.8, h = 40);
  }
}

// --- print layouts ----------------------------------------------------------
if (part == "tray_frame") translate([0, 0, TRAY_T]) tray_frame();
else if (part == "post_head") translate([0, 0, 88]) post_head();   // on its foot; support under the tube
else if (part == "post_column") translate([0, 0, AXIS_Z]) post_column();
else if (part == "camera_arm") rotate([90, 0, 0]) translate([0, ARM_HALF, 0]) camera_arm();
else if (part == "arm_gear") rotate([0, -90, 0]) translate([-GEAR_X[0], 0, 0]) arm_gear();
else if (part == "servo_gear") rotate([0, 90, 0]) translate([-GEAR_X[1], 0, GEAR_CD]) servo_gear();
else if (part == "hub_collar") rotate([0, -90, 0]) translate([-TUBE_X[0], 0, 0]) hub_collar();
else if (part == "tray_coupler") rotate([0, 90, 0]) translate([-(TRAY_SERVO_TOP - SERVO_TOP_TO_HORN), 0, 0]) tray_coupler();
else if (part == "camera_head") rotate([180, 0, 0]) translate([0, 0, -BOOM_Z[0]]) camera_head();
else if (part == "ir_bracket") rotate([90, 0, 0]) translate([0, -30, 0]) ir_bracket();
else if (part == "rail") translate([0, 0, RAIL_T]) rotate([RAIL_ANG, 0, 0]) translate([0, 0, -RIDGE_Z]) rail();
else if (part == "rail_stand") translate([0, 0, AXIS_Z]) rail_stand();
// machine coordinates, one part at a time (used by view.py)
else if (part == "m_tray_frame") rotate([-tray_deg, 0, 0]) tray_frame();
else if (part == "m_shaft") rotate([-tray_deg, 0, 0]) xcyl(SHAFT_D, 44, TRAY_SERVO_TOP - 6);
else if (part == "m_post") { post_head(); post_column(); hub_collar(); tray_coupler(); }
else if (part == "m_ir") { ir_bracket(); translate(IR_POS) rotate([-IR_DIR_DEG, 0, 0]) translate([0, 0, -5]) cylinder(d = 18, h = 45); }
else if (part == "m_arm") rotate([arm_deg, 0, 0]) { camera_arm(); arm_gear(); camera_head(); }
else if (part == "m_servo_gear") servo_gear();
else if (part == "m_servos") { servo_body(TRAY_SERVO_TOP); translate([0, 0, -GEAR_CD]) servo_body(ARM_SERVO_TOP, -1); }
else if (part == "m_rail_clean") rail();
else if (part == "m_rail_suspect") rotate([0, 0, 180]) rail();
else if (part == "m_rail_stand") rail_stand();
else if (part == "m_belt") box([-200, BELT_END], [-30, 30], [BELT_H - 20, BELT_H]);
else assembly();

module assembly() {
  color("gainsboro") rotate([-tray_deg, 0, 0]) tray_frame();
  color([0.85, 0.8, 0.6, 0.35]) rotate([-tray_deg, 0, 0]) box(MICA_X, [-MICA_Y / 2, MICA_Y / 2], [-0.5, 0]);
  color("silver") rotate([-tray_deg, 0, 0]) xcyl(SHAFT_D, 44, TRAY_SERVO_TOP - 6);
  color("dimgray") { post_head(); post_column(); hub_collar(); ir_bracket(); }
  color("steelblue") tray_coupler();
  color("darkslategray") rotate([arm_deg, 0, 0]) { camera_arm(); arm_gear(); camera_head(); }
  color("orange") servo_gear();
  color("seagreen") rail();
  color("royalblue") rotate([0, 0, 180]) rail();
  color("dimgray") rail_stand();
  color([0.1, 0.1, 0.4]) { servo_body(TRAY_SERVO_TOP); translate([0, 0, -GEAR_CD]) servo_body(ARM_SERVO_TOP, -1); }
  color("black") translate(IR_POS) rotate([-IR_DIR_DEG, 0, 0]) translate([0, 0, -5]) cylinder(d = 18, h = 45);
  // belt end (not printed here): top BELT_H above the tray, ends at BELT_END
  %box([-200, BELT_END], [-30, 30], [BELT_H - 20, BELT_H]);
}
