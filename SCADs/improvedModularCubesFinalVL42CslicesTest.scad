// -----------------------------
// Peptide Segmenter with Tunable Slot Sizes
// -----------------------------

// 1️⃣ Parameters
stl_file = "caleb/VL42C_HP_Xoriented.stl";

default_cube = [3, 10, 15];
cube_centered = true;

x_start = 6;
x_end   = 152;
x_step  = 16;

slot_y = 0;
slot_z = 0;

// Torus parameters
torus_major = 1.6;   
torus_tube  = 0.6; 
torus_angle = 40;  

// --- Override slots ---
// Format: [x_position, size_x, size_y, size_z]
slot_overrides = [
    [118, 3, 15, 15],   // example trouble residue
    [150, 3, 10, 10],
//    [134, 3.5, 7, 12]
];

// -----------------------------
// Helper: return cube size for a given x
// -----------------------------
function cube_for_x(xpos) =
    let(match = [for (o = slot_overrides) if (o[0] == xpos) o])
    len(match) > 0 ? [match[0][1], match[0][2], match[0][3]] 
                   : default_cube;

// -----------------------------
// 2️⃣ Difference to create slots
// -----------------------------
difference() {
    import(stl_file);

    for (x_pos = [x_start : x_step : x_end]) {
        translate([x_pos, slot_y, slot_z])
            cube(cube_for_x(x_pos), center=cube_centered);
    }
}

// 3️⃣ Torus module
module torus(r_major, r_tube, fn=60) {
    rotate_extrude($fn=fn)
        translate([r_major,0,0])
            circle(r=r_tube, $fn=fn);
}

// 4️⃣ Place toruses in slots (outside difference, correctly anchored)
color("blue", 0.6)
for (x_pos = [x_start : x_step : x_end]) {
    // Translate to slot, then rotate around Y (diagonal in X-Z plane)
    translate([x_pos+0.9, 0, 0])
        rotate([torus_angle, 0, 0])
            torus(torus_major, torus_tube);

    translate([x_pos-0.9, 0, 0])
        rotate([-torus_angle, 0, 0])
            torus(torus_major, torus_tube);
}