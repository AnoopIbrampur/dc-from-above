"""Constants frozen by docs/PREREGISTRATION.md. Change them only through a dated amendment there.

tests/test_prereg.py fails if this file and the document disagree.
"""

SEED = 20261214
BUFFER_KM = 2.0  # Loudoun land this close to a test-area boundary is used nowhere
MIN_FOOTPRINT_M2 = 10_000  # candidate building size in the test frame
CLUSTER_M = 100  # buildings closer than this form one site
DEQ_RADIUS_M = 150  # footprints this close to a geocoded DEQ point join the frame
DEQ_MIN_FOOTPRINT_M2 = 2_500
FALLBACK_FRAME_MAX = 1_500  # above this many sites, label by strata instead of all
RANDOM_SAMPLE_N = 300  # stratum-2 sites drawn at random under the fallback
TOP_UP_N = 100  # extra random stratum-2 sites per top-up round
MIN_TEST_DC_SITES = 30
BOOTSTRAP_N = 2_000
S2_START = "2017-01"
DISCOVERY_TOP_K = 20
RELABEL_FRACTION = 0.10
RELABEL_GAP_DAYS = 7

# Amendment 1 (2026-12-14)
SWEEP_CELLS = 40
SWEEP_CELL_M = 1_000
PLANNED_STATUSES = ("Plan Approved", "Start Construction", "Framing Complete",
                    "Final Inspection", "Ready for Occupancy")
