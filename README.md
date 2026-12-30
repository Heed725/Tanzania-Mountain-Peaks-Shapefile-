<h1 align="center">⛰️ Tanzania Mountain Peaks</h1>

<p align="center">
  Shapefile of 203 named summits, plus a QGIS script that labels them with arched names.
</p>

<p align="center">
  <img alt="QGIS 3.34 tested" src="https://img.shields.io/badge/QGIS-3.34%20tested-589632?style=for-the-badge&logo=qgis&logoColor=white">
  <img alt="Processing script" src="https://img.shields.io/badge/Processing-Script-93b023?style=for-the-badge&logo=qgis&logoColor=white">
  <img alt="PyQGIS" src="https://img.shields.io/badge/PyQGIS-Python-3776AB?style=for-the-badge&logo=python&logoColor=white">
</p>
<p align="center">
  <img alt="Shapefile" src="https://img.shields.io/badge/Format-Shapefile-orange?style=flat-square">
  <img alt="GeoPackage" src="https://img.shields.io/badge/Format-GeoPackage-blue?style=flat-square">
  <img alt="EPSG:4326" src="https://img.shields.io/badge/CRS-EPSG%3A4326-555?style=flat-square">
  <img alt="203 peaks" src="https://img.shields.io/badge/Peaks-203-2b2720?style=flat-square">
  <img alt="OpenStreetMap data" src="https://img.shields.io/badge/Data-OpenStreetMap-7EBC6F?style=flat-square&logo=openstreetmap&logoColor=white">
  <img alt="ODbL" src="https://img.shields.io/badge/Data%20licence-ODbL-lightgrey?style=flat-square">
</p>

<p align="center">
  <img src="images/tanzania_peaks_a4.png" width="560" alt="A4 map of Tanzania's main mountain peaks">
</p>

## 📦 Download

**[Download tanzania_peaks_qgis.zip](https://github.com/Heed725/Tanzania-Mountain-Peaks-Shapefile-/raw/main/tanzania_peaks_qgis.zip)**. It holds everything below.

| Folder | What's inside |
| --- | --- |
| `project/` | Ready-made QGIS project for the whole country, with an A4 print layout |
| `data/` | `tanzania_peaks.shp`, all 203 peaks |
| `scripts/` | `label_mountain_peaks.py`, the Processing script |
| `fonts/` | TeX Gyre Adventor, used for the labels |

## 🗺️ Label the whole country

1. Unzip the package and install both fonts in `fonts/`. Restart QGIS if it was open.
2. Open `project/tanzania_peaks.qgz`.
3. To export the map, go to **Project > Layouts > Tanzania peaks A4**.

The project has two peak layers:

- **Main peaks (whole country)** shows 36 peaks, chosen to stay readable on A4.
- **All peaks (zoom in)** shows all 203. It is off at first; turn it on when you zoom in to a region.

Keep `tanzania_peaks.qgz` and `tanzania_peaks.gpkg` in the same folder.

## 🛠️ Use the script on your own map

1. Open the **Processing Toolbox**, click the **Python icon** and choose **Add Script to Toolbox…**
2. Select `scripts/label_mountain_peaks.py`.
3. Run **Scripts > Cartography > Label mountain peaks (arched)**.

It works on any point layer with a name field, in any CRS. The result is a normal layer, so you can edit its labels afterwards.

| Setting | What it does |
| --- | --- |
| Keep only the highest peak within (km) | Thins crowded areas. Try **60** for all of Tanzania on A4, **20** for one region, **0** to keep every peak |
| Skip peaks lower than | Leaves out low hills. Try **1500** for the whole country |
| Height position | Below the summit, or tucked under the name |
| Names in CAPITALS | On by default |
| Advanced | Font, sizes, colours, halo, triangle size and arc flatness |

If a name disappears, raise **Arc flatness** a little.

<p align="center">
  <img src="images/northern_tanzania.png" width="640" alt="Labelled peaks in northern Tanzania">
</p>

## 📋 Fields

| Field | Meaning |
| --- | --- |
| `name` | Name from the source, with a few corrections |
| `label` | Short form for maps, without "Mount" or "Hill" |
| `height` | Metres above sea level |
| `hgt_src` | `OSM`: from OpenStreetMap, within 100 m of the elevation data. `DEM`: measured from the elevation data |
| `dem_m` | Height in the elevation data, for comparison |
| `type` | `peak`, `hill` or `volcano` |
| `region` | Region name |
| `iso_km` | Distance to the nearest higher peak in this file (999 for Kilimanjaro) |
| `rank` | 1 main, 2 secondary, 3 minor |
| `source` | OpenStreetMap or GeoNames |

## ⚠️ Limits

- The south and west have fewer named peaks in the sources, so gaps there do not mean there are no hills.
- `DEM` heights can be a few metres low on sharp summits.
- GeoNames positions are rough. Those points were moved to the highest ground within about 2 km.
- Some small hill names come straight from OpenStreetMap. Check them before you publish.
- The script was tested in QGIS 3.34. It is written to run in QGIS 4 as well, but that is untested.

## 📜 Credits

Put this on your map:

> © OpenStreetMap contributors, GeoNames

- Peaks and regions: [OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL
- Extra peaks: [GeoNames](https://www.geonames.org/), CC BY 4.0
- Elevation: [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)
- Font: TeX Gyre Adventor by GUST, GUST Font License
