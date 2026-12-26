import rioxarray
import xarray as xr

ds = xr.open_dataset("puget_sound_13_navd88_2014.nc")
elev = ds["Band1"] if "Band1" in ds else ds[list(ds.data_vars)[0]]

# Downsample by 8x
elev_down = elev.coarsen(lat=8, lon=8, boundary="trim").mean()

# Remove NOAA's existing grid_mapping attribute so rioxarray doesn't collide with it
elev_down.attrs.pop("grid_mapping", None)
elev_down.encoding.pop("grid_mapping", None)

# Write CRS and export to GeoTIFF
elev_down = elev_down.rio.write_crs("EPSG:4326")
elev_down.rio.to_raster("puget_sound_8x.tif")
print("Saved puget_sound_8x.tif successfully!")

