"""Lightweight reporting/completeness checks; no time integration."""
import importlib.util
import unittest
from pathlib import Path


class ExtensionContract(unittest.TestCase):
    def runner(self):
        path = Path(__file__).with_name("run_id6_extension.py")
        self.assertTrue(path.is_file(), "Bounded ID6 extension runner is missing")
        spec = importlib.util.spec_from_file_location("id6_runner_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def records(self):
        metric = {
            "positive_pressure_density_pass": True,
            "stationary_nozzle_pass": True, "stationary_line_p2_pass": True,
            "period_window_pass": True, "mass_raw_simpson_residual": 1e-8,
            "linear_enthalpy_raw_simpson_residual": 1e-8,
            "acoustic_work_raw_simpson_residual": 1e-7,
            "linear_domain_status": "OUTSIDE_LINEAR_MODEL_DOMAIN",
            "q_tip_min_kg_s": -.0001,
        }
        main = [dict(metric), dict(metric)]
        refs = [{**metric, "axis": axis, "level": level,
                 "H_real": 1.0, "H_imag": .1}
                for axis, levels in [("space", [30, 60, 120]),
                                     ("time", [.4, .2, .1])]
                for level in levels]
        return main, refs

    def test_incomplete_refinement_is_rejected(self):
        runner = self.runner()
        main, refs = self.records()
        with self.assertRaises(ValueError):
            runner.evaluate(main, refs[:-1], runner.read_gates())

    def test_numerical_pass_does_not_release_model_or_clip_reverse_flow(self):
        runner = self.runner()
        main, refs = self.records()
        result = runner.evaluate(main, refs, runner.read_gates())
        self.assertTrue(all(v for k, v in result.items() if k.endswith("_pass")))
        self.assertEqual(main[0]["q_tip_min_kg_s"], -.0001)
        self.assertEqual(main[0]["linear_domain_status"], "OUTSIDE_LINEAR_MODEL_DOMAIN")

    def test_failed_refinement_balance_is_not_hidden_by_main_cases(self):
        runner = self.runner()
        main, refs = self.records()
        refs[-1]["acoustic_work_raw_simpson_residual"] = .01
        result = runner.evaluate(main, refs, runner.read_gates())
        self.assertFalse(result["acoustic_work_raw_simpson_residual_pass"])


if __name__ == "__main__":
    unittest.main()
