import numpy as np
import rioxarray

# --- PRINT SETTINGS ---
INPUT_TIF = "puget_sound_8x.tif"
OUTPUT_STL = "puget_sound_topobathy_step.stl"
PRINT_WIDTH_MM = 130.0      # X dimension on your build plate
STEP_DOWNSAMPLE = 3         # 2x block average (~2.2M triangles, ~0.25mm spacing)
Z_EXAG_WATER = 10.0          # Vertical exaggeration below 0m (bathymetry)
Z_EXAG_LAND = 2.0           # Vertical exaggeration above 0m (keeps hills crisp without towering)
SHORELINE_STEP_MM = 0.6     # Uniform vertical "pop" at 0m (0.6mm = 3 layers at 0.2mm)
BASE_THICKNESS_MM = 2.0     # Solid floor beneath the deepest trench

# 1. Load DEM and ensure North is at the top (row 0)
da = rioxarray.open_rasterio(INPUT_TIF).squeeze()
if da.y[0] < da.y[-1]:
    da = da.isel(y=slice(None, None, -1))

z_raw = np.nan_to_num(da.values, nan=0.0)

# Downsample 2x more for fast slicing
h = (z_raw.shape[0] // STEP_DOWNSAMPLE) * STEP_DOWNSAMPLE
w = (z_raw.shape[1] // STEP_DOWNSAMPLE) * STEP_DOWNSAMPLE
z_raw = z_raw[:h, :w].reshape(h // STEP_DOWNSAMPLE, STEP_DOWNSAMPLE, w // STEP_DOWNSAMPLE, STEP_DOWNSAMPLE).mean(axis=(1, 3))
rows, cols = z_raw.shape

# 2. Compute true physical aspect ratio at Puget Sound's latitude (~47.6°N)
lat_mid = float(da.y.mean())
lon_span_m = float(da.x.max() - da.x.min()) * 111_320.0 * np.cos(np.radians(lat_mid))
lat_span_m = float(da.y.max() - da.y.min()) * 110_574.0

mm_per_meter = PRINT_WIDTH_MM / lon_span_m
print_height_mm = lat_span_m * mm_per_meter

# 3. Apply separate Z-exaggeration for water vs. land + uniform shoreline step
is_land = z_raw >= 0.0
z_mm = np.where(
    is_land,
    (z_raw * mm_per_meter * Z_EXAG_LAND) + SHORELINE_STEP_MM,
    z_raw * mm_per_meter * Z_EXAG_WATER
)

# Shift Z so deepest trench sits at BASE_THICKNESS_MM
water_level_mm = BASE_THICKNESS_MM - float(z_mm.min())
z_mm = z_mm + water_level_mm

print(f"Print footprint: {PRINT_WIDTH_MM:.1f} mm x {print_height_mm:.1f} mm")
print(f"Deepest trench at Z = {BASE_THICKNESS_MM:.2f} mm")
print(f"Highest water (0m) at Z = {water_level_mm:.2f} mm")
print(f"Lowest land starts at Z = {water_level_mm + SHORELINE_STEP_MM:.2f} mm (total height: {z_mm.max():.2f} mm)")
print(f"--> Insert filament swap between Z = {water_level_mm + 0.2:.2f} mm and {water_level_mm + SHORELINE_STEP_MM:.2f} mm")

# 4. Build 3D vertex grid
x = np.linspace(0.0, PRINT_WIDTH_MM, cols, dtype=np.float32)
y = np.linspace(print_height_mm, 0.0, rows, dtype=np.float32)
xx, yy = np.meshgrid(x, y)
zz = z_mm.astype(np.float32)

top_verts = np.stack([xx, yy, zz], axis=-1)
bot_verts = np.stack([xx, yy, np.zeros_like(zz)], axis=-1)

def make_quads(p00, p10, p11, p01):
    t1 = np.stack([p00, p10, p11], axis=-2)
    t2 = np.stack([p00, p11, p01], axis=-2)
    return np.concatenate([t1.reshape(-1, 3, 3), t2.reshape(-1, 3, 3)], axis=0)

tris = [
    make_quads(top_verts[:-1, :-1], top_verts[1:, :-1], top_verts[1:, 1:], top_verts[:-1, 1:]),
    make_quads(bot_verts[:-1, :-1], bot_verts[:-1, 1:], bot_verts[1:, 1:], bot_verts[1:, :-1]),
    make_quads(top_verts[:-1, 0], bot_verts[:-1, 0], bot_verts[1:, 0], top_verts[1:, 0]),
    make_quads(top_verts[:-1, -1], top_verts[1:, -1], bot_verts[1:, -1], bot_verts[:-1, -1]),
    make_quads(top_verts[0, :-1], top_verts[0, 1:], bot_verts[0, 1:], bot_verts[0, :-1]),
    make_quads(top_verts[-1, :-1], bot_verts[-1, :-1], bot_verts[-1, 1:], top_verts[-1, 1:]),
]
all_tris = np.concatenate(tris, axis=0)

# 5. Compute face normals and write binary STL
v1 = all_tris[:, 1] - all_tris[:, 0]
v2 = all_tris[:, 2] - all_tris[:, 0]
normals = np.cross(v1, v2)
norms = np.linalg.norm(normals, axis=1, keepdims=True)
normals = np.divide(normals, norms, out=np.zeros_like(normals), where=norms > 0)

stl_dtype = np.dtype([
    ("normal", "<f4", (3,)),
    ("v1", "<f4", (3,)),
    ("v2", "<f4", (3,)),
    ("v3", "<f4", (3,)),
    ("attr", "<u2"),
])
stl_data = np.zeros(len(all_tris), dtype=stl_dtype)
stl_data["normal"] = normals
stl_data["v1"] = all_tris[:, 0]
stl_data["v2"] = all_tris[:, 1]
stl_data["v3"] = all_tris[:, 2]

with open(OUTPUT_STL, "wb") as f:
    f.write(b"Puget Sound Topobathy with Shoreline Step".ljust(80, b"\0"))
    f.write(np.uint32(len(all_tris)).tobytes())
    stl_data.tofile(f)

print(f"Wrote {OUTPUT_STL} ({len(all_tris):,} triangles)")

