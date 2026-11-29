"""[L06] Scenario Matrix - 3D Strategy Board

三档情景（激进 / 稳健 / 高 ROI）由
`shared.engines.scenario_matrix.ScenarioMatrixCore` 的档位语义承载，
本文件只保留原类名、原方法签名与增长领域的三套策略名。
"""
from __future__ import annotations

import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_agents = os.path.dirname(os.path.dirname(_here))
if _agents not in sys.path:
    sys.path.append(_agents)

from shared.engines.scenario_matrix import ScenarioMatrixCore  # noqa: E402


class ScenarioMatrix(ScenarioMatrixCore):
    """增长策略三档情景看板。"""

    ROLE = "r12"
    LEVELS = ("aggressive", "steady", "roi")
    BASE_KEY = "steady"
    LABELS = {
        "aggressive": "Aggressive Viral",
        "steady": "Steady Retention",
        "roi": "High ROI Core",
    }

    def generate(self):
        return [self.LABELS[level] for level in self._levels()]
