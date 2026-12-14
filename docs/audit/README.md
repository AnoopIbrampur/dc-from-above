# Audit packet for the test labels (version 1)

Native-resolution NAIP 2025 crops, capped at 400 m across, with the site outline in magenta.
Labels are Claude's. To correct one, fill the `audit_*` columns in
[`data/labels/audit_v1.csv`](../../data/labels/audit_v1.csv) and leave the original columns as they are.

23 DC sites, 3 can't-tell, 43 other low-confidence, and 30 random high-confidence sites (seed 20261214).

## Labeled data center

### T0004: dc, built, high (tells 3)

three long halls with rows of generator enclosures between them; substation at corner; no truck court

![T0004](T0004.jpg)

### T0015: dc, built, low (tells 2)

row of identical enclosures along north side and no docks; substation next door; older roof

![T0015](T0015.jpg)

### T0019: dc, built, low (tells 2)

DEQ point-only site on the road; the permitted campus (generator rows) lies ~150 m east (see T0020 and Phase 1 photo check)

![T0019](T0019.jpg)

### T0020: dc, built, high (tells 2)

DEQ point-only site; adjacent campus halls with generator rows along both sides and no docks

![T0020](T0020.jpg)

### T0028: dc, built, high (tells 2)

two long halls with a central yard of identical generator enclosures; no trailers; next to a DC under construction

![T0028](T0028.jpg)

### T0035: dc, built, high (tells 2)

mixed site; western halls show dense rooftop unit grids and enclosure rows between halls; eastern buildings plain

![T0035](T0035.jpg)

### T0037: dc, built, low (tells 2)

yard of generator/transformer equipment beside the building and few docks; roof plain

![T0037](T0037.jpg)

### T0041: dc, built, low (tells 2)

plain-roof hall with no docks and a row of identical enclosures beside it; part of a larger equipment-heavy campus

![T0041](T0041.jpg)

### T0042: dc, built, high (tells 2)

two halls with rows of generator enclosures between them and rooftop units; no truck court

![T0042](T0042.jpg)

### T0050: dc, built, high (tells 3)

four halls with generator rows between them; substation at the corner; no truck courts

![T0050](T0050.jpg)

### T0051: dc, built, high (tells 2)

two halls with a central yard of cooling/generator equipment; no docks

![T0051](T0051.jpg)

### T0052: dc, built, high (tells 2)

generator enclosures along both long sides; no docks; graded pad to the south

![T0052](T0052.jpg)

### T0054: dc, built, high (tells 3)

rooftop cooling-unit grid and rows of generator enclosures along the side; no docks

![T0054](T0054.jpg)

### T0056: dc, built, high (tells 3)

two halls with dense rooftop cooling grids and generator rows along the sides; no docks

![T0056](T0056.jpg)

### T0058: dc, built, low (tells 2)

row of identical enclosures on the north side and no loading docks; water tank; could be a plant

![T0058](T0058.jpg)

### T0062: dc, built, high (tells 3)

part of a campus of halls with rooftop units and long generator rows; no docks

![T0062](T0062.jpg)

### T0068: dc, built, high (tells 2)

dense rooftop cooling-unit grid over a windowless hall; no docks

![T0068](T0068.jpg)

### T0069: dc, built, high (tells 2)

mixed site; southeast hall has a rooftop cooling-unit grid and a generator row; northwest is a dark-roof warehouse

![T0069](T0069.jpg)

### T0073: dc, built, high (tells 2)

windowless box with large rooftop cooling-unit arrays; no docks; cleared pad beside it

![T0073](T0073.jpg)

### T0104: dc, built, high (tells 2)

two windowless halls with rooftop unit rows and generator enclosures along the north sides; no docks

![T0104](T0104.jpg)

### T0132: dc, built, high (tells 3)

four halls with rooftop cooling grids and generator rows; substation adjoining; construction yard

![T0132](T0132.jpg)

### T0135: dc, under_construction, low (tells 2)

mixed 31-building site; large earthwork with a new windowless hall and a substation being built (DEQ VA-74332/74336); rest is office/flex

![T0135](T0135.jpg)

### T0190: dc, built, low (tells 2)

large windowless box with no docks; equipment yard with generator-like units on the west side; DEQ VA-72296 point

![T0190](T0190.jpg)

## Can't tell

### T0102: cant_tell, under_construction, low (tells 0)

bare graded pad (building demolished or not yet built); no structure

![T0102](T0102.jpg)

### T0235: cant_tell, under_construction, low (tells 0)

half hidden by cloud; an older building beside fresh earthwork

![T0235](T0235.jpg)

### T0294: cant_tell, under_construction, low (tells 0)

cleared/graded pad beside a remaining store; final use unknown

![T0294](T0294.jpg)

## Low confidence

### T0005: warehouse, built, low (tells 0)

large roof with skylight grid; trailers parked at side docks

![T0005](T0005.jpg)

### T0010: warehouse, built, low (tells 0)

two large plain buildings with truck/trailer yard at one side

![T0010](T0010.jpg)

### T0024: other, built, low (tells 0)

athletic fields; north half of chip has no NAIP data (tile edge) - re-render

![T0024](T0024.jpg)

### T0044: other, built, low (tells 0)

light-industrial buildings and equipment yard

![T0044](T0044.jpg)

### T0046: other, built, low (tells 1)

older building with rooftop equipment surrounded by a large car park (office or plant)

![T0046](T0046.jpg)

### T0060: other, built, low (tells 1)

large dark-roof complex with much rooftop equipment beside a pond; office/institutional more likely

![T0060](T0060.jpg)

### T0063: other, built, low (tells 0)

footprint now covers a car park and landscaping beside a DC building (stale footprint)

![T0063](T0063.jpg)

### T0067: other, built, low (tells 0)

office/R&D campus of mixed mid-size buildings

![T0067](T0067.jpg)

### T0071: other, built, low (tells 0)

long retail/flex building with car parks on both sides

![T0071](T0071.jpg)

### T0080: other, built, low (tells 0)

large dark-roof building with a big car park (office or plant)

![T0080](T0080.jpg)

### T0086: other, built, low (tells 1)

windowless plain box with no docks but no other tell; possible new DC shell

![T0086](T0086.jpg)

### T0090: other, built, low (tells 1)

building with heavy rooftop mechanical equipment and a large car park (lab/office/plant)

![T0090](T0090.jpg)

### T0093: warehouse, built, low (tells 0)

mixed flex/warehouse row with trucks at some docks

![T0093](T0093.jpg)

### T0094: warehouse, built, low (tells 0)

two long flex buildings with vans/trucks between them; substation across the road

![T0094](T0094.jpg)

### T0099: warehouse, built, low (tells 0)

flex/warehouse buildings with dock sides

![T0099](T0099.jpg)

### T0100: warehouse, built, low (tells 0)

dark-roof flex building with vans and trucks along one side; substation next door

![T0100](T0100.jpg)

### T0118: other, built, low (tells 0)

long narrow building in open land near the airport; few vehicles; purpose unclear

![T0118](T0118.jpg)

### T0126: other, built, low (tells 0)

dark-roof flex/office building with surrounding car park; no truck court

![T0126](T0126.jpg)

### T0137: warehouse, built, low (tells 0)

L-shaped flex building with trucks at docks; large earthwork inside the site to the northeast

![T0137](T0137.jpg)

### T0181: other, built, low (tells 1)

complex with a central bank of large mechanical/cooling equipment; office-park setting; possibly a lab or DC

![T0181](T0181.jpg)

### T0208: other, built, low (tells 0)

office building beside a demolished/graded pad; large earthwork to the west

![T0208](T0208.jpg)

### T0228: other, built, low (tells 0)

mostly hidden by cloud in NAIP 2025; school fields and a painted court visible

![T0228](T0228.jpg)

### T0243: other, built, low (tells 0)

mostly under haze/cloud; appears to be a parking garage

![T0243](T0243.jpg)

### T0264: other, built, low (tells 0)

light-industrial/flex buildings in woods; no truck court or DC tells

![T0264](T0264.jpg)

### T0279: other, built, low (tells 0)

large flat roof beside a rail station; likely a parking garage

![T0279](T0279.jpg)

### T0292: other, built, low (tells 0)

older brown-roof store/flex building beside a car park

![T0292](T0292.jpg)

### T0299: warehouse, built, low (tells 0)

long box with trucks/trailers parked at the east end

![T0299](T0299.jpg)

### T0306: other, built, low (tells 0)

white-roof box near houses; no generator yard or cooling rows visible

![T0306](T0306.jpg)

### T0308: warehouse, built, low (tells 0)

flex-industrial building with roll-up doors among similar buildings

![T0308](T0308.jpg)

### T0311: other, built, low (tells 0)

long building beside the highway; part white roof; part dark roof with markings (possibly rooftop parking/depot)

![T0311](T0311.jpg)

### T0340: warehouse, built, low (tells 0)

two large boxes by a rail line; trucks/trailers along the north building's south side

![T0340](T0340.jpg)

### T0353: warehouse, built, low (tells 0)

industrial/distribution complex by highway and rail; trailers on the south-east side

![T0353](T0353.jpg)

### T0363: other, built, low (tells 0)

large box by a rail line with a big car park; likely retail/recreation; no dock court or DC tells

![T0363](T0363.jpg)

### T0366: other, built, low (tells 0)

older commercial/light-industrial buildings with car parks

![T0366](T0366.jpg)

### T0374: warehouse, built, low (tells 0)

large box in an industrial park; truck parking along the north-west side

![T0374](T0374.jpg)

### T0383: other, built, low (tells 0)

large institutional/lab building beside a water tower; no DC tells visible

![T0383](T0383.jpg)

### T0384: other, built, low (tells 0)

office/lab complex in woods; a few small equipment units at the west end but no generator yard or cooling rows

![T0384](T0384.jpg)

### T0391: other, built, low (tells 0)

large flat-roof store/building by a rail line with a car park

![T0391](T0391.jpg)

### T0392: warehouse, built, low (tells 0)

industrial/storage buildings with roll-up docks and truck aprons

![T0392](T0392.jpg)

### T0393: warehouse, built, low (tells 0)

two large boxes with truck docks and trailers on the east side; very large employee car park

![T0393](T0393.jpg)

### T0395: warehouse, built, low (tells 0)

two industrial boxes in an industrial park; trucks at the east building

![T0395](T0395.jpg)

### T0400: other, built, low (tells 0)

isolated flat-roof facility in woods; no generator yard or cooling rows clearly visible

![T0400](T0400.jpg)

### T0430: other, built, low (tells 0)

large box beside a rail yard; no docks or DC tells visible (possibly rail maintenance)

![T0430](T0430.jpg)

## Random high-confidence sample

### T0016: other, built, high (tells 0)

school with rooftop solar

![T0016](T0016.jpg)

### T0021: other, built, high (tells 0)

school building

![T0021](T0021.jpg)

### T0023: other, built, high (tells 0)

ball fields (footprint false positive)

![T0023](T0023.jpg)

### T0026: warehouse, built, high (tells 0)

trailers at dock doors and a large truck court

![T0026](T0026.jpg)

### T0043: warehouse, built, high (tells 0)

flex/warehouse buildings with dock doors and trucks

![T0043](T0043.jpg)

### T0047: other, built, high (tells 0)

shopping center

![T0047](T0047.jpg)

### T0055: other, built, high (tells 0)

big-box retail with car park

![T0055](T0055.jpg)

### T0064: warehouse, built, high (tells 0)

dark-roof building with trailers at docks

![T0064](T0064.jpg)

### T0075: other, built, high (tells 0)

sports field (footprint false positive)

![T0075](T0075.jpg)

### T0083: other, built, high (tells 0)

school with fields

![T0083](T0083.jpg)

### T0088: other, built, high (tells 0)

school building

![T0088](T0088.jpg)

### T0091: other, built, high (tells 0)

home-improvement store

![T0091](T0091.jpg)

### T0122: other, built, high (tells 0)

retail strip

![T0122](T0122.jpg)

### T0125: other, built, high (tells 0)

apartment complex

![T0125](T0125.jpg)

### T0134: warehouse, built, high (tells 0)

trailer yard and docks on the west side

![T0134](T0134.jpg)

### T0136: other, built, high (tells 0)

shopping center

![T0136](T0136.jpg)

### T0164: other, built, high (tells 0)

apartment block around a parking garage

![T0164](T0164.jpg)

### T0197: other, built, high (tells 0)

water/wastewater treatment plant

![T0197](T0197.jpg)

### T0200: other, built, high (tells 0)

museum/memorial building in a landscaped circle

![T0200](T0200.jpg)

### T0220: other, built, high (tells 0)

school/institutional building

![T0220](T0220.jpg)

### T0256: other, built, high (tells 0)

school with fields

![T0256](T0256.jpg)

### T0320: other, built, high (tells 0)

office buildings beside the highway

![T0320](T0320.jpg)

### T0336: other, built, high (tells 0)

office building with parking garage

![T0336](T0336.jpg)

### T0339: other, built, high (tells 0)

apartments with sports courts and garage

![T0339](T0339.jpg)

### T0349: other, built, high (tells 0)

retail strip with car park

![T0349](T0349.jpg)

### T0375: other, built, high (tells 0)

curved office campus around a pond

![T0375](T0375.jpg)

### T0376: other, built, high (tells 0)

school building with bus lot

![T0376](T0376.jpg)

### T0401: other, built, high (tells 0)

school building

![T0401](T0401.jpg)

### T0412: other, built, high (tells 0)

big-box store with car park

![T0412](T0412.jpg)

### T0418: other, built, high (tells 0)

school building

![T0418](T0418.jpg)
