// =============================================================================
// Haptic Motorcycle Glove - Parametric 3D CAD Model (NCKU Group 9)
// =============================================================================
// All parameters mirror `docs/mechanical/make_layout.py` & `glove_params.txt`.
// NOTE (2026-12-09): OUTDATED - the rev-2 upper-tier layout (round WS2812B, 40x20 antenna,
//   DRV2605L / switch slot positions) is only in anti/build_models.py. Use its STL files.
// Left Hand is the master; set HAND = "right" to mirror across YZ plane (X=0).
//
// Coordinate convention (Left Hand, palm down, dorsum facing +Z):
//   X+ : Thumb side (radial)
//   Y+ : Toward fingertips / knuckles (distal); Y- : Toward wrist
//   Z+ : Upward away from dorsum
// =============================================================================

$fn = 48;

// ---- Select Part & Hand ----
PART = "assembly";  // Options: "tpu_pad", "tpu_pad_flat", "bottom", "top",
                    //          "pod_base", "cap", "pod_bezel", "diffuser",
                    //          "grommet", "cable_clip", "housing_exploded", "assembly"
HAND = "left";      // "left" or "right"

// ---- Parameters (mm / deg) ----
HAND_W = 84.0;
IDX_W = 19.0;
GLOVE_T = 1.2;

XIAO_L = 21.0; XIAO_W = 17.8; XIAO_H = 3.5;
DRV_L  = 20.3; DRV_W  = 17.8; DRV_H  = 2.5;
BAT_L  = 35.0; BAT_W  = 30.0; BAT_T  = 5.0; BAT_SWELL = 0.5;
LRA_D  = 10.0; LRA_T  = 3.6;
LED_PCB = 7.0; LED_H  = 2.4;
SW_BODY = 6.0; SW_H   = 5.0;
CABLE_D = 1.8;

IN_W = 47.0;
IN_L = 33.0;
WALL = 1.8;
PAD_T = 1.5;
BASE_T = 1.2;
FOAM_T = 0.5;
WIRE_CLR = 2.0;
TOP_T = 1.8;
BASE_R = 80.0;
FLANGE = 4.0;
HOUSING_TO_KNUCKLE = 12.0;
USB_OPEN_W = 12.5;
USB_OPEN_H = 7.0;
LED_WIN_D  = 6.0;

POD_POS  = 20.0;
POD_L    = 16.0;
POD_H    = 12.0;
POD_P    = 8.5;
POD_TILT = 25.0;
CAP_D    = 9.0;
RIM      = 0.8;

PRINT_CLR  = 0.25;
M2_PILOT_D = 1.75;
M2_CLEAR_D = 2.3;
M2_HEAD_D  = 4.0;

// Derived
OUT_W = IN_W + 2 * WALL;             // 50.6
OUT_L = IN_L + 2 * WALL;             // 36.6
IN_H  = BAT_T + BAT_SWELL + FOAM_T + XIAO_H + WIRE_CLR; // 11.5
Z_FLOOR = BASE_T;                    // 1.2
Z_PCB   = Z_FLOOR + BAT_T + BAT_SWELL + FOAM_T; // 7.2
Z_SPLIT = 7.7;
Z_CEIL  = Z_FLOOR + IN_H;            // 12.7
Z_TOP   = Z_CEIL + TOP_T;            // 14.5 (+ 1.5 PAD_T = 16.0 mm)

HX = IN_W / 2;
HY = IN_L / 2;
USB_CX = 5.0 + XIAO_W / 2;           // +13.9
LED_CX = 0.0;
LED_CY = -HY + LED_PCB / 2;          // -13.0
LRA_CX = -HX + 0.25 + LRA_D / 2;     // -18.25
LRA_CY = 0.0;
CABLE_Y  = +10.0;
SWITCH_Y = +10.0;

R_FINGER = IDX_W / 2 + GLOVE_T;      // 10.7

LUG_CENTERS = [
    [-15.0,  OUT_L / 2 + 1.5],
    [+15.0,  OUT_L / 2 + 1.5],
    [-OUT_W / 2 - 1.5, -9.5],
    [+OUT_W / 2 + 1.5, -9.5],
];

// ============================================================== Helpers
module rrect2d(w, l, r) {
    offset(r = r) square([w - 2 * r, l - 2 * r], center = true);
}

module pill2d(len, wid, vertical = false) {
    if (vertical) rrect2d(wid, len, wid / 2 - 0.01);
    else          rrect2d(len, wid, wid / 2 - 0.01);
}

module m2_lug_2d(pos, r = 3.0) {
    translate([pos[0], pos[1]]) circle(r = r);
}

// ============================================================== 1. TPU Base Pad
module tpu_base_pad(curved = true) {
    fw = OUT_W + 2 * FLANGE;
    fl = OUT_L + 10.0; // generous 5 mm wrist/knuckle stitch flange
    difference() {
        union() {
            // Flange + lateral 15 mm strap wings
            intersection() {
                union() {
                    linear_extrude(height = 14, center = true)
                        union() {
                            rrect2d(fw, fl, 6.5);
                            rrect2d(69.6, 21.0, 3.2);
                        }
                }
                if (curved) {
                    // Intersect with R80 dorsum cylindrical shell
                    difference() {
                        translate([0, 0, -BASE_R + PAD_T + 1.6])
                            rotate([90, 0, 0])
                                cylinder(h = fl + 10, r = BASE_R + 6.0, center = true, $fn = 128);
                        translate([0, 0, -BASE_R])
                            rotate([90, 0, 0])
                                cylinder(h = fl + 12, r = BASE_R, center = true, $fn = 128);
                    }
                } else {
                    translate([0, 0, 0]) cube([100, 100, 3.1], center = false);
                }
            }
            // Flat housing cradle seat + 1.6 mm perimeter rim
            difference() {
                intersection() {
                    translate([0, 0, -10])
                        linear_extrude(height = 10 + PAD_T + 1.6)
                            rrect2d(OUT_W + 2 * PRINT_CLR + 2.8, OUT_L + 2 * PRINT_CLR + 2.8, 5.9);
                    if (curved) {
                        difference() {
                            translate([0, 0, -20]) cube([100, 100, 40], center = true);
                            translate([0, 0, -BASE_R])
                                rotate([90, 0, 0])
                                    cylinder(h = fl + 12, r = BASE_R, center = true, $fn = 128);
                        }
                    } else {
                        translate([-50, -50, 0]) cube([100, 100, 20]);
                    }
                }
                // Flat pocket for bottom shell
                translate([0, 0, PAD_T])
                    linear_extrude(height = 5)
                        rrect2d(OUT_W + 2 * PRINT_CLR, OUT_L + 2 * PRINT_CLR, 4.5 + PRINT_CLR);
            }
        }
        // Trim flange outer height to 1.5 mm above curved hand
        if (curved) {
            difference() {
                translate([0, 0, -BASE_R + 1.5])
                    rotate([90, 0, 0])
                        cylinder(h = fl + 14, r = BASE_R + 20, center = true, $fn = 128);
                union() {
                    translate([0, 0, -BASE_R + 1.5])
                        rotate([90, 0, 0])
                            cylinder(h = fl + 16, r = BASE_R, center = true, $fn = 128);
                    translate([0, 0, -20])
                        linear_extrude(height = 40)
                            rrect2d(OUT_W + 2 * PRINT_CLR + 2.8, OUT_L + 2 * PRINT_CLR + 2.8, 5.9);
                }
            }
        }
        // Stitch holes (wrist & knuckle rows, avoiding knuckle M2 lugs at X = ±15)
        for (sx = [-20, -12, -4, 4, 12, 20])
            translate([sx, -21.6, -15]) cylinder(h = 30, d = 1.7);
        for (sx = [-22, -7.5, 0, 7.5, 22])
            translate([sx, 21.6, -15]) cylinder(h = 30, d = 1.7);
        for (sx = [-28.1, 28.1])
            for (sy = [-15.5, 15.5])
                translate([sx, sy, -15]) cylinder(h = 30, d = 1.7);
        // 15 mm velcro strap slots on wings
        for (sx = [-31.4, 31.4])
            translate([sx, 0, -15]) linear_extrude(height = 30) pill2d(15.0, 2.4, true);
    }
}

// ============================================================== 2. Main Housing Bottom
module housing_bottom() {
    difference() {
        union() {
            // Main box body
            linear_extrude(height = Z_SPLIT) rrect2d(OUT_W, OUT_L, 4.5);
            // Rain-lip interlocking inner rim
            translate([0, 0, Z_SPLIT - 0.05])
                linear_extrude(height = 0.95)
                    difference() {
                        rrect2d(IN_W + 1.7, IN_L + 1.7, 1.45);
                        rrect2d(IN_W, IN_L, 0.6);
                    }
            // 4 Exterior M2 screw lugs (above 1.6 mm TPU rim)
            for (p = LUG_CENTERS)
                translate([0, 0, 1.9]) linear_extrude(height = Z_SPLIT - 1.9) m2_lug_2d(p, 3.0);
        }
        // Inner cavity
        translate([0, 0, Z_FLOOR]) linear_extrude(height = 12) rrect2d(IN_W, IN_L, 0.6);
        // USB-C lower U-slot (wrist wall Y-)
        translate([USB_CX, -OUT_L / 2, 5.6 + 5]) cube([USB_OPEN_W, WALL * 3, 10], center = true);
        // Button cable exit U-slot (thumb wall X+)
        translate([OUT_W / 2, CABLE_Y, 5.6 + 5]) cube([WALL * 3, 4.4, 10], center = true);
        // Optional power switch slot (pinky wall X-)
        translate([-OUT_W / 2, SWITCH_Y, 6.2 + 5]) cube([WALL * 3, 8.0, 10], center = true);
        // M2 pilot holes
        for (p = LUG_CENTERS)
            translate([p[0], p[1], 1.5]) cylinder(h = 10, d = M2_PILOT_D);
    }
    // Internal features
    // 1. LRA circular cradle with wire notch
    translate([LRA_CX, LRA_CY, Z_FLOOR - 0.1])
        difference() {
            cylinder(h = 2.9, d = 12.2);
            translate([0, 0, -0.5]) cylinder(h = 4.0, d = 10.4);
            rotate([0, 0, -35]) translate([5, 0, 1.5]) cube([5, 3.5, 4], center = true);
        }
    // 2. Battery retention ribs
    for (sy = [-15.7, 15.7])
        translate([5.5, sy, Z_FLOOR + 1.55]) cube([31.0, 0.8, 3.3], center = true);
    // 3. Upper-tier PCB support pillars (top at Z_PCB = 7.2)
    for (pt = [[-21.5, -14.0], [-14.5, -14.0]])
        translate([pt[0], pt[1], Z_FLOOR - 0.1]) cylinder(h = Z_PCB - Z_FLOOR + 0.1, r = 1.8);
    translate([-18.25, 5.1, (Z_FLOOR + Z_PCB) / 2]) cube([8.5, 1.8, Z_PCB - Z_FLOOR], center = true);
    translate([0, -15.8, (Z_FLOOR + Z_PCB) / 2]) cube([7.0, 1.2, Z_PCB - Z_FLOOR], center = true);
}

// ============================================================== 3. Main Housing Top
module housing_top() {
    difference() {
        union() {
            // Vertical walls up to Z_CEIL + bevel crown to Z_TOP
            translate([0, 0, Z_SPLIT]) linear_extrude(height = 13.45 - Z_SPLIT) rrect2d(OUT_W, OUT_L, 4.5);
            hull() {
                translate([0, 0, 13.40]) linear_extrude(height = 0.05) rrect2d(OUT_W, OUT_L, 4.5);
                translate([0, 0, Z_TOP - 0.05]) linear_extrude(height = 0.05) rrect2d(OUT_W - 3.6, OUT_L - 3.6, 3.3);
            }
            // 4 Exterior M2 clearance lugs
            for (p = LUG_CENTERS)
                translate([0, 0, Z_SPLIT]) linear_extrude(height = 13.0 - Z_SPLIT) m2_lug_2d(p, 3.0);
        }
        // Main inner cavity
        translate([0, 0, Z_SPLIT - 1]) linear_extrude(height = Z_CEIL - Z_SPLIT + 1) rrect2d(IN_W, IN_L, 0.6);
        // Rain-lip mating groove
        translate([0, 0, Z_SPLIT - 0.5]) linear_extrude(height = 1.6) rrect2d(IN_W + 2.1, IN_L + 2.1, 1.65);
        // LED window + internal counterbore
        translate([LED_CX, LED_CY, Z_CEIL - 1]) cylinder(h = 4, d = LED_WIN_D + 0.2);
        translate([LED_CX, LED_CY, Z_CEIL - 0.5]) cylinder(h = 1.25, d = 7.8);
        // USB-C upper U-slot
        translate([USB_CX, -OUT_L / 2, (Z_SPLIT + 12.6) / 2 - 0.5]) cube([USB_OPEN_W, WALL * 3, 12.6 - Z_SPLIT + 1], center = true);
        // Cable grommet upper U-slot
        translate([OUT_W / 2, CABLE_Y, (Z_SPLIT + 9.9) / 2 - 0.5]) cube([WALL * 3, 4.4, 9.9 - Z_SPLIT + 1], center = true);
        // Optional power switch upper slot
        translate([-OUT_W / 2, SWITCH_Y, (Z_SPLIT + 9.2) / 2 - 0.5]) cube([WALL * 3, 8.0, 9.2 - Z_SPLIT + 1], center = true);
        // M2 clearance & head counterbores
        for (p = LUG_CENTERS) {
            translate([p[0], p[1], Z_SPLIT - 1]) cylinder(h = 8, d = M2_CLEAR_D);
            translate([p[0], p[1], 11.2]) cylinder(h = 4, d = M2_HEAD_D);
        }
    }
    // Internal FPC antenna locating rib + PCB hold-down posts
    translate([0, 7.4, Z_CEIL - 0.5]) cube([38.0, 0.8, 1.0], center = true);
    translate([8.0, 2.0, 10.8]) cylinder(h = Z_CEIL - 10.8, r = 1.5);
    translate([-19.8, 2.0, 9.8]) cylinder(h = Z_CEIL - 9.8, r = 1.5);
}

// ============================================================== 4-6. Index Finger Button Pod
module button_pod_base() {
    difference() {
        union() {
            // Curved finger-hugging sewing wings (R_FINGER = 10.7 mm)
            intersection() {
                translate([0, 0, -6]) linear_extrude(height = 10) rrect2d(17.0, 18.4, 3.2);
                difference() {
                    translate([0, 0, -R_FINGER]) rotate([0, 90, 0])
                        cylinder(h = 20, r = R_FINGER + 1.4, center = true, $fn = 64);
                    translate([0, 0, -R_FINGER]) rotate([0, 90, 0])
                        cylinder(h = 22, r = R_FINGER, center = true, $fn = 64);
                }
            }
            // Main pod body up to w = 7.2
            difference() {
                translate([0, 0, -5]) linear_extrude(height = 12.2) rrect2d(POD_L, POD_H, 2.8);
                translate([0, 0, -R_FINGER]) rotate([0, 90, 0])
                    cylinder(h = 22, r = R_FINGER, center = true, $fn = 64);
            }
        }
        // 6.3x6.3 tactile switch pocket (w = 1.5..5.2) + lead reliefs
        translate([0, 0, 1.5 + 3]) cube([6.3, 6.3, 6.0], center = true);
        translate([0, 0, 1.5 + 1.3]) cube([8.4, 4.4, 2.6], center = true);
        // Wrist-facing (-X) cable exit tunnel
        translate([-6.0, 0, 1.5 + 1.25]) cube([8.0, 2.4, 2.5], center = true);
        // Cap anti-rotation chamber (w = 5.2..7.5)
        translate([0, 0, 5.2]) linear_extrude(height = 3.0) {
            circle(d = 9.7);
            square([12.4, 4.5], center = true);
        }
        // 6 Stitch / elastic cord holes on curved wings
        for (vy = [-7.6, 7.6]) {
            translate([0, vy, -8]) cylinder(h = 16, d = 1.7);
            for (vx = [-4.8, 4.8])
                translate([vx, vy, -8]) linear_extrude(height = 16) pill2d(3.2, 1.6, false);
        }
    }
}

module button_cap() {
    difference() {
        union() {
            // Ergonomic domed Ø9.0 cap
            translate([0, 0, 5.75]) cylinder(h = 3.25, d = CAP_D);   // rests on the switch stem (w = 6.5)
            translate([0, 0, 9.0]) scale([1, 1, 0.28]) sphere(d = CAP_D);
            // Anti-rotation retention tabs along ±X
            translate([0, 0, 5.8]) linear_extrude(height = 1.3) rrect2d(11.7, 3.8, 0.6);
            // Tactile center bar
            translate([0, 0, 9.35]) linear_extrude(height = 0.5) pill2d(5.0, 1.1, false);
        }
        // Internal Ø3.7 tactile switch stem socket
        translate([0, 0, 5.65]) cylinder(h = 0.85, d = 3.7);       // socket ceiling at the stem tip
    }
}

module button_pod_bezel() {
    difference() {
        union() {
            translate([0, 0, 7.2]) linear_extrude(height = POD_P - 7.2) rrect2d(POD_L, POD_H, 2.8);
            hull() {
                translate([0, 0, POD_P]) linear_extrude(height = 0.05) rrect2d(POD_L, POD_H, 2.8);
                translate([0, 0, 9.55 + RIM - 0.05]) linear_extrude(height = 0.05)
                    rrect2d(POD_L - 1.2, POD_H - 1.0, 2.4);
            }
        }
        translate([0, 0, 7.0]) cylinder(h = 2.0, d = CAP_D + 0.6);
        translate([0, 0, POD_P]) cylinder(h = 9.55 + RIM - POD_P + 0.2, d1 = 9.6, d2 = 10.3);
    }
}

// ============================================================== 7-9. Diffuser, Grommet, Clip
module led_diffuser() {
    cylinder(h = 0.70, d = 7.5);
    cylinder(h = 1.85, d = 5.9);
    translate([0, 0, 1.85]) scale([1, 1, 0.25]) sphere(d = 5.9);
}

module cable_grommet() {
    difference() {
        union() {
            cylinder(h = 1.2, d = 6.0);
            translate([0, 0, 1.2]) cylinder(h = 1.8, d = 4.1);
            translate([0, 0, 3.0]) cylinder(h = 1.2, d = 5.6);
            translate([0, 0, 4.2]) cylinder(h = 6.3, d1 = 5.6, d2 = 3.6);
        }
        translate([0, 0, -0.5]) cylinder(h = 12, d = 1.96);
    }
}

module knuckle_cable_clip() {
    difference() {
        linear_extrude(height = 1.2) rrect2d(14.0, 8.0, 2.5);
        for (sx = [-4.8, 4.8]) translate([sx, 0, -0.5]) cylinder(h = 3, d = 1.7);
    }
    difference() {
        translate([0, 0, 2.35]) cube([4.8, 6.4, 2.5], center = true);
        translate([0, 0, 2.4]) rotate([90, 0, 0]) cylinder(h = 8, d = 2.1, center = true);
        translate([0, 0, 3.6]) cube([1.4, 8, 1.5], center = true);
    }
}

// ============================================================== Dispatch
module render_selected() {
    if (PART == "tpu_pad")          tpu_base_pad(true);
    else if (PART == "tpu_pad_flat") tpu_base_pad(false);
    else if (PART == "bottom")      housing_bottom();
    else if (PART == "top")         housing_top();
    else if (PART == "pod_base")    button_pod_base();
    else if (PART == "cap")         button_cap();
    else if (PART == "pod_bezel")   button_pod_bezel();
    else if (PART == "diffuser")    led_diffuser();
    else if (PART == "grommet")     cable_grommet();
    else if (PART == "cable_clip")  knuckle_cable_clip();
    else if (PART == "housing_exploded") {
        color("#64748B") translate([0, 0, -14]) tpu_base_pad(true);
        color("#1E293B") housing_bottom();
        color("#334155") translate([0, 0, 14]) housing_top();
        color("#FDE68A") translate([LED_CX, LED_CY, Z_CEIL + 24]) led_diffuser();
        color("#E8711A") translate([OUT_W / 2 + 8, CABLE_Y, Z_SPLIT]) rotate([0, 90, 0]) cable_grommet();
    }
    else { // "assembly"
        color("#64748B") translate([0, 0, -PAD_T]) tpu_base_pad(true);
        color("#1E293B") housing_bottom();
        color("#334155") housing_top();
        color("#FDE68A") translate([LED_CX, LED_CY, Z_CEIL]) led_diffuser();
        color("#E8711A") translate([OUT_W / 2 - 3.0, CABLE_Y, Z_SPLIT]) rotate([0, 90, 0]) cable_grommet();
        // Index finger button pod in ergonomic 3D position
        translate([31.5 + R_FINGER * cos(POD_TILT), OUT_L / 2 + HOUSING_TO_KNUCKLE - 2 + POD_POS, -PAD_T - 6.5 - R_FINGER - R_FINGER * sin(POD_TILT)])
            rotate([0, 90 + POD_TILT, 0]) rotate([0, 0, 90]) {
                color("#9A5300") button_pod_base();
                color("#F2A31B") button_cap();
                color("#7A4200") button_pod_bezel();
            }
    }
}

if (HAND == "right") {
    mirror([1, 0, 0]) render_selected();
} else {
    render_selected();
}
