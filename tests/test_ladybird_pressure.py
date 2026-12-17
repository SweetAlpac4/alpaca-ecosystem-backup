"""Check memory policy without Qt, a running browser or artificial RAM load."""
from pathlib import Path
import shutil
import subprocess
import unittest

CONTROLS = Path(__file__).resolve().parents[1] / "apps/ladybird/controls"


class LadybirdPressure(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
    def test_ladybird_adaptive_policy(self):
        subprocess.run(["c++", "-std=c++20", "-fsyntax-only", "-I", str(CONTROLS), "-x", "c++", "-"],
                       text=True, check=True, input="""
#include "pressure.h"
using namespace Rose;
using enum Rose::Pressure;
static_assert(pressure(Normal, 201, 1000) == Normal);
static_assert(pressure(Normal, 200, 1000) == Low);
static_assert(pressure(Low, 100, 1000) == Critical);
static_assert(pressure(Critical, 129, 1000) == Critical);
static_assert(pressure(Critical, 130, 1000) == Low);
static_assert(pressure(Low, 229, 1000) == Low);
static_assert(pressure(Low, 230, 1000) == Normal);
static_assert(pressure(Critical, 400, 1000) == Normal);
static_assert(pressure(Critical, -1, 1000) == Normal);
static_assert(pressure(Critical, 1, 0) == Normal);
static_assert(pressure(Critical, 1001, 1000) == Normal);
static_assert(minutes(Normal, 30) == 30);
static_assert(minutes(Low, 30) == 15);
static_assert(minutes(Critical, 30) == 5);
static_assert(minutes(Critical, 0) == 0);
static_assert(minutes(Critical, 3) == 3);
static_assert(minutes(Low, 12) == 12);
""")
