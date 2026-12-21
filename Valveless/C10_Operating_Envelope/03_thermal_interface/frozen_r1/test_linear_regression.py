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

if __name__=='__main__':unittest.main()
