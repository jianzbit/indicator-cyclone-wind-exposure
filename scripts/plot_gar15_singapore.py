"""Native-grid map and return-level ranges; no invented building-scale wind detail."""
from pathlib import Path
import json
import os

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/"data/cache/matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle
import numpy as np
import pyarrow.parquet as pq
import rasterio
import shapely
from shapely.geometry import shape


def plot():
    out=ROOT/"results/gar15"
    result=json.loads((out/"singapore_results.json").read_text())
    table=pq.read_table(out/"singapore_building_exposure.parquet",columns=["longitude","latitude"])
    cells=[]
    # Draw the complete source window, including cells without mapped footprints.
    # Empty building coverage must not appear as a missing hazard pixel.
    with rasterio.open(ROOT/"data/derived/gar15/gar15_rp1000_kmh.tif") as source:
        window=rasterio.windows.from_bounds(103.59,1.17,104.11,1.49,source.transform)
        r0,c0=int(np.floor(window.row_off)),int(np.floor(window.col_off))
        r1,c1=int(np.ceil(window.row_off+window.height)),int(np.ceil(window.col_off+window.width))
        data,mask=source.read(1),source.read_masks(1)>0
        for row in range(r0,r1):
            for col in range(c0,c1):
                x,y=source.xy(row,col)
                cells.append({"longitude":x,"latitude":y,"gust_kmh":float(data[row,col]),
                              "valid":bool(mask[row,col] and np.isfinite(data[row,col]) and data[row,col]>=0)})
    periods=[int(x) for x in result["return_periods"]]
    stats=[result["return_periods"][str(x)] for x in periods]
    fig,(ax,curve)=plt.subplots(1,2,figsize=(13,6.5),gridspec_kw={"width_ratios":[1.3,1]})
    fig.patch.set_facecolor("#f6f7f9");ax.set_facecolor("#e4eaf1")
    norm=Normalize(0,80);cmap=plt.get_cmap("YlOrRd")
    spacing=stats[-1]["raster"]["resolution_degrees"][0]
    for cell in cells:
        x,y=[float(cell[k]) for k in ["longitude","latitude"]]
        valid=cell["valid"]
        color=cmap(norm(float(cell["gust_kmh"]))) if valid else "#d1d5db"
        ax.add_patch(Rectangle((x-spacing/2,y-spacing/2),spacing,spacing,
                              facecolor=color,edgecolor="#64748b",lw=1.1,
                              hatch=None if valid else "///"))
    boundary=shapely.union_all([shape(f["geometry"]) for f in json.loads(
        (ROOT/"data/raw/sgp_boundary.geojson").read_text())["features"]])
    for polygon in shapely.get_parts(boundary):
        coords=np.asarray(polygon.exterior.coords);ax.plot(coords[:,0],coords[:,1],color="#263648",lw=.6)
    ax.scatter(table["longitude"].to_numpy(),table["latitude"].to_numpy(),s=.05,
               color="#142735",alpha=.45,rasterized=True)
    ax.set(xlim=(103.59,104.11),ylim=(1.17,1.49),xlabel="Longitude (degrees east)",ylabel="Latitude (degrees north)")
    ax.set_aspect("equal")
    ax.set_title("1,000-year gust field and mapped buildings\nGrid: native ~30 km; points: building locations",loc="left",fontsize=11)
    bar=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=ax,orientation="horizontal",pad=.16,shrink=.86)
    bar.set_label("GAR15 gust (km/h)")
    means=[s["gust_kmh_mean"] for s in stats]
    low=[s["gust_kmh_min"] for s in stats];high=[s["gust_kmh_max"] for s in stats]
    curve.fill_between(periods,low,high,color="#bed2e8",alpha=.9,label="Range across building locations")
    curve.plot(periods,means,"o-",color="#24649b",lw=2,label="Building-count-weighted mean")
    curve.axhline(80,color="#b83a35",ls="--",lw=1.4,label="80 km/h screening threshold")
    curve.set(xscale="log",xticks=periods,xticklabels=[str(p) for p in periods],
              ylim=(0,90),xlabel="Return period (years)",ylabel="Peak cyclone gust (km/h)")
    curve.grid(alpha=.18);curve.spines[["top","right"]].set_visible(False)
    curve.set_title("Return-level wind across the building stock",loc="left",fontsize=11)
    curve.legend(loc="upper left",bbox_to_anchor=(0,0.87),frameon=False,fontsize=8)
    fig.suptitle("Singapore | GAR15 cyclone gust exposure",x=.06,ha="left",fontsize=18,weight="bold")
    fig.text(.06,.045,f"{result['mapped_buildings']:,} mapped Overture buildings | {stats[-1]['native_cells_with_representative_points']} native cells with building points | selected 2016 land boundary\n"
             "GAR15: 3-second gust at 10 m; Overture: 2026-10-21.0. Missing hazard cells are grey/hatched.\n"
             "WGS84 follows UNDRR original metadata; native GRD has no CRS tag. No damage probability or engineering assessment.",
             fontsize=8.5,color="#455468")
    fig.subplots_adjust(left=.065,right=.975,bottom=.23,top=.84,wspace=.33)
    fig.savefig(out/"singapore_gar15_exposure.png",dpi=180,facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__=="__main__":plot()
