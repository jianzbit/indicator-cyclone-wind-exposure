"""Display must retain the same zero/missing distinction as the analysis."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from serve_singapore_map import native_value, parse_bbox
from gar15 import NODATA


def test_display_preserves_valid_zero_and_rejects_unavailable_wind():
    assert native_value(0) == 0.0
    assert native_value(47.51618194580078) == 47.51618194580078
    for value in [np.nan, np.inf, -np.inf, -0.01, NODATA, float(NODATA)*2]:
        assert native_value(value) is None


@pytest.mark.parametrize("query", ["", "0,1,2", "nan,1,2,3", "0,0,inf,4",
                                   "2,1,0,3", "0,3,2,1", "-181,0,0,1"])
def test_viewport_rejects_invalid_or_nonfinite_bounds(query):
    with pytest.raises(ValueError):
        parse_bbox(query)


def test_viewport_axis_order_is_longitude_then_latitude():
    assert parse_bbox("103.8,1.2,103.9,1.4") == [103.8, 1.2, 103.9, 1.4]
