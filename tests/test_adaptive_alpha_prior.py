"""Wall-temperature initial prior of the estimator."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from heatingassistant.engine.parameter_estimator import KalmanMLEstimator
from heatingassistant.engine.thermal_model import Room


def test_wall_init_prior_uses_air_outdoor_blend():
    rooms = [Room("a", 4e6, 0.04, temperature=20.0)]
    est = KalmanMLEstimator(rooms, [], dt=900.0)
    est._update_wall_init_prior_from_history([
        {"y": [22.0], "d_outdoor": 10.0},
    ])
    assert est._t_wall_init_prior[0] == 16.0
