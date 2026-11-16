# Singapore Tropical Cyclone Atlas — visual checks

Date: 2026-11-16. Local private research viewer, not a new indicator run.

- [Overview screenshot](singapore-cyclone-overview.jpg)
- [Building inspector screenshot](singapore-cyclone-building.jpg)
- [Verification record](../../review/SINGAPORE_MAP_VERIFICATION.json)
- [Viewer source and launch instructions](../../web/singapore/README.md)

The viewer retains every one of the 232,804 saved Singapore representatives,
with five native GAR15 return-period gusts. All saved values and coordinates
match the frozen original inputs at startup. The map uses native cell support,
not a country hazard class. Exact original footprints load on demand.

Browser checks covered all five displayed ranges, both colour modes, street
basemap toggle, the method dialog, presentation mode, CBD footprint loading,
building inspection and PNG export. The inspected Marina Square building
(`5c8036b2-9f42-4298-b9c8-8c3927bcff46`) reads cell `r216c1046`; its 1000-year
gust displays as 43.96423 km/h. The tested CBD view returned 3,102 original
footprints without sampling. A full-stock footprint request correctly withheld
all 232,804 geometries and asked for a smaller window, with no partial sample.

32 automated tests passed. These checks verify display/accounting consistency,
not independent meteorological accuracy or building damage probabilities.
