// =====================================================================
//  Padel Scoreboard enclosure  v2  ("shelf" layout)
//  Raspberry Pi Zero 2 W + HUB75 P2.5 64x32 panel + Xiaomi PB2030MI
//
//  Front: LED panel (vertical). Behind it: power bank lying flat on the
//  floor, Pi Zero on a slide-in shelf above it. Pi powered by micro-USB.
//
//  Axes: X = width, Y = height (y = -H/2 is the floor), Z = depth (z=0 front).
//  PART: "assembly", "exploded", "shell", "plate", "shelf", "back"
//  Print orientation (as exported):
//    shell : front face on the bed      plate : pads up
//    shelf : standoffs up               back  : outer face on the bed
// =====================================================================

// PART = "assembly";
PART = "exploded";


/* ---------- your parts ---------- */
panel_w = 160;  panel_h = 80;  panel_t = 15;      // measured: 15 mm
bat_l = 127;    bat_w = 70.5;  bat_t = 30.5;      // PB2030MI
pi_l = 65;      pi_w = 30;                         // Pi Zero 2 W

/* ---------- design ---------- */
panel_clr = 0.4;   lip = 1.0;    bezel_t = 2.0;   wall = 2.5;
ear       = 7;     // side space beside the panel (screw bosses + shelf rails)
gapA      = 12;    // wiring space behind the panel
plate_t   = 3;     // retaining plate
bat_clr   = 2;     // bank: total clearance front-to-back
shelf_t   = 2.5;
foam      = 1.5;   // foam tape on pads
fit       = 0.3;
pi_x0     = 15;    // Pi position on the shelf
$fn = 40;

/* ---------- derived ---------- */
W  = panel_w + panel_clr + 2*ear;          // inner width
H  = panel_h + panel_clr;                  // inner height
F  = -H/2;                                 // floor level
panel_x0 = ear;
Z_panel  = bezel_t + panel_t;
Z_plate  = Z_panel + gapA;
Z_plate2 = Z_plate + plate_t;
Z_back   = Z_plate2 + bat_w + bat_clr;     // inner face of back cover
back_t   = 3.5;
Z_end    = Z_back + back_t;
OW = W + 2*wall;  OH = H + 2*wall;

bat_x0  = ear + 0.5;                       // bank: left end
bat_x1  = bat_x0 + bat_l;                  // bank: port end (faces right wall)
shelf_y = F + bat_t + 1.5;                 // underside of shelf
pi_z0   = Z_plate2 + 5;                    // Pi front edge (header side)
bx = ear/2 - 0.6; by = H/2 - 3;   // bosses overlap the walls slightly
boss_xy = [[bx, by], [bx, -by], [W-bx, by], [W-bx, -by]];
pi_holes = [for (x=[pi_x0+3.5, pi_x0+pi_l-3.5]) for (z=[pi_z0+3.5, pi_z0+pi_w-3.5]) [x, z]];

echo(str("Outer size: ", OW, " x ", OH, " x ", Z_end, " mm   plug space: ", W - bat_x1, " mm"));

module rbox(s, r=2) hull() for (x=[r, s[0]-r]) for (y=[r, s[1]-r]) translate([x, y, 0]) cylinder(r=r, h=s[2]);

/* =============================== SHELL =============================== */
module shell() {
    difference() {
        union() {
            translate([-wall, -OH/2, 0]) rbox([OW, OH, Z_end], 3);
            for (x = [W*0.25, W*0.75]) lug(x, 48);
        }
        translate([0, -H/2, bezel_t]) cube([W, H, Z_end]);
        // display window with knife-edge chamfer
        ww = panel_w - 2*lip;  wh = panel_h - 2*lip;
        translate([panel_x0 + panel_clr/2 + lip, -wh/2, 0]) hull() {
            translate([0, 0, bezel_t - 0.01]) cube([ww, wh, 0.02]);
            translate([-bezel_t, -bezel_t, -0.01]) cube([ww + 2*bezel_t, wh + 2*bezel_t, 0.02]);
        }
        port_window();
        // top vents over the Pi
        for (i = [0:6]) translate([pi_x0 + 4 + i*8.5, H/2 - 1, pi_z0 + 2]) cube([3, wall + 2, 45]);
        // floor vents along the bank
        for (i = [0:5]) translate([bat_x0 + 15 + i*18, -H/2 - wall - 1, Z_plate2 + 15]) cube([3, wall + 2, 40]);
    }
    // front bosses (retaining plate screws)
    for (p = boss_xy) translate([p[0], p[1], bezel_t - 0.01]) difference() {
        cylinder(d=ear, h=Z_plate - bezel_t);
        translate([0, 0, Z_plate - bezel_t - 10]) cylinder(d=2.5, h=11);
    }
    // rear bosses (back cover screws), 45 deg underside so they print clean
    for (p = boss_xy) difference() {
        hull() {
            translate([p[0], p[1], Z_back - 12]) cylinder(d=ear, h=12);
            translate([p[0] < W/2 ? -0.5 : W, p[1] > 0 ? H/2 : -H/2 - 0.5, Z_back - 12 - ear]) cube(0.5);
        }
        translate([p[0], p[1], Z_back - 10]) cylinder(d=2.5, h=11);
    }
    // shelf channels on both side walls (the shelf slides in from the back)
    for (x = [-0.5, W - 3]) {
        translate([x, shelf_y - 6, Z_plate2]) cube([3.5, 6 - fit, Z_back - Z_plate2]);
        translate([x, shelf_y + shelf_t + fit, Z_plate2]) cube([3.5, 4, Z_back - Z_plate2]);
    }
    // floor rib that stops the bank sliding left (inside the side space, clear of the panel)
    translate([bat_x0 - 2.5, F - 0.01, Z_plate2 + 2]) cube([2, 4, bat_w - 4]);
}

module lug(x, zc) {      // hanging loop on top (carabiner / strap)
    t = 6; L = 16; h = 11;
    difference() {
        hull() {
            translate([x - L/2, OH/2 - 1, zc]) cube([L, h + 1, t]);
            translate([x - L/2, OH/2 - 1, zc - h]) cube([L, 0.1, 0.1]);
        }
        translate([x, OH/2 + h/2 + 0.5, zc - 1]) cylinder(d=7, h=t + 2);
    }
}

module port_window() {   // right wall: bank LEDs, USB-C, USB-A, built-in cable
    zc = Z_plate2 + bat_clr/2 + bat_w/2;
    y0 = F + 1.5;  y1 = F + bat_t - 1;  h2 = (y1 - y0)/2;
    translate([W - 1, 0, 0]) rotate([90, 0, 90]) linear_extrude(wall + 2)
        polygon([[y0, zc - 27], [y1, zc - 27], [y1, zc + 27 - h2], [(y0 + y1)/2, zc + 27], [y0, zc + 27 - h2]]);
}

/* =========================== RETAINING PLATE =========================== */
module plate() {
    pad_x = [panel_x0 + 9, W/2, panel_x0 + panel_w + panel_clr - 9];
    pad_y = [-(panel_h/2 - 7), panel_h/2 - 7];
    difference() {
        translate([fit, -H/2 + fit, Z_plate]) cube([W - 2*fit, H - 2*fit, plate_t]);
        for (p = boss_xy) translate([p[0], p[1], Z_plate - 1]) cylinder(d=3.4, h=plate_t + 2);
        // ribbon window (above the shelf)
        translate([22, shelf_y + 4, Z_plate - 1]) rbox([W - 44, H/2 - 9 - shelf_y - 4, plate_t + 2], 3);
        // power cable window (plug zone) + lightening window behind the bank
        translate([bat_x1 + 4, F + 6, Z_plate - 1]) rbox([W - bat_x1 - 12, bat_t - 6, plate_t + 2], 3);
        translate([22, F + 6, Z_plate - 1]) rbox([bat_x1 - 30, bat_t - 6, plate_t + 2], 3);
    }
    for (x = pad_x) for (y = pad_y)
        translate([x - 5, y - 5, Z_panel + foam]) cube([10, 10, Z_plate - Z_panel - foam + 0.01]);
}

/* ================================ SHELF ================================ */
module shelf() {
    difference() {
        translate([fit, shelf_y, Z_plate2 + fit]) cube([W - 2*fit, shelf_t, Z_back - Z_plate2 - 2*fit]);
        // cable pass-through to the bank ports
        translate([bat_x1 + 3, shelf_y - 1, Z_plate2 + 10]) cube([W - bat_x1 - 9, shelf_t + 2, bat_w - 16]);
        // lightening / airflow slots
        for (i = [0:3]) translate([pi_x0 + pi_l + 10 + i*10, shelf_y - 1, Z_plate2 + 10]) cube([4, shelf_t + 2, bat_w - 20]);
        for (h = pi_holes) translate([h[0], shelf_y - 1, h[1]]) rotate([-90, 0, 0]) cylinder(d=2.2, h=10);
    }
    // Pi standoffs
    for (h = pi_holes) translate([h[0], shelf_y + shelf_t - 0.01, h[1]]) rotate([-90, 0, 0])
        difference() { cylinder(d=6, h=3); translate([0, 0, -1]) cylinder(d=2.2, h=5); }
}

/* ============================== BACK COVER ============================== */
module back_cover() {
    difference() {
        translate([fit, -H/2 + fit, Z_back]) cube([W - 2*fit, H - 2*fit, back_t]);
        for (p = boss_xy) {
            translate([p[0], p[1], Z_back - 1]) cylinder(d=3.4, h=back_t + 2);
            translate([p[0], p[1], Z_end - 2]) cylinder(d=6.4, h=3);
        }
        for (i = [0:5]) translate([pi_x0 + 6 + i*9, shelf_y + 12, Z_back - 1]) rbox([3, 22, back_t + 2], 1.4);
    }
    // ribs that keep the bank pushed forward (add foam)
    for (x = [bat_x0 + 20, bat_x1 - 20]) translate([x - 4, F + 6, Z_back - 0.5]) cube([8, bat_t - 12, 0.51]);
    // short fence at the bank's port-end rear corner (stops it sliding right)
    translate([bat_x1 + 0.6, F + fit, Z_back - 8]) cube([2.5, bat_t - 4, 8.01]);
}

/* ======================= reference parts (not printed) ======================= */
module dummy_panel() {
    color("#111") translate([panel_x0 + panel_clr/2, -panel_h/2, bezel_t]) cube([panel_w, panel_h, panel_t]);
    color("#e33") for (i=[0:8:63]) for (j=[0:4:31])
        translate([panel_x0 + panel_clr/2 + 1.25 + i*2.5, -panel_h/2 + 1.25 + j*2.5, bezel_t - 0.6]) cube([1.4, 1.4, 0.6]);
}
module dummy_bank()  color("#1e2f5a") translate([bat_x0, F, Z_plate2 + bat_clr/2]) rbox([bat_l, bat_t, bat_w], 6) ;
module dummy_bank_xyz() color("#1e2f5a") translate([bat_x0, F, Z_plate2 + bat_clr/2]) cube([bat_l, bat_t, bat_w]);
module dummy_pi() {
    y = shelf_y + shelf_t + 3;
    color("#2a8a3a") translate([pi_x0, y, pi_z0]) cube([pi_l, 1.6, pi_w]);
    color("#222") translate([pi_x0 + 7, y + 1.6, pi_z0 + 1]) cube([51, 8.5, 5]);           // header
    color("#444") translate([pi_x0 + 7, y + 10.1, pi_z0 + 1]) cube([51, 14, 5]);           // dupont plugs
    color("#777") translate([pi_x0 + 44, y - 1, pi_z0 + pi_w]) cube([8, 4, 28]);           // micro-USB plug
}
module dummy_plugs() {   // straight USB-C and USB-A plugs in the bank's ports
    color("#777") translate([bat_x1, F + bat_t/2 - 3, Z_plate2 + 30]) cube([30, 6, 9]);
    color("#777") translate([bat_x1, F + bat_t/2 - 4, Z_plate2 + 48]) cube([34, 8, 15]);
}

module assembly(e=0) {
    color("#2b2b2b") shell();
    translate([0, 0, e]) dummy_panel();
    translate([0, 0, 2*e]) color("#d08a2a") plate();
    translate([0, 0, 3*e]) { dummy_bank_xyz(); dummy_plugs(); }
    translate([0, 0, 4*e]) { color("#3a9a6a") shelf(); dummy_pi(); }
    translate([0, 0, 5*e]) color("#3a6ea5") back_cover();
}

if (PART == "assembly") assembly(0);
else if (PART == "exploded") assembly(40);
else if (PART == "shell") shell();
else if (PART == "plate") translate([0, 0, Z_plate2]) rotate([180, 0, 0]) plate();   // flipped, not mirrored
else if (PART == "shelf") translate([0, 0, 0]) rotate([90, 0, 0]) translate([0, -shelf_y, 0]) shelf();
else if (PART == "back") translate([0, 0, Z_end]) rotate([180, 0, 0]) back_cover();   // flipped, not mirrored
