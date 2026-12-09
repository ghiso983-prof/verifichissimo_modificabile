import sys
sys.path.insert(0, '.')
sys.path.insert(0, 'tests')
from test_algebra_tab import TestAlgebraTab
import unittest

# Run just the one test
suite = unittest.TestSuite()
suite.addTest(TestAlgebraTab('test_selezione_multipla_e_divisione'))

runner = unittest.TextTestRunner(verbosity=2)
result = runner.run(suite)
print('RC:', result.wasSuccessful())
print('Tests run:', result.testsRun)
print('Failures:', len(result.failures))
print('Errors:', len(result.errors))
