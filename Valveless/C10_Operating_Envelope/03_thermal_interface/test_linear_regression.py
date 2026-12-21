"""Small algebraic regression only. Thermal campaign is run by root serial queue."""
import unittest
import numpy as np
import thermal_fv

class IsolatedSteadyNode(unittest.TestCase):
    def test_free_steady_block_does_not_prevent_active_heat_balance(self):
        solver=getattr(thermal_fv,'linear_increment',None)
        self.assertIsNotNone(solver,'steady benchmark needs a solver for an isolated zero-residual node')
        J=np.array([[2.,-1.,0.],[-1.,2.,0.],[0.,0.,0.]])
        residual=np.array([-3.,0.,0.])
        delta=solver(J,residual)
        np.testing.assert_allclose(delta,[2.,1.,0.],rtol=0,atol=1e-13)
        np.testing.assert_allclose(J@delta+residual,0.,rtol=0,atol=1e-13)

    def test_isolated_node_with_nonzero_power_is_inconsistent(self):
        solver=getattr(thermal_fv,'linear_increment',None)
        self.assertIsNotNone(solver,'nonzero power cannot be hidden by fixing an inactive temperature')
        with self.assertRaisesRegex(ValueError,'isolated'):
            solver(np.diag([2.,0.]),np.array([0.,1.]))

class JsonEncoding(unittest.TestCase):
    def test_numpy_boolean_number_and_array(self):
        import json
        value={'passed':np.bool_(True),'count':np.int64(2),'temperature':np.float64(293.15),'profile':np.array([293.15,300.])}
        self.assertEqual(json.loads(thermal_fv.json_text(value)),{'passed':True,'count':2,'temperature':293.15,'profile':[293.15,300.]})

    def test_nonfinite_result_is_not_silently_encoded(self):
        with self.assertRaises(ValueError):thermal_fv.json_text({'value':np.float64('nan')})

if __name__=='__main__':unittest.main()
